# Code review (v1.0)

Reviewed by Claude, which also wrote the code, so get an independent human review too.

| # | Severity | Finding | Status |
|---|---|---|---|
| R1 | High | Any key holder with a session ID can read the session (`app/main.py`) | Open: add per-user identity |
| R2 | High | API is open when `APP_API_KEY` is unset | Open: require it outside local use |
| R3 | Medium | A lock was kept per session ID, growing without limit | Fixed: 64 shared locks |
| R4 | Medium | No Dockerfile or CI in the capstone | Fixed; CI not yet run on GitHub |
| R5 | Medium | No rate limit, body size limit or session expiry | Open |
| R6 | Medium | Blocking SQLite calls inside async handlers | Open: acceptable at demo load |
| R7 | Low | Lint errors and unused import | Fixed |
| R8 | Low | Optional `anthropic` package is unpinned and that path untested | Open |
| R9 | Low | New MCP process for every request (about 1 s) | Open |

Good: typed contract, small modules, read-only tools, data masking, explicit fallback states.
