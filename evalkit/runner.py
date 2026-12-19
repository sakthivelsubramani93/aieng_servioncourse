"""Run the golden set through a pipeline and compute every metric per question, then aggregate."""
import json
from collections import defaultdict
from pathlib import Path

from rag.generator import Generation
from rag.grounding import is_refusal

from . import metrics as M


def load_golden(path: str | Path) -> list[dict]:
    return json.loads(Path(path).read_text())["questions"]


class ReplayGenerator:
    """Scores answers that were produced elsewhere (pasted from Claude, another model, a previous run):
    `answers` maps question id or question text -> answer text. Retrieval and context assembly still run for real."""
    provider = "replay"

    def __init__(self, answers: dict[str, str], golden: list[dict]):
        self.by_question = {g["question"]: answers.get(g["id"]) or answers.get(g["question"]) for g in golden}

    def generate(self, question, pack, strict=False, hint=None):
        text = self.by_question.get(question)
        if text is None:
            raise KeyError(f"no replay answer for: {question}")
        return Generation(text, "replay")


def _diagnose(row: dict, golds: list[dict]) -> tuple[str, str]:
    """One label per question: what is the FIRST thing that went wrong (retrieval, gate, context, generation)?"""
    if not row["answerable"]:
        if row["refused"]:
            return "PASS", "refused correctly"
        return "FALSE_ANSWER", f"answered a question the documents cannot answer; context had {row['context_n']} chunk(s) that passed the gate"
    r, c = row["retrieval"], row["context"]
    if row["refused"]:
        if not r["hit"]:
            return "RETRIEVAL_MISS", f"no relevant chunk in top-{r['n']}" + (f" (first relevant at rank {row['first_rank_deep']} when looking deeper)" if row["first_rank_deep"] else " or in the deeper candidate list")
        if c["recall"] == 0:
            return "GATE_DROP", f"relevant chunk retrieved (rank {r['first_relevant_rank']}) but the gate/dedupe/budget kept it out of the context"
        return "WRONG_REFUSAL", "the evidence was in the context but the generator still said it could not find the answer"
    if (c["recall"] or 0) < 1:
        return "INCOMPLETE_CONTEXT", f"context holds {c['recall']:.0%} of the gold evidence" + ("" if r["recall"] == 1 else f" (retrieval recall {r['recall']:.0%})")
    if row["fact_recall"] is not None and row["fact_recall"] < 1:
        return "GENERATION_MISS", f"evidence was in context but the answer lacks: {', '.join(row['missing_facts'])}"
    if row["faithfulness"] is not None and row["faithfulness"] < 1:
        return "UNFAITHFUL", "answer contains claims the context does not support"
    if row["context"]["precision"] < 0.5:
        return "NOISY_CONTEXT", f"answer is fine but only {row['context']['precision']:.0%} of the context chunks were relevant"
    return "PASS", "ok"


