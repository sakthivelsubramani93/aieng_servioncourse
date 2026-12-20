"""End-to-end demo of the Day 15 hands-on task.

    python -m mcp_lab.demo            # print the transcript
    python -m mcp_lab.demo --save     # also write sample_outputs/

Parts:  1) modern (2026-07-28) session   2) legacy server + automatic fallback
        3) a HOST with two servers, a tool policy and human approval   4) errors and safety checks
"""
import argparse
import json
import shutil
import tempfile
from pathlib import Path

from mcp_lab.client_raw import MCPError, RawMCPClient
from mcp_lab.host import MCPHost
from mcp_lab.launch import PROJECT_ROOT, raw_server_config
from mcp_lab.planner import plan
from mcp_lab.server_raw import RawServer


class Transcript:
    def __init__(self):
        self.lines = []

    def say(self, text: str = "") -> None:
        print(text)
        self.lines.append(text)

    def heading(self, text: str) -> None:
        self.say("\n" + "=" * 78 + f"\n{text}\n" + "=" * 78)

    def sub(self, text: str) -> None:
        self.say(f"\n--- {text}")


def short(msg: dict, width: int = 170) -> str:
    text = json.dumps(msg, separators=(",", ":"))
    return text if len(text) <= width else text[: width - 3] + "..."


def fresh_sandbox() -> Path:
    root = Path(tempfile.mkdtemp(prefix="mcp_lab_"))
    shutil.copytree(PROJECT_ROOT / "sandbox" / "docs", root / "docs")
    return root


def annotation_flags(tool: dict) -> str:
    a = tool.get("annotations") or {}
    return "read-only" if a.get("readOnlyHint") else ("DESTRUCTIVE" if a.get("destructiveHint") else "writes state")


def part1_modern(t: Transcript, sandbox: Path, wire_dump: list) -> None:
    t.heading("PART 1 - A modern (2026-07-28) session: host -> client -> server over stdio")
    cfg = raw_server_config(sandbox=sandbox)
    t.say(f"Launching the server as a subprocess:  {' '.join(Path(cfg.command[0]).name if i == 0 else c for i, c in enumerate(cfg.command))}")
    with RawMCPClient(cfg.command, env=cfg.env, cwd=cfg.cwd) as client:
        t.sub("1. Connect: the client PROBES with server/discover (there is no initialize handshake any more)")
        for entry in client.wire[:2]:
            t.say(f"  {entry['dir']} {short(entry['msg'])}")
        t.say(f"  => negotiated: mode={client.mode}, protocol={client.protocol_version}, server={client.server_info}")
        t.say(f"  => capabilities: {client.capabilities}")
        t.say(f"  => server instructions: {client.instructions}")

        t.sub("2. Discover TOOLS (actions the model can invoke)")
        for tool in client.list_tools():
            t.say(f"  - {tool['name']:<12} [{annotation_flags(tool):<12}] {tool['description']}")
        t.say("  example inputSchema (what a model uses to build valid arguments):")
        t.say("  " + json.dumps(client.list_tools()[1]["inputSchema"]))

        t.sub("3. Discover RESOURCES (read-only context, identified by URIs) and TEMPLATES")
        for res in client.list_resources():
            t.say(f"  - {res['uri']:<22} {res['mimeType']}")
        for tpl in client.list_resource_templates():
            t.say(f"  - template {tpl['uriTemplate']}")

        t.sub("4. Discover PROMPTS (reusable templates a USER picks)")
        for prompt in client.list_prompts():
            args = ", ".join(f"{a['name']}{'*' if a.get('required') else ''}" for a in prompt["arguments"]) or "-"
            t.say(f"  - {prompt['name']:<16} args: {args}")

        t.sub("5. Execute tools")
        calls = [("calculator", {"expression": "12*(3+4)"}),
                 ("search_docs", {"query": "vacation days per year", "max_results": 2}),
                 ("add_note", {"text": "Design review on Friday"}),
                 ("list_notes", {})]
        for name, args in calls:
            before = len(client.wire)
            result = client.call_tool(name, args)
            t.say(f"\n  tools/call {name} {json.dumps(args)}")
            t.say(f"    text      : {result['content'][0]['text'].splitlines()[0]}")
            t.say(f"    structured: {json.dumps(result.get('structuredContent'))}")
            t.say(f"    isError={result['isError']}  resultType={result.get('resultType')}  ({len(client.wire) - before} wire messages)")
        t.sub("   The raw wire messages of the last two tool calls (exactly what crosses stdin/stdout):")
        for entry in client.wire[-4:]:
            t.say(f"  {entry['dir']} {short(entry['msg'], 200)}")

        t.sub("6. Read RESOURCES")
        doc = client.read_resource("docs://handbook.md")[0]
        t.say(f"  docs://handbook.md ({doc['mimeType']}): " + " / ".join(doc["text"].splitlines()[:3]))
        t.say(f"  notes://all: {json.dumps(json.loads(client.read_resource('notes://all')[0]['text']))}")

        t.sub("7. Get a PROMPT")
        prompt = client.get_prompt("explain_concept", {"concept": "MCP resources", "audience": "new engineer"})
        message = prompt["messages"][0]
        t.say(f"  role={message['role']}: {message['content']['text']}")

        t.sub("8. Observation: how many messages did that whole session need?")
        sent = sum(1 for e in client.wire if e["dir"] == "->")
        t.say(f"  {sent} requests, {len(client.wire) - sent} responses, 0 handshake messages after discover (stateless).")
        wire_dump.append(("wire_modern.jsonl", list(client.wire)))


