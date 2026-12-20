# Local MCP server setup

## What runs where

```
your terminal / notebook
  └─ MCP client  ──spawns──►  python -m mcp_lab.server_raw     (a subprocess; talks over stdin/stdout)
                                └─ can read   sandbox/docs/*.md|txt     (nothing else)
                                └─ can write  sandbox/workspace/notes.json (nothing else)
```

## Requirements

* Python 3.9+ for the from-scratch server, client, host and demo (**no packages to install**).
* Python 3.11+ and `pip install "mcp[cli]"` for the official-SDK files (`server_sdk.py`, `client_sdk.py`).
* Node.js (`npx`) only if you want the MCP Inspector UI.

## 1. Run the end-to-end demo (nothing to install)

```bash
python -m mcp_lab.demo            # prints the whole transcript
python -m mcp_lab.demo --save     # also writes sample_outputs/
python -m unittest discover -s tests -v
```

The demo copies the sample documents into a throw-away temp folder, so it never modifies `sandbox/`.

## 2. Talk to the server by hand (see the protocol)

The server waits on stdin, so just pipe a JSON-RPC message in:

```bash
echo '{"jsonrpc":"2.0","id":1,"method":"server/discover","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}}}' \
  | python -m mcp_lab.server_raw
```

Then a tool call (note that every modern request carries its version in `_meta`):

```bash
echo '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"calculator","arguments":{"expression":"12*(3+4)"},"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}}}' \
  | python -m mcp_lab.server_raw
```

Run it interactively with `python -m mcp_lab.server_raw` and paste one JSON message per line (Ctrl-D to exit).
Use `--legacy-only` to make it behave like a pre-2026 server (it then requires `initialize` + `notifications/initialized`).

Environment variable: `MCP_LAB_SANDBOX=/path/to/sandbox` points the server at another sandbox folder (must contain `docs/`).

## 3. Use the Python client / host

```python
from mcp_lab.client_raw import RawMCPClient
from mcp_lab.launch import raw_server_config

cfg = raw_server_config()
with RawMCPClient(cfg.command, env=cfg.env, cwd=cfg.cwd) as client:
    print(client.mode, client.protocol_version, client.server_info)
    print([t["name"] for t in client.list_tools()])
    print(client.call_tool("calculator", {"expression": "12*(3+4)"})["structuredContent"])
```

## 4. Official SDK (v2) version of the same server  *(not executed in the environment this repo was authored in)*

```bash
pip install "mcp[cli]"              # installs SDK v2 (Python 3.11+)
python -m mcp_lab.client_sdk        # launches mcp_lab/server_sdk.py as a subprocess and explores it
mcp dev mcp_lab/server_sdk.py       # opens the MCP Inspector against it (needs npx)
```

Written against the v2 documentation: `MCPServer` (`from mcp.server import MCPServer`, formerly `FastMCP`), `@mcp.tool()`,
`@mcp.resource()`, `@mcp.prompt()`, `mcp.run()` (stdio by default) and `Client(StdioServerParameters(...))`.
If an import fails, check the installed version with `mcp version` and the v2 migration guide.

## 5. A trusted reference server from the MCP project

The project maintains reference servers (Everything, Memory, Sequential Thinking, Time). They are educational examples, not production software.

```bash
python -m mcp_lab.client_sdk --reference-time        # needs `uv`; runs:  uvx mcp-server-time
npx -y @modelcontextprotocol/server-everything       # a reference server exercising every feature (Node.js)
```

Checklist before running **any** third-party server:

1. Prefer official / registry-listed publishers; pin the version; skim the source.
2. Run in a throw-away directory or container with no secrets in the environment.
3. Pass only the environment variables it needs (`StdioServerParameters(env=...)`; the SDK does not inherit yours).
4. Keep its file/network access as narrow as the task allows.
5. Put a human in front of write/delete/send/spend tools and log every call.

## 6. Connect a real host (optional)

Hosts that launch local servers take a JSON entry like this (file location differs per host; see the SDK docs page "Connect to a real host"):

```json
{
  "mcpServers": {
    "mcp-lab": {
      "command": "python",
      "args": ["-m", "mcp_lab.server_raw"],
      "env": { "PYTHONPATH": "/absolute/path/to/fde-day15-MCP-Fundamentals" }
    }
  }
}
```

`server_raw.py` implements only what this exercise needs (no pagination, subscriptions or notifications); for a real host prefer the SDK server.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| The server prints nothing and "hangs" | Normal: it is waiting for a client on stdin. |
| `ModuleNotFoundError: mcp_lab` when launching a server | Run from the project root, or set `PYTHONPATH` to it. |
| Client raises `TimeoutError` | The server crashed on start; read `client.stderr_lines`. |
| Garbage / parse errors | Something printed to stdout. In a stdio server only protocol messages may go to stdout; use stderr for logs. |
| `ImportError: FastMCP` or `mcp.server.fastmcp` | v1 code on SDK v2. Use `from mcp.server import MCPServer`. |
