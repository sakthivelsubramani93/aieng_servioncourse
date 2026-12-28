# API and architecture

```mermaid
flowchart LR
  UI[Web UI] --> API[FastAPI] --> G[LangGraph: analyze, retrieve, draft]
  API <--> S[(SQLite sessions)]
  G --> C[MCP client] --> M[MCP server] --> R[BM25 knowledge and checklists]
  G -. optional .-> L[Claude]
```

| Endpoint | Purpose |
|---|---|
| POST /v1/requirements | `{message, session_id?}` → `AssistantResponse` |
| GET /v1/sessions/{id} | Structured needs and history |
| GET /health | Liveness |
| GET /docs | Interactive API docs (contract also in `openapi.json`) |

Statuses: `needs_input`, `draft_ready`, `partial` (gaps or a failed optional part), `unavailable`.

## Limits
- Knowledge notes are synthetic samples; replace them with approved documentation.
- No call is made to a CXone tenant.
- Requirement parsing is keyword based, with simple negation only.
- One shared API key: anyone holding it and a session ID can read that session. Add per-user identity before real use.
- One MCP process per request and in-process locks: fine for a demo, not for scale.
- The Day 26 human approval step is not included; every result is a draft for review.
- The optional LLM summary path has not been tested against the live API.
