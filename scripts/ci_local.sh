#!/usr/bin/env bash
# The same checks CI runs (except the Docker job).
set -euo pipefail
cd "$(dirname "$0")/.."
ruff check .
ruff format --check .
python -m pytest -q
pip-audit -r requirements-dev.txt
echo "LOCAL CI PASSED"
