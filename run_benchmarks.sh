#!/usr/bin/env bash
# Runs the chunking comparison and the hardening report into ./results.  EMBEDDER=hash ./run_benchmarks.sh  (offline)
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt
python scripts/validate_golden.py
python scripts/compare_chunking.py --out results > /dev/null && echo "results/chunking_comparison.md"
python scripts/eval_hardening.py --out results/hardening_report.md > /dev/null && echo "results/hardening_report.md"
