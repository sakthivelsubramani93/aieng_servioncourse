@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
pip install -q -r requirements.txt
echo Web page: http://localhost:8000   API docs: http://localhost:8000/docs
uvicorn rag.api:create_app --factory --port 8000
