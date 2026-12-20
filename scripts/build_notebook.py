"""Regenerate notebook/Day15_MCP_Fundamentals.ipynb from the package sources (self-contained for Colab).

The notebook writes the server and the sandbox documents to disk with %%writefile, then runs the real client/host
code against it - the same code as the repository, so the two cannot drift apart.
Usage:  python scripts/build_notebook.py
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "mcp_lab")
OUT = os.path.join(ROOT, "notebook", "Day15_MCP_Fundamentals.ipynb")


def module_source(name: str, keep_main: bool = True) -> str:
    with open(os.path.join(PKG, f"{name}.py"), encoding="utf-8") as fh:
        text = fh.read()
    text = re.sub(r'^""".*?"""\n', "", text, count=1, flags=re.S)                  # module docstring
    text = re.sub(r"^from mcp_lab[^\n]*\((?:.|\n)*?\)\n", "", text, flags=re.M)    # multi-line intra-package imports
    lines = [l for l in text.splitlines() if not l.startswith("from mcp_lab")]
    return "\n".join(lines).strip() + "\n"


def read(path: str) -> str:
    with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
        return fh.read()


def md(t):
    return {"cell_type": "markdown", "metadata": {}, "source": t.strip("\n").splitlines(True)}


def code(t):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": t.strip("\n").splitlines(True)}


def writefile(path: str, body: str):
    return code(f"%%writefile {path}\n{body}")


server_source = module_source("capabilities") + "\n\n" + module_source("server_raw")
sdk_server_source = module_source("server_sdk").replace("from mcp_lab import capabilities as cap", "")
sdk_server_source = "import mcp_server as cap\n" + sdk_server_source   # the notebook's server file doubles as the shared logic module

cells = [
    md("""
# 🚀 Day 15/30 – MCP Fundamentals (Model Context Protocol)

**Goal:** understand the MCP *Host → Client → Server* architecture by running a sandboxed server locally, connecting a client,
exploring **tools / resources / prompts**, executing tool calls and watching the actual JSON-RPC messages.

| Deliverable | Where in this notebook |
|---|---|
| Architecture note + Host/Client/Server diagram | §1 (and `docs/mcp_architecture.md` in the zip) |
| Local MCP server setup | §2 – §3 |
| Explore tools, resources, prompts | §5 – §7 |
| Sample tool execution results | §6 |
| Host: many servers, policy, human approval | §9 |
| Errors & safety | §10 |
| Official Python SDK (v2) + a real reference server | §11 – §12 |
| Key observations | §13 |

> ✅ §1–§10 use **only the Python standard library** (a from-scratch server and client, so you can *see* the protocol). §11–§12 use the official SDK and are optional.
>
> ℹ️ The current spec revision is **2026-07-28**: it is **stateless** (no `initialize` handshake; every request carries its protocol version in `_meta`; `server/discover` replaces the handshake).
> Older tutorials teach the handshake model (2025-11-25 and earlier). This notebook shows **both** and how a client negotiates between them.
"""),
    md("""
## 1. Architecture

```
                           ┌───────────────────────── HOST (the AI application) ─────────────────────────┐
   user  ◄──────────────►  │  LLM + agent loop + POLICY (allow-list, human approval)                      │
                           │     │                │                                                       │
                           │  MCP client A     MCP client B      (one client per server connection)       │
                           └─────┬────────────────┬──────────────────────────────────────────────────────┘
                                 │ stdio          │ Streamable HTTP
                                 ▼                ▼
                          MCP server A       MCP server B  (remote)
                          (local subprocess)
                           ├─ TOOLS      actions the MODEL can invoke        (e.g. calculator, add_note)
                           ├─ RESOURCES  read-only context, by URI           (e.g. docs://handbook.md)
                           └─ PROMPTS    reusable templates a USER selects   (e.g. summarize_doc)
```

* **Host** – the AI app. Owns the model, creates one **client** per server and decides what the model may do.
* **Client** – lives inside the host; keeps one connection to one server (speaks JSON-RPC 2.0).
* **Server** – exposes capabilities. It *never* runs the model; it only answers requests.
* **Why MCP?** Without a standard, N apps × M tools = N×M custom integrations. With MCP it is N + M.
"""),
    md("## 2. Set up the sandbox\nThe server may only read `sandbox/docs` and only write `sandbox/workspace/notes.json`."),
    code("import os, sys, json\nos.makedirs('sandbox/docs', exist_ok=True)\nos.makedirs('sandbox/workspace', exist_ok=True)\nprint('working dir:', os.getcwd())"),
    writefile("sandbox/docs/handbook.md", read("sandbox/docs/handbook.md")),
    writefile("sandbox/docs/faq.md", read("sandbox/docs/faq.md")),
    writefile("sandbox/docs/mcp_primer.md", read("sandbox/docs/mcp_primer.md")),
    md("""
