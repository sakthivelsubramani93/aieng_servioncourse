"""Step 8 - build the evaluation report (markdown + json)."""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime

from . import REPORT_DIR
from .evaluation import evaluate_config
from .kb import load_golden, load_kb
from .pipeline import CONFIGS, RAGPipeline
from .regression import compare, load_baseline
from .suites import run_schema_suite, run_tool_suite

REASON_NOTES = {
    "abstained": "the extractive generator abstained: the question's wording overlaps too little with the document text (abstention threshold trades missed answers against hallucination).",
    "retrieval_miss": "no reference document was retrieved.",
    "missing_facts_in_context": "retrieval found the right document but the chunk/top-k setting cut away the sentence holding the needed fact.",
    "answer_missing_facts": "the needed fact was retrieved, but the generator dropped it from the final answer.",
    "ungrounded": "the answer contained claims not supported by the retrieved text.",
    "hallucinated_instead_of_abstaining": "the question has no answer in the documents, but the system answered anyway.",
}


def _table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def build_report(write: bool = True) -> tuple[str, dict]:
    docs, golden = load_kb(), load_golden()
    results = {n: evaluate_config(c, docs, golden) for n, c in CONFIGS.items()}
    base = results["baseline"]
    stored = load_baseline()
    schema_rows, tool_rows = run_schema_suite(), run_tool_suite(RAGPipeline(CONFIGS["baseline"], docs))
    comparisons = {n: compare(stored, r) for n, r in results.items() if n != "baseline"}
    ragas_path = REPORT_DIR / "ragas_results.json"
    ragas = json.loads(ragas_path.read_text()) if ragas_path.exists() else None

    L = [f"# Day 20 – Evaluation & Regression Report", f"_Generated {datetime.now():%Y-%m-%d %H:%M}_\n"]
    a = base["aggregate"]
    L += ["## 1. Executive summary",
          f"* Golden dataset: **{a['n_questions']} questions** ({a['n_answerable']} answerable, {a['n_unanswerable']} unanswerable) over a {len(docs)}-document knowledge base.",
          f"* Baseline (`{base['config']['name']}`): retrieval hit-rate **{a['retrieval_hit_rate']}**, MRR **{a['retrieval_mrr']}**, answer fact coverage **{a['answer_fact_coverage']}**, groundedness **{a['groundedness']}**, overall pass rate **{a['overall_pass_rate']}**.",
          f"* Schema validation: **{sum(r['passed'] for r in schema_rows)}/{len(schema_rows)}** cases behave as expected. Tool correctness: **{sum(r['passed'] for r in tool_rows)}/{len(tool_rows)}** cases pass (rule-based router).",
          "* Regression checks: " + "; ".join(f"`{n}` → **{c['verdict']}**" for n, c in comparisons.items()) + ".",
          "* Ragas (LLM-judged): " + ("see section 4." if ragas else "**not run in this report** – needs an API key (`python run_eval.py --ragas`)."), ""]

    L += ["## 2. Golden dataset", _table(["category", "questions"], sorted(Counter(g["category"] for g in golden).items())),
          "\nThe knowledge base is a fictional company so the model cannot answer from pre-training memory – any correct answer must come from retrieval. "
          "Each answerable question lists `reference_doc_ids` and `key_facts` (strings that must appear in a correct answer); two questions are deliberately unanswerable to test abstention.\n"]

    L += ["## 3. Retrieval & groundedness (baseline, deterministic metrics)",
          _table(["metric", "value"], [(k, v) for k, v in a.items() if k not in ("n_questions", "n_answerable", "n_unanswerable")]), ""]
    fails = [q for q in base["questions"] if not q["passed"]]
    L.append("**Failures in baseline:** " + ("none" if not fails else ""))
    for q in fails:
        L.append(f"* `{q['id']}` – {q['failure_reason']}: {REASON_NOTES.get(q['failure_reason'], '')}")
    L.append("")
    L += ["Note: retrieval precision is ~0.49 by design – chunks from neighbouring documents are returned alongside the reference one because top-k=3; recall/MRR are what protect answer quality here.\n"]

    L.append("## 4. Ragas evaluation")
    if ragas:
        L += [f"Config `{ragas['config']['name']}` · {ragas['n_samples']} answerable questions.", _table(["metric", "mean"], ragas["aggregate"].items()),
              f"\n_{ragas['note']}_\n"]
    else:
        L += ["Not executed here (no LLM credentials available when this report was generated). Run:\n", "```bash\npython run_eval.py --ragas   # or the Colab notebook\n```",
              "This evaluates Faithfulness, LLMContextPrecisionWithReference, LLMContextRecall and ResponseRelevancy and writes `reports/ragas_results.json`; re-run `python build_report.py` to include them.\n"]

    L += ["## 5. Schema validation", _table(["case", "expected valid", "valid", "passed"], [(r["case"], r["expected_valid"], r["valid"], "✅" if r["passed"] else "❌") for r in schema_rows]), ""]
    L += ["## 6. Tool correctness",
          _table(["id", "query", "expected", "got", "args ok", "result ok", "passed"],
                 [(r["id"], r["query"][:55], r["expected_tool"], r["got_tool"], r["args_ok"], r["result_ok"], "✅" if r["passed"] else "❌") for r in tool_rows]), ""]

    L.append("## 7. Regression testing (candidate vs stored baseline)")
    L.append("Rule: a metric drop of more than 5 percentage points (the company release gate) or any previously-passing question that now fails blocks the change.\n")
    for n, c in comparisons.items():
        cfg = CONFIGS[n].to_dict()
        diff = {k: v for k, v in cfg.items() if v != CONFIGS["baseline"].to_dict()[k] and k != "name"}
        L += [f"### `{n}` → **{c['verdict']}**", f"Change vs baseline: `{diff}`",
              _table(["metric", "baseline", "candidate", "Δ", "status"], [(m["metric"], m["baseline"], m["candidate"], m["delta"], m["status"]) for m in c["metrics"]]),
              f"\nNewly failing questions: {c['newly_failed'] or 'none'} · newly passing: {c['newly_passing'] or 'none'}\n"]
        reasons = Counter(q["failure_reason"] for q in results[n]["questions"] if q["id"] in c["newly_failed"])
        for r, k in reasons.items():
            L.append(f"* {k}× {r}: {REASON_NOTES.get(r, '')}")
        L.append("")

    L += ["## 8. Observations",
          "* Retrieval was **not** the weak point of the baseline (hit-rate/MRR 1.0 on a small corpus); the one failure comes from the abstention threshold in the generator – a reminder to evaluate retrieval and generation **separately**.",
          "* Aggressive chunking + `top_k=1` raised precision to 1.0 (it looks like an improvement on a single metric!) but lost facts living in neighbouring sentences and made the system answer an unanswerable question. Always gate on a *panel* of metrics.",
          "* The terse-prompt/1-sentence variant kept retrieval and groundedness intact yet lost multi-fact answers: answers that are 100% grounded can still be incomplete.",
          "* `wider_retrieval` (top_k=5) shows a neutral change passes the gate: precision fell but no quality metric regressed.",
          "* The abstention threshold (0.28) was calibrated on this same golden set, so baseline numbers are optimistic – use a held-out split for tuning.\n"]

    L += ["## 9. Evaluator limitations (why humans stay in the loop)",
          "* **Lexical metrics** (key-fact match, term-overlap groundedness) are reproducible and free, but a correct paraphrase can be flagged as ungrounded and a wrong answer using document words can pass (see `tests/test_groundedness.py`).",
          "* **LLM judges (Ragas)** are non-deterministic, depend on the judge model and can be lenient toward fluent text; they also score reference-based metrics poorly for questions with no answer.",
          "* A 20-question golden set can detect large regressions only; differences of a few points are noise.",
          "* Spot-check a sample of failures *and* passes by hand every release; have domain experts review golden answers quarterly.\n"]

    L += ["## 10. Recommendations",
          "1. Grow the golden set to 50–100 questions with a held-out split; add paraphrased, multi-hop and adversarial questions, and mine real production failures from Langfuse traces (Day 19).",
          "2. Replace the lexical abstention rule with a calibrated relevance score (reranker or LLM check) and report the precision/recall trade-off between answering and abstaining.",
          "3. Run this suite in CI on every prompt/model/retrieval change; block on the metric panel, not a single number; store each run's results as a versioned baseline.",
          "4. Combine deterministic metrics (cheap, every commit) with Ragas/LLM-judge runs (nightly) and a monthly human review of 20 random cases.",
          "5. Use hybrid or dense retrieval + reranking before raising corpus size; re-measure recall@k and MRR as documents are added.",
          "6. Keep structured-output schemas strict (`additionalProperties: false`) and add a one-shot repair retry; track the repair rate as a quality signal.",
          "7. Log tool-selection errors as traces and add each one to `tool_cases.json`; evaluate the LLM router against the rule-based baseline.\n"]

    md = "\n".join(L)
    payload = {"results": {n: r["aggregate"] for n, r in results.items()}, "comparisons": comparisons,
               "schema_suite": schema_rows, "tool_suite": tool_rows}
    if write:
        REPORT_DIR.mkdir(exist_ok=True)
        (REPORT_DIR / "evaluation_report.md").write_text(md)
        (REPORT_DIR / "eval_results.json").write_text(json.dumps(payload, indent=2, default=str))
    return md, payload
