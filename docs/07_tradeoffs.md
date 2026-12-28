# Architecture trade-offs

| Decision | Chosen | Alternative | Why, and what it costs |
|---|---|---|---|
| Orchestration | Fixed LangGraph flow | Free-form agent loop | Predictable and testable, less flexible |
| Agents | Four narrow roles | One large prompt | Easier to evaluate, more calls |
| Models | Small for checks, larger for design | One model | Cheaper and faster, two sets of evals |
| Execution | Asynchronous job | Synchronous request | Survives long generation, needs queue and status UI |
| Vector store | pgvector | Dedicated vector DB | One system to run, may need migration at large scale |
| Integration | Own MCP server | Community CXone MCP server | Control over permissions, more build effort |
| Autonomy | Human approval, sandbox only | Direct deployment | Safer, slower delivery |
| Caching | Retrieval and prompt cache | Cache final answers | Avoids stale or cross-user answers, smaller saving |
| Scaling | Stateless API and workers, state in Postgres | In-memory state | Horizontal scale, database becomes the bottleneck to watch |
