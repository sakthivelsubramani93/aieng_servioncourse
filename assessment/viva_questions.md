# Self-check questions (answer before reading the key)
1. Why filter or authorise before retrieval rather than after generation?
2. What stops a missed prompt injection from changing anything here?
3. Why does the LangGraph flow have conditional edges?
4. What does MCP add over calling the function directly, and what does it cost here?
5. Which errors should be retried?
6. Why did "1,000 agents" become 0, and how was it caught?
7. Why is 9/9 acceptance scenarios not an accuracy score?

## Key
1. Text that never enters the context cannot leak.
2. Tools are read-only and only two exist.
3. To stop early when details are missing or tools fail.
4. A standard tool interface; a process start per request.
5. Transient ones (timeouts, 429, 5xx), for safe-to-repeat operations; not bad input or credentials.
6. The pattern matched only the digits after the comma; an acceptance scenario with an expected value caught it.
7. The builders wrote both the cases and the code; there is no independent labelled set.
