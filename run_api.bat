@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
pip install -q -r requirements.txt
echo Swagger UI: http://localhost:8000/docs   ^|   in another terminal: python scripts\api_client_demo.py
uvicorn rag.api:create_app --factory --port 8000 --reload
