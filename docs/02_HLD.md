# High-level design

```mermaid
flowchart LR
  U[Web UI] --> G[API gateway: SSO, rate limit] --> A[FastAPI service]
  A --> Q[Job queue] --> O[LangGraph orchestrator]
  O --> R1[Requirement analyst] & R2[Retriever] & R3[Solution architect] & R4[Validator]
  R2 --> V[(Postgres + pgvector)]
  K[Approved documents] --> I[Ingest: scan, redact, chunk, embed] --> V
  R1 & R3 & R4 --> L[LLM gateway: redaction, retries, budgets]
  O --> H{Human approval}
  H -->|approved| M[MCP tool server] --> C[CXone APIs - sandbox tenant]
  O -->|read-only lookups| M
  O --> S[(State, audit, traces)]
```

| Component | Responsibility | Choice |
|---|---|---|
| API | Auth, submit, status, approval | FastAPI |
| Orchestrator | State, branching, pause and resume | LangGraph with a Postgres checkpointer |
| Knowledge | Hybrid search filtered by tenant | pgvector plus full-text |
| Models | Extraction and checks / design | Claude Haiku 5.5 / Claude Sonnet 5.6 |
| Tools | Narrow, typed CXone operations | Own MCP server |
| Observability | Traces, tokens, cost, latency | Langfuse |

## Data flow
Requirement → redact → extract structured needs → retrieve → draft → validate (one revision) → human review → export, or a draft-only tool write.

## CXone integration notes
- API access requires credentials obtained by registering with NiCE. Confirm the exact endpoints in the developer portal; this design does not assume endpoint paths.
- Keep secrets in Integration Hub connections, not in Studio script text.
- Start read-only. Add draft writes to a sandbox tenant only after review.

## Reliability
Per-call timeouts, backoff on transient errors and 429s, backup model, checkpointed workflow, idempotency key on every write, deterministic "needs manual review" result when retries run out.
