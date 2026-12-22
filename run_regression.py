#!/usr/bin/env python
"""Step 7 - regression testing against a stored baseline.

  python run_regression.py --save-baseline          # (re)create baselines/baseline.json from CONFIGS['baseline']
  python run_regression.py --candidate all          # compare every candidate config to the baseline
  python run_regression.py --candidate terse_prompt
Exit code 1 if any candidate regresses (use in CI).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from fde_eval.evaluation import evaluate_config  # noqa: E402
from fde_eval.pipeline import CONFIGS  # noqa: E402
from fde_eval.regression import compare, load_baseline, save_baseline  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--save-baseline", action="store_true")
    ap.add_argument("--candidate", default="all")
    a = ap.parse_args()

    if a.save_baseline:
        print("baseline saved to", save_baseline(evaluate_config(CONFIGS["baseline"])))
        return 0
    base = load_baseline()
    names = [n for n in CONFIGS if n != "baseline"] if a.candidate == "all" else [a.candidate]
    worst = 0
    for n in names:
        c = compare(base, evaluate_config(CONFIGS[n]))
        print(f"\n=== {n}: {c['verdict']} ===")
        for m in c["metrics"]:
            flag = "  <-- REGRESSION" if m["status"] == "REGRESSION" else ""
            print(f"  {m['metric']:<24} {m['baseline']:<7} -> {m['candidate']:<7} ({m['delta']:+}){flag}")
        print("  newly failing:", c["newly_failed"] or "none", "| newly passing:", c["newly_passing"] or "none")
        worst |= c["verdict"] == "FAIL"
    return int(worst)


if __name__ == "__main__":
    sys.exit(main())
