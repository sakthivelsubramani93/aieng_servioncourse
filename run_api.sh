#!/usr/bin/env bash
# Creates a venv, installs dependencies, starts the API + web page on http://localhost:8000  (API docs at /docs)
# No Hugging Face access?  EMBEDDER=hash ./run_api.sh
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt
echo "Web page: http://localhost:8000   API docs: http://localhost:8000/docs"
uvicorn rag.api:create_app --factory --port 8000
