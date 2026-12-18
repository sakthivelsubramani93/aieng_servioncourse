"""Who evaluates the evaluator? Feed the metrics answers whose quality we KNOW and check they react correctly.
A metric that scores everything 1.0 (like faithfulness on the offline extractive generator) tells you nothing,
so this is how you find out what each heuristic can and cannot see."""
import argparse
from pathlib import Path

import _bootstrap
from evalkit import metrics as M
from rag import build_pipeline
from rag.assembly import assemble

ROOT = _bootstrap.ROOT
Q = "How many days of annual leave do full-time employees get?"
FACTS = ["25"]
CASES = [
    ("good: exact", "Full-time employees receive 25 days of paid annual leave per calendar year [1].", "high faithfulness, facts found"),
    ("good: paraphrased", "Staff in full-time roles are entitled to 25 working days off every year [1].", "should still be faithful (known weak spot: lexical overlap)"),
    ("wrong number", "Full-time employees receive 30 days of paid annual leave per calendar year [1].", "faithfulness must drop, facts missing"),
    ("invented extra claim", "Full-time employees receive 25 days of paid annual leave per calendar year [1]. Unused days can be paid out in cash at year end.", "faithfulness 0.5 (second claim unsupported)"),
    ("fully invented", "Employees get unlimited vacation and can take it whenever they like.", "faithfulness 0"),
    ("true but not in context", "Core working hours are 10:00 to 16:00 local time [1].", "faithfulness 0: true in the KB, but the context given did not contain it (faithfulness is about the context, not the world); facts missing, relevancy low"),
    ("false refusal", "I can't find this in the provided documents.", "facts missing (0), no faithfulness score"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "sample_outputs" / "metric_sanity_check.md"))
    a = ap.parse_args()
    pipe = build_pipeline()
    hits = pipe.retriever.retrieve(Q, 4)
    pack = assemble(hits, budget_tokens=pipe.s.context_token_budget, max_chunks=4)
    ctx = [it.chunk for it in pack.items]
    lines = [f"# Metric sanity check (embedder `{pipe.embedder.name}`)", "",
             f"Question: *{Q}*  | context given: {', '.join(c.filename + ' > ' + c.section for c in ctx)}", "",
             "| case | answer | faithfulness | fact recall | relevancy | what we expect |", "|---|---|---|---|---|---|"]
    for name, ans, expect in CASES:
        f = M.faithfulness(ans, ctx)["score"]
        fr = M.fact_recall(ans, FACTS)["score"]
        rel = M.answer_relevancy(Q, ans, pipe.embedder)
        fmt = lambda v: "n/a" if v is None else f"{v:.2f}"
        lines.append(f"| {name} | {ans} | {fmt(f)} | {fmt(fr)} | {fmt(rel)} | {expect} |")
    lines += ["", "Read it like a test report: rows where the number does NOT match the expectation show a blind spot of that metric.", ""]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
