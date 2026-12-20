# Day 16 - Local MCP server with two read-only tools (Python, FastMCP)

A local Model Context Protocol server over **stdio** exposing:

| Tool | What it does | Required args | Optional args |
|---|---|---|---|
| `search_documents` | BM25 keyword search over a local knowledge base (8 policy/runbook/FAQ files from Day 11). Returns file, section, score, passage. | `query` (1-300 chars) | `top_k` (1-10, default 3), `document` (bare filename) |
| `get_checklist` | Returns a checklist for a scenario (`onboarding`, `incident_response`, `expense_report`, `security_review`), extended by requirement tags (e.g. `remote`, `travel`, `customer-data`). | `scenario` | `requirements` (list, max 10 tags) |

Both tools carry MCP annotations `readOnlyHint=true, destructiveHint=false` and a plain-language description (visible to the model).

## Quick start
```bash
pip install -r requirements.txt          # mcp>=1.2,<2  (see note below), pydantic, pytest
python client/run_client.py              # real MCP client <-> server over stdio, writes outputs/sample_outputs.txt
python -m pytest -q tests                # 44 tests
```
Or open `notebook/day16_mcp_server_colab.ipynb` in Google Colab and Run all (it writes all files itself).

**SDK version note:** `mcp` 2.x renamed `FastMCP` to `MCPServer`. This project uses the 1.x API (`from mcp.server.fastmcp import FastMCP`), which is what most tutorials/the course use, so `requirements.txt` pins `mcp<2`. Tested with mcp 1.30.0, Python 3.13.

## Layout
```
server/mcp_server.py   FastMCP server: tool schemas, descriptions, annotations (stdio)
server/core.py         BM25 index, checklist builder, all validation (no MCP imports)
client/mcp_client.py   reusable stdio client helper (official SDK ClientSession)
client/run_client.py   demo + error cases + read-only hash proof -> outputs/sample_outputs.txt
data/kb/               knowledge base (.md/.txt)         data/checklists.json  checklist templates
tests/                 test_core.py (unit) + test_mcp_e2e.py (real client + real server subprocess)
outputs/               sample_outputs.txt (real run), test_results.txt
notebook/              Colab notebook
```

## Setup notes: connecting a host
Use absolute paths. stdout is the protocol channel, so the server logs only to stderr.
- **Claude Code:** `claude mcp add northwind-knowledge -- python3 -I /ABS/PATH/server/mcp_server.py`
- **Claude Desktop** (`claude_desktop_config.json`):
  `{"mcpServers": {"northwind-knowledge": {"command": "python3", "args": ["-I", "/ABS/PATH/server/mcp_server.py"]}}}`
  (if the system python lacks `mcp`, point `command` at the venv's python.)
- **MCP Inspector:** `npx @modelcontextprotocol/inspector python3 server/mcp_server.py`

## Validation (two layers)
1. **Schema layer (pydantic via FastMCP):** required `query`/`scenario`, types, `top_k` 1-10, query length 1-300, max 10 requirements. Visible in `tools/list` as JSON Schema (`required`, `minLength`, `maximum`...).
2. **Semantic layer (`core.py`):** blank/whitespace query, stopword-only query, unknown scenario/document (error lists valid values), path traversal (`../`, `/`, `\`) rejected - `document` is checked against an allow-list of indexed filenames anyway.
Every failure becomes an MCP tool result with `isError=true` and a readable message; the server keeps running. Unknown requirement tags are *not* errors: they are returned in `requirements_ignored`. No match is *not* an error: `results: []`.

## Read-only verification
- `outputs/sample_outputs.txt`: SHA-256 of all 9 files under `data/` before and after 5 good + 13 bad calls (plus a final health call): identical.
- `tests/test_mcp_e2e.py` repeats the hash check; `test_core_has_no_write_apis` fails if the source contains write/delete/subprocess APIs; another test asserts no tool name contains write/delete/update/create/save.
- Honest caveat: the "no write APIs" test is a source grep (a guard rail, not a sandbox). The real guarantee is that the code only ever reads files. Running the server under an OS user without write permission on `data/` would enforce it.

## Results (from real runs, see outputs/)
- 44 tests passed (unit + real stdio client).
- 2 tools discovered via `tools/list`; both called successfully via `tools/call`.
- 13 invalid calls (missing/empty/oversized/wrong-type args, bad enum, path traversal, unknown tool) all returned errors; a normal call right after still worked.

## Honest limits
- **Not tested inside Claude Desktop or a model-driven host.** I tested with the official MCP Python client over stdio and verified `claude mcp add` accepts the command, but its health check needs an interactive folder-trust step I could not do here, so no LLM actually chose and called these tools in my testing.
- Search is keyword BM25, not semantic: paraphrases without shared words can miss, and short passages can outrank the best one (e.g. "password length" ranks a support-playbook paragraph above the security policy's Passwords section in my run). Fine for a demo; Day 9/11's hybrid retrieval would fix it.
- The index is built once at server start; if you edit `data/kb/`, restart the server.
- Checklist items are marked `origin: kb` (derived by hand from the KB documents) or `template-addition` (generic extras, 3 of them). They are not generated on the fly by an LLM, and I did not re-verify them against future edits of the KB.
- stdio only (no HTTP/SSE transport, no auth).
- Company data is the fictional "Northwind" sample from Day 11 (the PDF was converted to markdown text).
