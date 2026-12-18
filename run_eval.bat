@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
pip install -q -r requirements.txt
python scripts\validate_golden.py
python scripts\run_eval.py --out results
python scripts\run_experiments.py --out results > nul
python scripts\metric_sanity_check.py --out results\metric_sanity_check.md > nul
echo Results are in the results folder