def evaluate(pipe, golden: list[dict], *, mode: str = "hybrid", top_k: int | None = None, judge=None, deep_k: int = 12,
             use_filters: bool = False, fallback: bool | None = None) -> dict:
    """Returns {"config", "rows", "aggregate", "by_category", "diagnosis"}. `judge` (ClaudeJudge) adds LLM scores next to the heuristics."""
    k = top_k or pipe.s.top_k
    rows = []
    for g in golden:
        golds, answerable = g["gold_evidence"], g["answerable"]
        where = g.get("filters") if use_filters else None      # a question may carry the metadata filter a user would select
        res = pipe.ask(g["question"], top_k=k, mode=mode, where=where, fallback=fallback)
        retrieved = [h.chunk for h in pipe.retriever.retrieve(res.get("search_query") or g["question"], k, mode, None, where)]
        in_context = [pipe.index.get_chunk(c["chunk_id"]) for c in res["citations"]]
        cited = [pipe.index.get_chunk(c["chunk_id"]) for c in res["citations"] if c["cited_in_answer"]]
        answer, refused = res["answer"], is_refusal(res["answer"])
        row = {"id": g["id"], "category": g["category"], "question": g["question"], "answerable": answerable,
               "answer": answer, "refused": refused, "expected_answer": g["expected_answer"],
               "retrieved": [{"rank": i, "chunk_id": c.chunk_id, "file": c.filename, "page": c.page, "section": c.section,
                              "relevant": f} for i, (c, f) in enumerate(zip(retrieved, M.retrieval_metrics(retrieved, golds)["relevant_flags"]), 1)],
               "context_n": len(in_context), "provider": res["provider"]["name"], "status": res["status"],
               "reason": res.get("reason"), "confidence": res.get("confidence"), "fallbacks_used": res.get("fallbacks_used", [])}
        if answerable:
            row["retrieval"] = M.retrieval_metrics(retrieved, golds)
            row["context"] = M.retrieval_metrics(in_context, golds)
            deep = pipe.retriever.retrieve(res.get("search_query") or g["question"], deep_k, mode, None, where)
            row["first_rank_deep"] = M.retrieval_metrics([h.chunk for h in deep], golds)["first_relevant_rank"]
            fr = M.fact_recall(answer, g["key_facts"])
            row.update(fact_recall=0.0 if refused else fr["score"], missing_facts=g["key_facts"] if refused else fr["missing"],
                       token_f1=0.0 if refused else M.token_f1(answer, g["expected_answer"]),
                       faithfulness=M.faithfulness(answer, in_context)["score"],
                       relevancy=0.0 if refused else M.answer_relevancy(g["question"], answer, pipe.embedder),
                       citation=M.citation_metrics(cited, golds), false_refusal=refused)
            if judge:
                ctx = "\n\n".join(c.text for c in in_context)
                row["judge"] = {"faithfulness": judge.faithfulness(answer, ctx)["score"] if not refused else None,
                                "relevancy": judge.relevancy(g["question"], answer)["score"],
                                "correctness": judge.correctness(g["question"], g["expected_answer"], answer)["score"]}
        else:
            row.update(correct_refusal=refused, hallucinated=not refused)
        row["diagnosis"], row["why"] = _diagnose(row, golds)
        rows.append(row)
    return {"config": {"mode": mode, "top_k": k, "strategy": pipe.index.strategy, "fallbacks": pipe.enable_fallbacks if fallback is None else fallback, "filters": use_filters, "chunk_size": pipe.s.chunk_size, "embedder": pipe.embedder.name,
                       "generator": rows[0]["provider"] if rows else None, "min_vector_score": pipe.s.min_vector_score,
                       "min_coverage": pipe.s.min_coverage, "chunks_in_index": len(pipe.index.chunks)},
            "rows": rows, "aggregate": aggregate(rows), "by_category": by_category(rows),
            "diagnosis": _count(r["diagnosis"] for r in rows),
            "no_answer_reasons": _count(r["reason"] for r in rows if r["status"] == "no_answer"),
            "fallbacks": _count(f for r in rows for f in r["fallbacks_used"])}


def _count(items) -> dict:
    d = defaultdict(int)
    for i in items:
        d[i] += 1
    return dict(d)


def aggregate(rows: list[dict]) -> dict:
    a = [r for r in rows if r["answerable"]]
    u = [r for r in rows if not r["answerable"]]
    m = M.mean
    agg = {
        "n_answerable": len(a), "n_unanswerable": len(u),
        "retrieval_precision": m(r["retrieval"]["precision"] for r in a),
        "retrieval_recall": m(r["retrieval"]["recall"] for r in a),
        "context_precision": m(r["retrieval"]["context_precision"] for r in a),
        "hit_rate": m(float(r["retrieval"]["hit"]) for r in a),
        "mrr": m(r["retrieval"]["rr"] for r in a),
        "context_used_precision": m(r["context"]["precision"] for r in a if r["context_n"]),
        "context_used_recall": m(r["context"]["recall"] for r in a),
        "faithfulness": m(r["faithfulness"] for r in a),
        "answer_relevancy": m(r["relevancy"] for r in a if not r["refused"]),
        "fact_recall": m(r["fact_recall"] for r in a),
        "answer_correct_strict": m(float(r["fact_recall"] == 1.0) for r in a),
        "token_f1": m(r["token_f1"] for r in a),
        "citation_precision": m(r["citation"]["precision"] for r in a),
        "citation_recall": m(r["citation"]["recall"] for r in a),
        "false_refusal_rate": m(float(r["false_refusal"]) for r in a),
        "correct_refusal_rate": m(float(r["correct_refusal"]) for r in u),
    }
    if any("judge" in r for r in a):
        agg["judge_faithfulness"] = m(r["judge"]["faithfulness"] for r in a if "judge" in r)
        agg["judge_relevancy"] = m(r["judge"]["relevancy"] for r in a if "judge" in r)
        agg["judge_correctness"] = m(r["judge"]["correctness"] for r in a if "judge" in r)
    return agg


def by_category(rows: list[dict]) -> dict:
    cats = defaultdict(list)
    for r in rows:
        cats[r["category"]].append(r)
    out = {}
    for c, rs in cats.items():
        a = [r for r in rs if r["answerable"]]
        out[c] = {"n": len(rs),
                  "recall": M.mean(r["retrieval"]["recall"] for r in a), "precision": M.mean(r["retrieval"]["precision"] for r in a),
                  "mrr": M.mean(r["retrieval"]["rr"] for r in a),
                  "answer_correct": M.mean(float(r["fact_recall"] == 1.0) for r in a) if a else M.mean(float(r["correct_refusal"]) for r in rs)}
    return out
