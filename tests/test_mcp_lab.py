import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mcp_lab import capabilities as cap
from mcp_lab import client_raw
from mcp_lab.client_raw import MCPError, RawMCPClient, minimal_env
from mcp_lab.host import MCPHost
from mcp_lab.launch import raw_server_config
from mcp_lab.planner import plan
from mcp_lab.server_raw import META_VERSION, RawServer

MODERN_META = {META_VERSION: "2026-07-28"}


def make_sandbox() -> Path:
    root = Path(tempfile.mkdtemp(prefix="mcp_lab_test_"))
    shutil.copytree(ROOT / "sandbox" / "docs", root / "docs")
    return root


class SandboxCase(unittest.TestCase):
    def setUp(self):
        self.sandbox = make_sandbox()
        patcher = mock.patch.dict(os.environ, {"MCP_LAB_SANDBOX": str(self.sandbox)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(shutil.rmtree, self.sandbox, True)


class CapabilityTests(SandboxCase):
    def test_calculator(self):
        self.assertEqual(cap.calculator("12*(3+4)")[1]["result"], 84)
        self.assertEqual(cap.calculator("2**10")[1]["result"], 1024)
        self.assertEqual(cap.calculator("7/2")[1]["result"], 3.5)

    def test_calculator_refuses_anything_but_arithmetic(self):
        for bad in ["__import__('os').system('id')", "open('x')", "1/0", "9**9**9", "(-8)**0.5", "a+1", "1+", "'a'*3", "x" * 300]:
            with self.assertRaises(cap.ToolError, msg=bad):
                cap.calculator(bad)

    def test_path_traversal_is_blocked(self):
        for name in ["../secret.md", "/etc/passwd", "sub/dir.md", "handbook.exe", "", "..", "a\x00.md"]:
            with self.assertRaises(cap.ToolError, msg=name):
                cap.safe_doc_path(name)
        self.assertTrue(cap.safe_doc_path("handbook.md").name == "handbook.md")

    def test_symlink_escape_is_blocked(self):
        secret = self.sandbox / "secret.md"
        secret.write_text("top secret")
        link = self.sandbox / "docs" / "evil.md"
        try:
            link.symlink_to(secret)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not supported here")
        with self.assertRaises(cap.ToolError):
            cap.safe_doc_path("evil.md")

    def test_search(self):
        _, data = cap.search_docs("vacation days per year", 2)
        self.assertEqual(data["matches"][0]["file"], "handbook.md")
        self.assertEqual(cap.search_docs("zzzzzz")[1]["matches"], [])
        with self.assertRaises(cap.ToolError):
            cap.search_docs("a b")

    def test_notes_lifecycle(self):
        self.assertEqual(cap.add_note("one")[1]["id"], 1)
        self.assertEqual(cap.add_note("two")[1]["id"], 2)
        cap.delete_note(1)
        self.assertEqual([n["id"] for n in cap.list_notes()[1]["notes"]], [2])
        self.assertEqual(cap.add_note("three")[1]["id"], 3)       # ids are never reused
        with self.assertRaises(cap.ToolError):
            cap.delete_note(1)
        with self.assertRaises(cap.ToolError):
            cap.add_note("   ")
        with self.assertRaises(cap.ToolError):
            cap.add_note("x" * 501)

    def test_argument_validation(self):
        schema = cap.find_tool("search_docs")["inputSchema"]
        cap.validate_arguments(schema, {"query": "x"})
        for bad in [{}, {"query": 1}, {"query": "x", "max_results": True}, {"query": "x", "max_results": 0},
                    {"query": "x", "max_results": 11}, {"query": "x", "extra": 1}, "nope"]:
            with self.assertRaises(cap.ToolError, msg=str(bad)):
                cap.validate_arguments(schema, bad)

    def test_every_tool_is_annotated(self):
        for tool in cap.TOOLS:
            self.assertIn("readOnlyHint", tool["annotations"], tool["name"])
        self.assertTrue(cap.find_tool("delete_note")["annotations"]["destructiveHint"])

    def test_resources_and_prompts(self):
        uris = [r["uri"] for r in cap.list_resources()]
        self.assertIn("docs://handbook.md", uris)
        self.assertIn("notes://all", uris)
        with self.assertRaises(cap.ResourceNotFound):
            cap.read_resource("docs://../x.md")
        with self.assertRaises(cap.ResourceNotFound):
            cap.read_resource("http://example.com")
        text = cap.get_prompt("summarize_doc", {"filename": "faq.md"})["messages"][0]["content"]["text"]
        self.assertIn("VPN", text)
        with self.assertRaises(cap.PromptError):
            cap.get_prompt("summarize_doc", {})
        with self.assertRaises(cap.PromptError):
            cap.get_prompt("nope", {})


class RawServerProtocolTests(SandboxCase):
    def req(self, server, method, params=None, id_=1):
        return server.handle({"jsonrpc": "2.0", "id": id_, "method": method, "params": params or {}})

    def test_modern_discover(self):
        reply = self.req(RawServer(), "server/discover", {"_meta": MODERN_META})
        result = reply["result"]
        self.assertEqual(result["resultType"], "complete")
        self.assertEqual(result["supportedVersions"], ["2026-07-28"])
        self.assertIn("tools", result["capabilities"])

    def test_modern_requests_need_no_handshake_and_are_self_describing(self):
        reply = self.req(RawServer(), "tools/list", {"_meta": MODERN_META})
        self.assertEqual(reply["result"]["resultType"], "complete")
        self.assertEqual(len(reply["result"]["tools"]), 5)
        self.assertIn("ttlMs", reply["result"])          # list results are cacheable

    def test_unsupported_version_lists_supported(self):
        reply = self.req(RawServer(), "tools/list", {"_meta": {META_VERSION: "2099-01-01"}})
        self.assertEqual(reply["error"]["data"]["supported"], ["2026-07-28"])

    def test_request_without_version_or_handshake_is_refused(self):
        self.assertIn("error", self.req(RawServer(), "tools/list"))

    def test_legacy_handshake_flow(self):
        s = RawServer()
        self.assertIn("error", self.req(s, "tools/list"))                    # before initialize
        init = self.req(s, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {}})
        self.assertEqual(init["result"]["protocolVersion"], "2025-11-25")
        self.assertIn("error", self.req(s, "tools/list", id_=2))             # initialize alone is not enough
        self.assertIsNone(s.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        reply = self.req(s, "tools/list", id_=3)
        self.assertNotIn("resultType", reply["result"])                      # legacy results are plain
        self.assertEqual(self.req(s, "ping", id_=4)["result"], {})

    def test_ping_does_not_exist_in_modern_era(self):
        self.assertEqual(self.req(RawServer(), "ping", {"_meta": MODERN_META})["error"]["code"], -32601)

    def test_legacy_only_server_does_not_know_discover(self):
        self.assertEqual(self.req(RawServer(legacy_only=True), "server/discover", {"_meta": MODERN_META})["error"]["code"], -32601)

    def test_notifications_get_no_response(self):
        self.assertIsNone(RawServer().handle({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {}}))

    def test_two_error_channels(self):
        s = RawServer()
        unknown = self.req(s, "tools/call", {"name": "nope", "arguments": {}, "_meta": MODERN_META})
        self.assertEqual(unknown["error"]["code"], -32602)                   # protocol error
        bad_args = self.req(s, "tools/call", {"name": "calculator", "arguments": {}, "_meta": MODERN_META})
        self.assertTrue(bad_args["result"]["isError"])                       # tool error, model-readable
        ok = self.req(s, "tools/call", {"name": "calculator", "arguments": {"expression": "2+2"}, "_meta": MODERN_META})
        self.assertEqual(ok["result"]["structuredContent"]["result"], 4)

    def test_unknown_method(self):
        self.assertEqual(self.req(RawServer(), "nope/nope", {"_meta": MODERN_META})["error"]["code"], -32601)

    def test_internal_errors_do_not_leak_details(self):
        s = RawServer()
        with mock.patch.object(s, "_route", side_effect=RuntimeError("secret path /home/x")):
            reply = self.req(s, "tools/list", {"_meta": MODERN_META})
        self.assertEqual(reply["error"]["message"], "Internal error")
        self.assertNotIn("secret", json.dumps(reply))

    def test_serve_loop_framing_and_parse_errors(self):
        stdin = io.StringIO('not json\n\n' + json.dumps({"jsonrpc": "2.0", "id": 7, "method": "server/discover", "params": {"_meta": MODERN_META}}) + "\n")
        stdout = io.StringIO()
        RawServer().serve(stdin, stdout)
        lines = stdout.getvalue().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(json.loads(lines[0])["error"]["code"], -32700)
        self.assertEqual(json.loads(lines[1])["id"], 7)

    def test_invalid_request_shape(self):
        self.assertEqual(RawServer().handle([1, 2])["error"]["code"], -32600)


class SubprocessTests(SandboxCase):
    """Real processes, real pipes."""

    def client(self, legacy=False, **kw):
        cfg = raw_server_config(sandbox=self.sandbox, legacy_only=legacy)
        return RawMCPClient(cfg.command, env=cfg.env, cwd=cfg.cwd, **kw)

    def test_modern_session(self):
        with self.client() as c:
            self.assertEqual((c.mode, c.protocol_version), ("modern", "2026-07-28"))
            self.assertEqual(c.server_info["name"], "mcp-lab-sandbox")
            self.assertEqual(len(c.list_tools()), 5)
            self.assertEqual(c.call_tool("calculator", {"expression": "6*7"})["structuredContent"]["result"], 42)
            self.assertIn("Company Handbook", c.read_resource("docs://handbook.md")[0]["text"])
            self.assertEqual(len(c.list_prompts()), 3)
            self.assertEqual(len(c.list_resource_templates()), 1)
            self.assertFalse(any(e["msg"].get("method") == "initialize" for e in c.wire))   # no handshake at all

    def test_every_modern_request_carries_its_version(self):
        with self.client() as c:
            c.list_tools()
            c.call_tool("list_notes")
            requests = [e["msg"] for e in c.wire if e["dir"] == "->"]
            self.assertTrue(all(r["params"]["_meta"][META_VERSION] == "2026-07-28" for r in requests))

    def test_legacy_fallback(self):
        with self.client(legacy=True) as c:
            self.assertEqual((c.mode, c.protocol_version), ("legacy", "2025-11-25"))
            methods = [e["msg"].get("method") for e in c.wire if e["dir"] == "->"]
            self.assertEqual(methods[:3], ["server/discover", "initialize", "notifications/initialized"])
            self.assertEqual(c.ping(), {})
            self.assertNotIn("resultType", c.call_tool("calculator", {"expression": "1+1"}))

    def test_fallback_after_timeout_when_server_is_silent(self):
        silent = ("import sys, json\n"
                  "for line in sys.stdin:\n"
                  "    m = json.loads(line)\n"
                  "    if m.get('method') == 'initialize':\n"
                  "        print(json.dumps({'jsonrpc':'2.0','id':m['id'],'result':{'protocolVersion':'2024-11-05','capabilities':{},'serverInfo':{'name':'silent','version':'0'}}}), flush=True)\n"
                  "    elif m.get('method') == 'tools/list':\n"
                  "        print(json.dumps({'jsonrpc':'2.0','id':m['id'],'result':{'tools':[]}}), flush=True)\n")
        with RawMCPClient([sys.executable, "-c", silent], probe_timeout=0.5, env=minimal_env()) as c:
            self.assertEqual(c.mode, "legacy")
            self.assertEqual(c.server_info["name"], "silent")
            self.assertEqual(c.list_tools(), [])

    def test_no_fallback_when_modern_server_rejects_our_version(self):
        with mock.patch.object(client_raw, "MODERN_VERSION", "2099-01-01"):
            with self.assertRaises(MCPError) as ctx:
                self.client().connect()
        self.assertEqual(ctx.exception.data["supported"], ["2026-07-28"])

    def test_errors_over_the_wire(self):
        with self.client() as c:
            self.assertTrue(c.call_tool("calculator", {"expression": "1/0"})["isError"])
            with self.assertRaises(MCPError) as ctx:
                c.call_tool("format_disk", {})
            self.assertEqual(ctx.exception.code, -32602)
            with self.assertRaises(MCPError) as ctx:
                c.read_resource("docs://../secret.md")
            self.assertEqual(ctx.exception.code, -32002)

    def test_stdout_carries_only_protocol_messages_and_server_exits_on_stdin_close(self):
        c = self.client().connect()
        c.list_tools()
        proc = c._proc
        c.close()
        self.assertIsNotNone(proc.poll())                                   # exited
        self.assertFalse([l for l in c.stderr_lines if "non-JSON on stdout" in l])

    def test_child_gets_a_minimal_environment(self):
        with mock.patch.dict(os.environ, {"SUPER_SECRET_TOKEN": "hunter2"}):
            env = minimal_env({"MCP_LAB_SANDBOX": "x"})
        self.assertNotIn("SUPER_SECRET_TOKEN", env)
        self.assertEqual(env["MCP_LAB_SANDBOX"], "x")


class HostTests(SandboxCase):
    def host(self, **kw):
        return MCPHost([raw_server_config("sandbox", self.sandbox), raw_server_config("old", self.sandbox, legacy_only=True)], **kw)

    def test_catalog_is_namespaced_and_spans_both_eras(self):
        with self.host() as h:
            names = {t["qualified_name"] for t in h.catalog()}
            self.assertEqual(len(names), 10)
            self.assertIn("sandbox__calculator", names)
            self.assertIn("old__calculator", names)
            self.assertEqual({n: c.mode for n, c in h.clients.items()}, {"sandbox": "modern", "old": "legacy"})

    def test_read_only_tools_run_without_approval(self):
        with self.host(approver=lambda *_: self.fail("should not ask a human")) as h:
            self.assertEqual(h.call_tool("sandbox__calculator", {"expression": "2+3"}).status, "ok")
            self.assertEqual(h.call_tool("old__list_notes").status, "ok")

    def test_state_changing_tools_need_a_human(self):
        asked = []
        with self.host(approver=lambda tool, args: asked.append(tool["qualified_name"]) or False) as h:
            self.assertEqual(h.call_tool("sandbox__add_note", {"text": "x"}).status, "denied")
            self.assertEqual(asked, ["sandbox__add_note"])
            self.assertEqual(h.call_tool("sandbox__list_notes").structured["count"], 0)    # nothing was written

    def test_no_approver_means_deny(self):
        with self.host() as h:
            self.assertEqual(h.call_tool("sandbox__delete_note", {"id": 1}).status, "denied")

    def test_approved_call_executes(self):
        with self.host(approver=lambda *_: True) as h:
            self.assertEqual(h.call_tool("sandbox__add_note", {"text": "hello"}).status, "ok")
            self.assertEqual(h.call_tool("sandbox__list_notes").structured["count"], 1)

    def test_allowlist_hides_tools_from_the_model(self):
        with self.host(allowed_tools={"sandbox__calculator"}) as h:
            self.assertEqual([t["qualified_name"] for t in h.catalog()], ["sandbox__calculator"])
            self.assertEqual(h.call_tool("sandbox__add_note", {"text": "x"}).status, "blocked")
            self.assertEqual(len(h.to_openai_tools()), 1)

    def test_tool_errors_surface_as_error_status(self):
        with self.host() as h:
            out = h.call_tool("sandbox__calculator", {"expression": "1/0"})
            self.assertEqual((out.status, out.text), ("error", "Division by zero."))

    def test_unannotated_tools_are_treated_as_unsafe(self):
        self.assertTrue(MCPHost.needs_approval({"name": "mystery"}))
        self.assertTrue(MCPHost.needs_approval({"annotations": {"readOnlyHint": False}}))
        self.assertFalse(MCPHost.needs_approval({"annotations": {"readOnlyHint": True}}))

    def test_openai_tool_shape(self):
        with self.host() as h:
            tool = h.to_openai_tools()[0]
            self.assertEqual(tool["type"], "function")
            self.assertEqual(set(tool["function"]), {"name", "description", "parameters"})
            self.assertEqual(tool["function"]["parameters"]["type"], "object")


class PlannerTests(unittest.TestCase):
    def test_phrases(self):
        self.assertEqual(plan("What is 12*(3+4)?"), [("sandbox__calculator", {"expression": "12*(3+4)"})])
        self.assertEqual(plan("What does the handbook say about vacation days per year?")[0][0], "sandbox__search_docs")
        self.assertEqual(plan("Remember that the design review is on Friday")[0][1], {"text": "the design review is on Friday"})
        self.assertEqual(plan("Show my notes"), [("sandbox__list_notes", {})])
        self.assertEqual(plan("Delete note 3"), [("sandbox__delete_note", {"id": 3})])
        self.assertEqual(plan("Tell me a joke"), [])


if __name__ == "__main__":
    unittest.main()
