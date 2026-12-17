#!/usr/bin/env bash
# One-command start: creates a virtualenv, installs dependencies, starts the API on http://localhost:8000
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt
echo "API docs (Swagger UI): http://localhost:8000/docs"
echo "In another terminal run:  python scripts/ingest_samples.py"
uvicorn app.main:create_app --factory --reload --port 8000