## 3. The server (written to disk, launched as a subprocess)
`capabilities` part = *what* the server offers (tools, resources, prompts, with safety checks).
`server_raw` part = the MCP wire protocol: JSON-RPC over stdin/stdout, **both eras**.
Read it – it is about 150 lines of protocol code.
"""),
    writefile("mcp_server.py", server_source),
    md("## 4. The client and the host\nThe real code from the repository: a stdio client with version negotiation + a host with policy."),
    code(module_source("client_raw")),
    code(module_source("host")),
    code(module_source("planner")),
    code("""
from pathlib import Path

SANDBOX = str(Path('sandbox').resolve())

def server_config(name='sandbox', legacy_only=False):
    command = [sys.executable, 'mcp_server.py'] + (['--legacy-only'] if legacy_only else [])
    return ServerConfig(name=name, command=command, env=minimal_env({'MCP_LAB_SANDBOX': SANDBOX}))

def short(msg, width=170):
    text = json.dumps(msg, separators=(',', ':'))
    return text if len(text) <= width else text[:width - 3] + '...'

def flags(tool):
    a = tool.get('annotations') or {}
    return 'read-only' if a.get('readOnlyHint') else ('DESTRUCTIVE' if a.get('destructiveHint') else 'writes state')

# start from a clean notes file so the output is reproducible
Path('sandbox/workspace/notes.json').unlink(missing_ok=True)
print('ready')
"""),
    md("""
## 5. Connect and discover
The client **probes with `server/discover`**. A modern server answers with its identity, capabilities and supported versions – and there is *no handshake afterwards*.
"""),
    code("""
cfg = server_config()
client = RawMCPClient(cfg.command, env=cfg.env).connect()

for entry in client.wire[:2]:
    print(entry['dir'], short(entry['msg']))
print()
print('mode          :', client.mode)
print('protocol      :', client.protocol_version)
print('server        :', client.server_info)
print('capabilities  :', client.capabilities)
print('instructions  :', client.instructions)
"""),
    md("### Tools, resources, prompts"),
    code("""
print('TOOLS')
for tool in client.list_tools():
    print(f"  {tool['name']:<12} [{flags(tool):<12}] {tool['description']}")

print('\\nRESOURCES')
for res in client.list_resources():
    print(f"  {res['uri']:<22} {res['mimeType']}")
for tpl in client.list_resource_templates():
    print('  template', tpl['uriTemplate'])

print('\\nPROMPTS')
for p in client.list_prompts():
    print(f"  {p['name']:<16}", [a['name'] + ('*' if a.get('required') else '') for a in p['arguments']])

