# Architecture walkthrough

1. **Web UI** sends `{message, session_id}` and renders results as plain text.
2. **FastAPI** checks the key and schema, rejects suspicious instructions, masks personal data (`app/main.py`, `app/safety.py`).
3. **LangGraph** runs analyze → retrieve → draft with early exits (`app/workflow.py`).
4. **MCP** client calls a server with two read-only tools (`app/tools_client.py`, `app/mcp_server.py`).
5. **RAG**: BM25 over `data/knowledge` (`app/rag.py`); each recommendation cites its file.
6. **Sessions** in SQLite (`app/sessions.py`).

Diagram and API contract: `docs/api_and_architecture.md`, `docs/openapi.json`.

## Likely questions
- *Where is the LLM?* Optional summary only, and untested against the live API. The demo is retrieval-based.
- *Does it change CXone?* No. There is no tenant connection.
- *Why BM25, not vectors?* Small sample set and no external service; vectors are a later step.
- *How accurate is it?* Acceptance scenarios pass, but they were written by the builders. No independent evaluation yet.
