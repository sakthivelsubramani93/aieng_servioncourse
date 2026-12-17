@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
pip install -q -r requirements.txt
echo API docs (Swagger UI): http://localhost:8000/docs
echo In another terminal run:  python scripts\ingest_samples.py
uvicorn app.main:create_app --factory --reload --port 8000