def part2_legacy(t: Transcript, sandbox: Path, wire_dump: list) -> None:
    t.heading("PART 2 - An older (2025-11-25) server: automatic fallback to the initialize handshake")
    cfg = raw_server_config(sandbox=sandbox, legacy_only=True)
    with RawMCPClient(cfg.command, env=cfg.env, cwd=cfg.cwd) as client:
        t.say("The client always probes with server/discover first. This server does not know it, so:")
        for entry in client.wire[:5]:
            t.say(f"  {entry['dir']} {short(entry['msg'])}")
        t.say(f"  => negotiated: mode={client.mode}, protocol={client.protocol_version}")
        t.say(f"  => tools visible: {[tool['name'] for tool in client.list_tools()]}")
        result = client.call_tool("calculator", {"expression": "2**10"})
        t.say(f"  => calculator 2**10 -> {result['content'][0]['text']}   (legacy result: no resultType field: {'resultType' not in result})")
        t.say(f"  => ping (legacy-only verb): {client.ping()}")
        wire_dump.append(("wire_legacy.jsonl", list(client.wire)))
    t.say("\nSame tools, same results - only the session mechanics differ. That is why version negotiation matters.")


def part3_host(t: Transcript, sandbox_a: Path, sandbox_b: Path) -> None:
    t.heading("PART 3 - The HOST: many servers, one catalog, a tool policy, and human approval")
    approvals = iter([True, False, True])     # the scripted "human": approve add_note, deny first delete, approve second delete

    def approver(tool: dict, arguments: dict) -> bool:
        decision = next(approvals)
        t.say(f"    [HUMAN APPROVAL] {tool['qualified_name']} {json.dumps(arguments)}  ->  {'APPROVED' if decision else 'DENIED'}")
        return decision

    servers = [raw_server_config("sandbox", sandbox_a), raw_server_config("legacy_sandbox", sandbox_b, legacy_only=True)]
    with MCPHost(servers, approver=approver) as host:
        t.say("Connections (one client per server):")
        for name, client in host.clients.items():
            t.say(f"  - {name:<15} mode={client.mode:<7} protocol={client.protocol_version}")
        t.say(f"\nAggregated catalog: {len(host.catalog())} tools, namespaced so identical names cannot collide, e.g.:")
        t.say("  " + ", ".join(t_["qualified_name"] for t_ in host.catalog()[:3]) + ", ...")
        t.say("\nThe same catalog as LLM function-calling definitions (first entry):")
        t.say("  " + short(host.to_openai_tools()[0], 230))
        t.say("\nPolicy: tools that do not declare readOnlyHint=true need a human; everything else runs automatically.")
        t.say("(The model is played by a small rule-based planner so this runs offline.)")

        requests = ["What is 12*(3+4)?",
                    "What does the handbook say about vacation days per year?",
                    "Remember that the design review is on Friday",
                    "Show my notes",
                    "Delete note 1",
                    "Delete note 1",
                    "Tell me a joke"]
        for user_text in requests:
            t.say(f"\nUSER: {user_text}")
            steps = plan(user_text)
            if not steps:
                t.say("  planner: no tool fits this request -> answer without tools")
                continue
            for qualified, args in steps:
                t.say(f"  model -> tool call: {qualified} {json.dumps(args)}")
                outcome = host.call_tool(qualified, args)
                first_line = outcome.text.splitlines()[0] if outcome.text else ""
                t.say(f"  host  -> status={outcome.status.upper()}: {first_line}")

        t.sub("Allow-list: the host decides what the model may even see")
        outcome = host.call_tool("sandbox__format_disk", {})
        t.say(f"  model asks for sandbox__format_disk -> status={outcome.status.upper()}: {outcome.text}")