print('\\nA tool\\'s inputSchema is what the model uses to build valid arguments:')
print(json.dumps(client.list_tools()[1]['inputSchema'], indent=2))
"""),
    md("## 6. Execute tools and observe the responses"),
    code("""
for name, args in [('calculator', {'expression': '12*(3+4)'}),
                   ('search_docs', {'query': 'vacation days per year', 'max_results': 2}),
                   ('add_note', {'text': 'Design review on Friday'}),
                   ('list_notes', {})]:
    result = client.call_tool(name, args)
    print(f'tools/call {name} {json.dumps(args)}')
    print('   text       :', result['content'][0]['text'].splitlines()[0])
    print('   structured :', json.dumps(result.get('structuredContent')))
    print('   isError    :', result['isError'], '| resultType:', result.get('resultType'))
    print()

print('Raw wire messages of the last call (this is ALL that crosses stdin/stdout):')
for entry in client.wire[-2:]:
    print(entry['dir'], short(entry['msg'], 230))
"""),
    md("## 7. Read a resource, get a prompt"),
    code("""
doc = client.read_resource('docs://handbook.md')[0]
print(doc['uri'], doc['mimeType'])
print(doc['text'])

prompt = client.get_prompt('explain_concept', {'concept': 'MCP resources', 'audience': 'new engineer'})
print('PROMPT ->', prompt['messages'][0]['role'], ':', prompt['messages'][0]['content']['text'])
print()
print(f"This whole session: {sum(e['dir'] == '->' for e in client.wire)} requests, 0 handshake messages after discover.")
client.close()
"""),
    md("""
## 8. An older (2025-11-25) server: automatic fallback
Same tools, but this server pretends not to know `server/discover`. The client falls back to the classic **`initialize` → `notifications/initialized`** handshake – exactly the order the stdio spec prescribes.
"""),
    code("""
cfg = server_config(legacy_only=True)
with RawMCPClient(cfg.command, env=cfg.env) as legacy:
    for entry in legacy.wire[:5]:
        print(entry['dir'], short(entry['msg']))
    print('\\nmode:', legacy.mode, '| protocol:', legacy.protocol_version)
    result = legacy.call_tool('calculator', {'expression': '2**10'})
    print('result:', result['content'][0]['text'], '| has resultType field:', 'resultType' in result)
    print('ping (legacy only):', legacy.ping())
"""),
    md("""
## 9. The host: many servers, one catalog, a policy, a human in the loop
* tools are **namespaced** (`server__tool`) so servers cannot collide
* only tools that *declare* `readOnlyHint: true` run automatically; everything else needs a **human** (the pattern from Day 14)
* an **allow-list** decides what the model may even see
* a rule-based planner plays the LLM so this runs offline; with a real model you would pass `host.to_openai_tools()`
"""),
    code("""
approvals = iter([True, False, True])      # the scripted 'human'

def approver(tool, arguments):
    decision = next(approvals)
    print(f"    [HUMAN APPROVAL] {tool['qualified_name']} {json.dumps(arguments)} -> {'APPROVED' if decision else 'DENIED'}")
    return decision

Path('sandbox/workspace/notes.json').unlink(missing_ok=True)
host = MCPHost([server_config('sandbox'), server_config('legacy_sandbox', legacy_only=True)], approver=approver).connect_all()

for name, c in host.clients.items():
    print(f'{name:<15} mode={c.mode:<7} protocol={c.protocol_version}')
print(len(host.catalog()), 'tools in one catalog, e.g.', [t['qualified_name'] for t in host.catalog()[:3]])
print('as LLM function definition:', short(host.to_openai_tools()[0], 200))

for user_text in ['What is 12*(3+4)?',
                  'What does the handbook say about vacation days per year?',
                  'Remember that the design review is on Friday',
                  'Show my notes',
                  'Delete note 1',
                  'Delete note 1',
                  'Tell me a joke']:
    print('\\nUSER:', user_text)
    steps = plan(user_text)
    if not steps:
        print('  no tool fits -> answer without tools')
    for qualified, args in steps:
        print('  model -> tool call:', qualified, json.dumps(args))
        outcome = host.call_tool(qualified, args)
        print('  host  -> status =', outcome.status.upper(), '|', outcome.text.splitlines()[0] if outcome.text else '')

print('\\nA tool the host never exposed:')
blocked = host.call_tool('sandbox__format_disk', {})
print('  status =', blocked.status.upper(), '|', blocked.text)
host.close()
"""),
    md("### Optional: be the human\nRun this cell and answer `y`/`n` when the host asks for approval."),
    code("""
def human_approver(tool, arguments):
    answer = input(f"Allow {tool['qualified_name']} with {json.dumps(arguments)}? [y/N] ").strip().lower()
    return answer in ('y', 'yes')

with MCPHost([server_config()], approver=human_approver) as live_host:
    for qualified, args in plan('Remember that I asked for approval'):
        print(live_host.call_tool(qualified, args))
"""),
    md("""
## 10. Errors and safety – two different error channels
* **Tool execution errors** → a normal result with `isError: true` (the *model* reads the message and can retry)
* **Protocol errors** → a JSON-RPC `error` object (unknown tool, unknown resource, bad version…)
"""),
    code("""
cfg = server_config()
with RawMCPClient(cfg.command, env=cfg.env) as c:
    print('A) tool execution errors  (isError=true)')
    for name, args, why in [('calculator', {'expression': '1/0'}, 'division by zero'),
                            ('calculator', {'expression': "__import__('os').system('id')"}, 'code-injection attempt'),
                            ('calculator', {'expression': 5}, 'wrong argument type'),
                            ('search_docs', {'query': 'x', 'max_results': 99}, 'above schema maximum'),
                            ('delete_note', {'id': 999}, 'does not exist')]:
        r = c.call_tool(name, args)
        print(f"  {why:<24} -> isError={r['isError']}: {r['content'][0]['text']}")

    print('\\nB) protocol errors  (JSON-RPC error objects)')
    for label, action in [('unknown tool', lambda: c.call_tool('format_disk', {})),
                          ('path traversal', lambda: c.read_resource('docs://../secret.md')),
                          ('absolute path', lambda: c.read_resource('docs:///etc/passwd')),
                          ('unknown prompt', lambda: c.get_prompt('hack_the_planet')),
                          ('ping in the modern era', lambda: c.ping())]:
        try:
            action()
        except MCPError as exc:
            print(f'  {label:<24} -> code={exc.code} {exc.message!r}')
"""),
    md("""
## 11. The official Python SDK (v2) – optional
`pip install mcp` now installs **v2** (spec 2026-07-28, Python 3.11+). Two renames to know when you read older tutorials:
`FastMCP` → **`MCPServer`** (`from mcp.server import MCPServer`) and `ClientSession` + transport plumbing → one **`Client`**.

Below, the *same* sandbox tools are exposed with ~10 lines of decorators instead of hand-written protocol code.
"""),
    code("!pip -q install \"mcp[cli]\""),
    writefile("sdk_server.py", sdk_server_source),
    code("""
# [needs-sdk]
from mcp import Client, MCPError, StdioServerParameters
from mcp.types import TextContent

async def sdk_demo():
    params = StdioServerParameters(command=sys.executable, args=['sdk_server.py'],
                                   env={'PYTHONPATH': os.getcwd(), 'MCP_LAB_SANDBOX': SANDBOX})
    async with Client(params) as sdk_client:
        print('server_info     :', sdk_client.server_info)
        print('protocol_version:', sdk_client.protocol_version)
        print('tools           :', [t.name for t in (await sdk_client.list_tools()).tools])
        print('resources       :', [r.uri for r in (await sdk_client.list_resources()).resources])
        print('templates       :', [t.uri_template for t in (await sdk_client.list_resource_templates()).resource_templates])
        print('prompts         :', [p.name for p in (await sdk_client.list_prompts()).prompts])
        result = await sdk_client.call_tool('calculator', {'expression': '12*(3+4)'})
        print('calculator      :', result.structured_content, '| is_error =', result.is_error)
        bad = await sdk_client.call_tool('calculator', {'expression': '1/0'})
        print('1/0             :', [b.text for b in bad.content if isinstance(b, TextContent)], '| is_error =', bad.is_error)

await sdk_demo()
"""),
    md("""
## 12. A trusted *reference* server from the MCP project – optional
The MCP project maintains reference servers (Everything, Memory, Sequential Thinking, Time). They are **educational examples, not production software** – but they are the right “trusted sample” to practise on.
Python ones are published on PyPI, so they run as a subprocess just like ours. **Discover first, don't assume** what a server offers.
"""),
    code("!pip -q install mcp-server-time"),
    code("""
# [needs-sdk]
async def reference_demo():
    params = StdioServerParameters(command=sys.executable, args=['-m', 'mcp_server_time'])
    async with Client(params) as ref:
        print('server_info:', ref.server_info, '| protocol:', ref.protocol_version)
        tools = (await ref.list_tools()).tools
        for t in tools:
            print('-', t.name, ':', (t.description or '')[:90])
        if 'get_current_time' in [t.name for t in tools]:
            result = await ref.call_tool('get_current_time', {'timezone': 'UTC'})
            print(result.structured_content or [b.text for b in result.content])

try:
    await reference_demo()
except Exception as exc:
    print('Could not run the reference server here:', type(exc).__name__, exc)
"""),
    md("""
## 13. Key observations

1. **The handshake is gone (2026-07-28).** A modern session = `server/discover` (optional) + requests. A legacy session needs `initialize` → `notifications/initialized` first. Clients that must support both **probe with `server/discover` and fall back**.
2. **Stateless has a price: bytes.** In our captured session the same `tools/call` is ~309 bytes modern vs ~115 bytes legacy because every request carries `_meta` (version, client info, capabilities). In exchange any request can hit any server instance.
3. **One protocol, three primitives, three owners of control:** tools → the *model* decides, resources → the *application* decides, prompts → the *user* decides.
4. **Two error channels.** `isError: true` is for the model to read and recover; JSON-RPC errors are for the client/host. Mixing them up breaks self-correction.
5. **The host owns trust.** A server is only a provider. Allow-lists, namespacing, human approval and “read-only-or-ask” belong in the host. Tool annotations are *hints* from the server, not guarantees.
6. **stdout is the wire.** A stdio server must print nothing but protocol messages to stdout (logs go to stderr) – one stray `print()` corrupts the stream.
7. **Tool definitions cost context.** Five small tools = ~2.1 KB (≈500 tokens) of `tools/list` that a model reads every turn. Keep catalogs small and descriptions precise.
8. **Don't inherit secrets.** The child process gets a minimal environment; pass only what the server needs.
9. **SDKs hide the protocol** – but knowing it makes debugging (and security review) possible.

## 14. Before you run someone else's MCP server
- Prefer **official/reference servers or registry entries from publishers you trust**; pin versions; read the source.
- Run it **sandboxed** (container / throw-away directory / no secrets in the environment / least-privilege tokens).
- Treat **tool names, descriptions and results as untrusted input** to the model (prompt-injection / “tool poisoning” risk).
- Require **human approval** for anything that writes, deletes, sends or spends. Log every call.
- Never give a server broader file or network access than the task needs.
"""),
]

nb = {"cells": cells,
      "metadata": {"colab": {"name": "Day15_MCP_Fundamentals.ipynb", "provenance": []},
                   "kernelspec": {"display_name": "Python 3", "name": "python3"}, "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 4}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(nb, fh, indent=1)
print("Wrote", OUT, f"({len(cells)} cells)")
