"""Run a pipeline config over the golden dataset and aggregate metrics (Steps 1, 2, 4)."""
from __future__ import annotations

from statistics import mean

from .kb import load_golden, load_kb
from .metrics import fact_coverage, groundedness, retrieval_metrics
from .pipeline import PipelineConfig, RAGPipeline

GROUND_PASS = 0.8


def evaluate_config(cfg: PipelineConfig, docs=None, golden=None) -> dict:
    docs, golden = docs or load_kb(), golden or load_golden()
    pipe = RAGPipeline(cfg, docs)
    rows = []
    for g in golden:
        r = pipe.answer(g["question"])
        gr = groundedness(r.answer, r.contexts)
        row = {"id": g["id"], "category": g["category"], "answerable": g["answerable"], "answer": r.answer,
               "retrieved_docs": r.retrieved_doc_ids, "abstained": r.abstained, "groundedness": gr["score"],
               "unsupported": gr["unsupported"], "context_words": sum(len(c.split()) for c in r.contexts)}
        if g["answerable"]:
            rm = retrieval_metrics(r.retrieved_doc_ids, g["reference_doc_ids"])
            row.update({f"ret_{k}": v for k, v in rm.items()})
            row["context_fact_recall"] = fact_coverage(" ".join(r.contexts), g["key_facts"])
            row["answer_fact_coverage"] = fact_coverage(r.answer, g["key_facts"])
            row["passed"] = row["answer_fact_coverage"] == 1.0 and gr["score"] >= GROUND_PASS and not r.abstained
            row["failure_reason"] = (None if row["passed"] else
                                     "abstained" if r.abstained else
                                     "retrieval_miss" if rm["hit"] == 0 else
                                     "missing_facts_in_context" if row["context_fact_recall"] < 1 else
                                     "answer_missing_facts" if row["answer_fact_coverage"] < 1 else "ungrounded")
        else:
            row["passed"] = r.abstained
            row["failure_reason"] = None if r.abstained else "hallucinated_instead_of_abstaining"
        rows.append(row)

    ans = [r for r in rows if r["answerable"]]
    unans = [r for r in rows if not r["answerable"]]
    agg = {
        "n_questions": len(rows), "n_answerable": len(ans), "n_unanswerable": len(unans),
        "retrieval_hit_rate": mean(r["ret_hit"] for r in ans),
        "retrieval_recall": mean(r["ret_recall"] for r in ans),
        "retrieval_precision": mean(r["ret_precision"] for r in ans),
        "retrieval_mrr": mean(r["ret_mrr"] for r in ans),
        "context_fact_recall": mean(r["context_fact_recall"] for r in ans),
        "answer_fact_coverage": mean(r["answer_fact_coverage"] for r in ans),
        "groundedness": mean(r["groundedness"] for r in rows),
        "abstention_accuracy": mean(float(r["abstained"]) for r in unans) if unans else 1.0,
        "overall_pass_rate": mean(float(r["passed"]) for r in rows),
        "avg_context_words": mean(r["context_words"] for r in rows),
    }
    agg = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in agg.items()}
    return {"config": cfg.to_dict(), "aggregate": agg, "questions": rows}
