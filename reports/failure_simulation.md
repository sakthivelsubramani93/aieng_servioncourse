# Failure simulation

| Scenario | Status | Retriever calls | Primary | Backup | Seconds | Request ID |
|---|---|---|---|---|---|---|
| Healthy | ok | 1 | 1 | 0 | 0.0 | cafef79c |
| Network failures then recovery | ok | 1 | 3 | 0 | 3.0 | ec66a829 |
| Tool failure then recovery | ok | 2 | 1 | 0 | 1.0 | 224645e2 |
| Timeout then recovery | ok | 1 | 2 | 0 | 2.0 | 48381c2c |
| Rate limit (retry-after 2s) | ok | 1 | 2 | 0 | 2.0 | 08dbbe43 |
| Empty response then recovery | ok | 1 | 2 | 0 | 1.0 | f9ef6764 |
| Primary down, backup model | degraded | 1 | 4 | 1 | 7.0 | e5b4c132 |
| Bad credentials, backup model | degraded | 1 | 1 | 1 | 0.0 | 661a003a |
| Retrieval unavailable | fallback | 4 | 0 | 0 | 7.0 | 67f4eb7a |
| Unexpected crash | fallback | 1 | 0 | 0 | 0.0 | 4751ccfb |

Cache: 2 requests, 1 retrieval call, 1 LLM call.
