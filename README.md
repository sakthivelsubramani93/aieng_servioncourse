# FDE Day 27 - Capstone: CXone Implementation Assistant

```bash
pip install -r requirements.txt
python -m unittest -v
python demo.py
uvicorn app.main:create_app --factory    # UI: http://127.0.0.1:8000  API docs: /docs
```

No API key is needed. Optional LLM summary: `pip install anthropic` and set `ANTHROPIC_API_KEY`.
Set `APP_API_KEY` to protect the API. See `docs/api_and_architecture.md`.
