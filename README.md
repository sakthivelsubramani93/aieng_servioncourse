# FDE Day 22 - Guardrails and Permissions for AI Agents

```bash
pip install -r requirements.txt
python -m unittest -v
python demo.py
```

Uses a mock planner, so no API key is needed. Python 3.10 to 3.13. To use a real LLM, pass any object with `plan(message) -> JSON string` to `Guardrail(planner=...)`.

Self-contained sample RAG data; replace the tools in `guardrails/tools.py` with your own read-only retrievers. See `docs/implementation_notes.md`, `reports/` and `notebook/`.
