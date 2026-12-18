"""Evaluate the RAG pipeline on the golden set.

  python scripts/run_eval.py                         # hybrid retrieval, current settings (env vars, see .env.example)
  python scripts/run_eval.py --mode vector --top-k 3
  python scripts/run_eval.py --answers my_answers.json      # score answers produced elsewhere, e.g. pasted from Claude
  python scripts/run_eval.py --judge                         # add LLM-as-judge scores (needs ANTHROPIC_API_KEY)
Writes <out>/eval_report.md, eval_results.json and eval_manual_review_sheet.csv.
"""
import argparse
import json
import os

import _bootstrap
from evalkit import ReplayGenerator, evaluate, load_golden, summary_table, write_reports
from evalkit.judge import ClaudeJudge
from rag import build_pipeline, get_settings

ROOT = _bootstrap.ROOT


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--golden", default=str(ROOT / "golden" / "golden_dataset.json"))
    ap.add_argument("--mode", default="hybrid", choices=["vector", "keyword", "hybrid"])
    ap.add_argument("--top-k", type=int, default=None)
    ap.add_argument("--answers", help="JSON {question id: answer text} to score instead of generating")
    ap.add_argument("--judge", action="store_true", help="also score with Claude as judge")
    ap.add_argument("--out", default=str(ROOT / "sample_outputs"))
    ap.add_argument("--stem", default="eval")
    a = ap.parse_args()

    golden = load_golden(a.golden)
    pipe = build_pipeline()
    if a.answers:
        pipe.generator = ReplayGenerator(json.load(open(a.answers)), golden)
    judge = ClaudeJudge(os.environ.get("ANTHROPIC_API_KEY", ""), get_settings().anthropic_model) if a.judge else None
    result = evaluate(pipe, golden, mode=a.mode, top_k=a.top_k, judge=judge)
    paths = write_reports(result, a.out, a.stem)
    print(summary_table(result))
    print("\nDiagnosis:", result["diagnosis"])
    print("Wrote:", ", ".join(paths.values()))


if __name__ == "__main__":
    main()
