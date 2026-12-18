#!/usr/bin/env bash
# Creates a virtualenv, installs dependencies and starts the API on http://localhost:8000  (Swagger UI at /docs)
# Offline / no Hugging Face access?  EMBEDDER=hash ./run_api.sh
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt
echo "Swagger UI: http://localhost:8000/docs   |   in another terminal: python scripts/api_client_demo.py"
uvicorn rag.api:create_app --factory --port 8000 --reload
