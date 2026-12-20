# fde-day15-MCP-Fundamentals

**Day 15/30 - AI Engineer (FDE) journey: MCP Fundamentals (Model Context Protocol)**

Hands-on study of the MCP **Host -> Client -> Server** architecture: run a sandboxed MCP server locally, connect a client,
explore **tools / resources / prompts**, execute tool calls, watch the real JSON-RPC messages, and put a **host with a safety policy** in front of it.

> **Heads-up: MCP changed in 2026.** The current spec revision (**2026-07-28**) is *stateless*: no `initialize` handshake, every request
> carries its protocol version in `_meta`, and `server/discover` replaces the handshake. The official Python SDK is now **v2**
> (`FastMCP` -> `MCPServer`, one `Client` object). Most tutorials still teach the older handshake model, so this project implements and compares **both eras**.

## Project layout

```
fde-day15-MCP-Fundamentals/
├── mcp_lab/
│   ├── capabilities.py   # the sandbox server's tools / resources / prompts + safety checks (no protocol code)
│   ├── server_raw.py     # MCP server FROM SCRATCH (stdlib): modern + legacy eras over stdio
│   ├── client_raw.py     # MCP client FROM SCRATCH: subprocess, probe -> fallback, wire log
│   ├── host.py           # HOST: many servers, namespaced catalog, allow-list, human approval, OpenAI tool schemas
│   ├── planner.py        # rule-based stand-in for the LLM (so the host loop runs offline)
│   ├── server_sdk.py     # the same server with the OFFICIAL SDK v2          (not executed where this was authored)
│   ├── client_sdk.py     # the same client with the OFFICIAL SDK v2          (not executed where this was authored)
│   ├── launch.py         # helpers to start this repo's servers
│   └── demo.py           # end-to-end run -> sample_outputs/
├── sandbox/docs/         # the only files the server may read
├── notebook/Day15_MCP_Fundamentals.ipynb   # self-contained Google Colab notebook
├── docs/
│   ├── mcp_architecture.md     # architecture note + Host/Client/Server diagrams (Mermaid)
│   ├── local_server_setup.md   # how to run/inspect/connect the server
│   └── observations.md         # key observations and learnings
├── sample_outputs/       # demo_run.md, wire_modern.jsonl, wire_legacy.jsonl
├── tests/test_mcp_lab.py # 40 tests (real subprocesses over real pipes)
└── scripts/build_notebook.py
```

## Quick start (no installs needed)

```bash
python -m mcp_lab.demo --save          # full walkthrough; writes sample_outputs/
python -m unittest discover -s tests -v
```

Talk to the server by hand:

```bash
echo '{"jsonrpc":"2.0","id":1,"method":"server/discover","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}}}' | python -m mcp_lab.server_raw
```

Official SDK variant (Python 3.11+): `pip install "mcp[cli]"` then `python -m mcp_lab.client_sdk`, or `mcp dev mcp_lab/server_sdk.py` for the Inspector.
A trusted **reference server** from the MCP project: `python -m mcp_lab.client_sdk --reference-time` (needs `uv`). Details in `docs/local_server_setup.md`.

## Google Colab

Upload `notebook/Day15_MCP_Fundamentals.ipynb` and **Run all**. Sections 1-10 are standard-library only; sections 11-12 (official SDK + reference server) are optional.

## What the demo shows

| Part | What you see |
|---|---|
| 1. Modern session | `server/discover` probe, tools/resources/templates/prompts discovery, 4 tool calls with raw wire messages, resource reads, a prompt |
| 2. Legacy server | the client probes, gets "method not found", falls back to `initialize` + `notifications/initialized`; same tools, different session mechanics |
| 3. Host | two servers (one per era) in one namespaced catalog; read-only tools run automatically, writes need a human (one approved, one denied); an allow-list blocks an unknown tool |
| 4. Errors and safety | tool errors (`isError`) vs protocol errors; code injection, path traversal, absolute paths, bad arguments, version mismatch all handled |

## Deliverables checklist

- [x] **MCP architecture note** - `docs/mcp_architecture.md`
- [x] **Host/Client/Server interaction diagram** - Mermaid diagrams in `docs/mcp_architecture.md` (architecture + modern and legacy sequence diagrams); ASCII version in the notebook
- [x] **Local MCP server setup details** - `docs/local_server_setup.md`
- [x] **Sample tool execution results** - `sample_outputs/demo_run.md` (+ raw wire logs)
- [x] **Key observations and learnings** - `docs/observations.md`
- [x] Google Colab notebook - `notebook/`

## What was verified, and what was not

* **Verified** (run in the authoring sandbox): the from-scratch server, client and host over real subprocess pipes in both protocol eras, the demo, all 40 tests, and every runnable notebook cell.
* **Not executed** there (no network access to install packages): `server_sdk.py`, `client_sdk.py`, notebook sections 11-12, and the reference-server step.
  They were written from the official Python SDK v2 documentation and syntax-checked only. Please run them once and check `mcp version` if an import fails.
* The error codes and `resultType` / cache fields in the teaching server follow the spec pages and implementation notes consulted; use the spec schema as the source of truth for production.

## Ideas to extend

Streamable HTTP + OAuth for a remote server · drive `MCPHost` with a real LLM via `host.to_openai_tools()` · plug the approval step into the Day 14 LangGraph `interrupt()` checkpoint ·
multi-round-trip ("input required") tools · `subscriptions/listen` for changing resources · try the MCP Inspector against both servers.