def part4_errors(t: Transcript, sandbox: Path) -> None:
    t.heading("PART 4 - Errors and safety checks (two different error channels!)")
    cfg = raw_server_config(sandbox=sandbox)
    with RawMCPClient(cfg.command, env=cfg.env, cwd=cfg.cwd) as client:
        t.say("A) Tool EXECUTION errors come back as a normal result with isError=true, so the model can read them and retry:")
        for name, args, why in [("calculator", {"expression": "1/0"}, "division by zero"),
                                ("calculator", {"expression": "__import__('os').system('id')"}, "code-injection attempt"),
                                ("calculator", {"expression": 5}, "wrong argument type"),
                                ("search_docs", {"query": "x", "max_results": 99}, "argument above schema maximum"),
                                ("delete_note", {"id": 999}, "note does not exist")]:
            result = client.call_tool(name, args)
            t.say(f"  {name} {json.dumps(args)}  [{why}]\n      -> isError={result['isError']}: {result['content'][0]['text']}")

        t.say("\nB) PROTOCOL errors are JSON-RPC error objects:")
        for label, action in [("unknown tool", lambda: client.call_tool("format_disk", {})),
                              ("path traversal via resource URI", lambda: client.read_resource("docs://../secret.md")),
                              ("absolute path via resource URI", lambda: client.read_resource("docs:///etc/passwd")),
                              ("missing resource", lambda: client.read_resource("docs://nope.md")),
                              ("unknown prompt", lambda: client.get_prompt("hack_the_planet")),
                              ("ping (removed in 2026-07-28)", lambda: client.ping())]:
            try:
                action()
                t.say(f"  {label}: UNEXPECTEDLY SUCCEEDED")
            except MCPError as exc:
                t.say(f"  {label}: code={exc.code} message={exc.message!r}")

        t.say("\nC) Version mismatch: a request that declares a version the server does not support (in-process call, same server logic):")
        reply = RawServer().handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list",
                                    "params": {"_meta": {"io.modelcontextprotocol/protocolVersion": "2099-01-01"}}})
        t.say(f"  {short(reply)}")
        t.say("  A client should retry with a version from `supported`; it must NOT fall back to initialize (our client surfaces the error).")
        stray = RawServer().handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        t.say(f"\nD) A request with neither _meta version nor a prior handshake is refused:\n  {short(stray)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true", help="write sample_outputs/")
    args = parser.parse_args()

    t = Transcript()
    wire_dump = []
    sandbox_a, sandbox_b, sandbox_c = fresh_sandbox(), fresh_sandbox(), fresh_sandbox()
    try:
        part1_modern(t, fresh_sandbox(), wire_dump)
        part2_legacy(t, fresh_sandbox(), wire_dump)
        part3_host(t, sandbox_a, sandbox_b)
        part4_errors(t, sandbox_c)
    finally:
        for p in (sandbox_a, sandbox_b, sandbox_c):
            shutil.rmtree(p, ignore_errors=True)

    if args.save:
        out = PROJECT_ROOT / "sample_outputs"
        out.mkdir(exist_ok=True)
        (out / "demo_run.md").write_text(
            "# Sample execution - MCP host / client / server demo\n\nGenerated by `python -m mcp_lab.demo --save`.\n\n```text\n"
            + "\n".join(t.lines) + "\n```\n", encoding="utf-8")
        for filename, wire in wire_dump:
            (out / filename).write_text("\n".join(json.dumps(e) for e in wire) + "\n", encoding="utf-8")
        print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()
