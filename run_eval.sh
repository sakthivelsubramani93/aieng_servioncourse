#!/usr/bin/env bash
# One command: install, validate the golden set, evaluate, run the experiments. Results go to ./results/
# No Hugging Face access?  EMBEDDER=hash ./run_eval.sh
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt
python scripts/validate_golden.py
python scripts/run_eval.py --out results
python scripts/run_experiments.py --out results > /dev/null && echo "Experiments: results/experiments.md"
python scripts/metric_sanity_check.py --out results/metric_sanity_check.md > /dev/null && echo "Metric sanity check: results/metric_sanity_check.md"
