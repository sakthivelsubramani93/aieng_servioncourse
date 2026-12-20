# Key observations and learnings

All numbers below come from the captured sessions in `sample_outputs/` (reproduce with `python -m mcp_lab.demo --save`).

1. **The handshake is gone in the current spec (2026-07-28).** A modern session is `server/discover` (optional) followed by requests; the demo's modern session
   needed no `initialize` at all. The legacy session needs `server/discover` (rejected) -> `initialize` -> `notifications/initialized` = 5 messages before the first real operation.
   A client that must talk to both eras probes first and falls back; it must *not* fall back when a modern server says "unsupported version".
2. **Statelessness costs bytes.** The same `tools/call calculator` request is **309 bytes** in the modern era vs **115 bytes** in the legacy era,
   because each request repeats `_meta` (protocol version, client info, capabilities). The response grows too (276 vs 160 bytes: `resultType`, `_meta.serverInfo`).
   What you buy: any request can be served by any server instance - no sticky sessions.
3. **Three primitives, three owners of control.** Tools are model-controlled, resources are application-controlled, prompts are user-controlled.
   Picking the wrong primitive (e.g. a "tool" that merely returns a document) hurts: the model has to spend a turn fetching what the app could have attached.
4. **Two error channels matter.** `isError: true` lets the *model* read "Division by zero." or "Invalid arguments: 'max_results' must be <= 10." and retry.
   JSON-RPC errors (unknown tool, path traversal on a resource URI, unsupported version) are for the *client/host*. In the demo, 5 of 5 tool failures were recoverable
   by the model; the 6 protocol errors were not.
5. **The host is the trust boundary.** The server declared `add_note` as a writer and `delete_note` as destructive, but it is the host that turned that into
   "ask a human": the first delete was denied, the second approved. Annotations are hints from the server; an unannotated tool is treated as unsafe.
6. **Tool definitions cost context.** `tools/list` for just 5 small tools is **2,106 bytes (~500 tokens)**, paid on every model turn that includes the catalog.
   Ten tools from two servers double it. Keep catalogs small, descriptions precise, and use an allow-list.
7. **stdout is the wire.** A stdio server may write only protocol messages to stdout; the test-suite asserts that nothing else appears there and that the server exits when stdin closes.
8. **Sandboxing is mostly boring input validation.** Everything dangerous in this project is blocked by a few lines: `ast`-based arithmetic (no `eval`), resolve-then-check paths
   (blocks `..`, absolute paths, sub-folders and symlinks), schema validation, size limits, and a child process that does not inherit your environment.
9. **Namespacing prevents silent shadowing.** With two servers both exposing `calculator`, the host presents `sandbox__calculator` and `old__calculator`. Without that, the model (or an attacker) could pick the wrong one.
10. **SDKs move fast; read the version.** The Python SDK is now v2: `FastMCP` became `MCPServer`, and `ClientSession` plumbing became one `Client`. Code and tutorials written for v1 fail to import.
    Knowing the underlying messages made it possible to build both a server and a client from scratch in ~300 lines and to debug either side.

## Open questions to explore next

* Streamable HTTP transport and authorization (OAuth) for remote servers.
* Multi-round-trip requests ("input required") - the 2026-07-28 replacement for servers asking the client questions.
* Subscriptions (`subscriptions/listen`) for resources that change.
* Connecting the host loop to a real LLM via function calling (`host.to_openai_tools()` already produces the schema) and to the Day 14 LangGraph approval checkpoint.
