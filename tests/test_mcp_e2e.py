"""Real MCP client <-> real server subprocess over stdio."""
import asyncio, hashlib, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "client"))
from mcp_client import connect, text_of, json_of


def run(coro):
    return asyncio.run(coro)


def snap():
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT / "data").rglob("*") if p.is_file()}


def test_list_tools_schemas_and_readonly_annotations():
    async def go():
        async with connect() as (s, init):
            return (await s.list_tools()).tools
    tools = {t.name: t for t in run(go())}
    assert set(tools) == {"search_documents", "get_checklist"}
    for t in tools.values():
        assert t.description and t.annotations.readOnlyHint is True and t.annotations.destructiveHint is False
    sd = tools["search_documents"].inputSchema
    assert sd["required"] == ["query"] and sd["properties"]["top_k"]["maximum"] == 10 and sd["properties"]["query"]["minLength"] == 1
    assert tools["get_checklist"].inputSchema["required"] == ["scenario"]


def test_call_both_tools():
    async def go():
        async with connect() as (s, _):
            a = await s.call_tool("search_documents", {"query": "lost laptop report", "top_k": 2})
            b = await s.call_tool("get_checklist", {"scenario": "security_review", "requirements": ["byod"]})
            return a, b
    a, b = run(go())
    assert not a.isError and not b.isError
    assert json.loads(text_of(a))["results"][0]["doc"] == "it_security_policy.md"
    assert any("byod" in i["conditional_on"] for i in json.loads(text_of(b))["items"])


def test_errors_are_isError_and_server_survives_and_data_untouched():
    before = snap()
    bad = [("search_documents", {}), ("search_documents", {"query": ""}), ("search_documents", {"query": "x", "top_k": 0}),
           ("search_documents", {"query": "x", "top_k": "a"}), ("search_documents", {"query": "x", "document": "../../etc/passwd"}),
           ("get_checklist", {}), ("get_checklist", {"scenario": "zzz"}), ("get_checklist", {"scenario": "onboarding", "requirements": "remote"})]
    async def go():
        async with connect() as (s, _):
            res = [await s.call_tool(n, a) for n, a in bad]
            ok = await s.call_tool("search_documents", {"query": "vpn"})
            return res, ok
    res, ok = run(go())
    assert all(r.isError for r in res) and not ok.isError
    assert "etc/passwd" not in text_of(res[4]) or "not a path" in text_of(res[4])
    assert snap() == before


def test_no_write_tools_exposed():
    async def go():
        async with connect() as (s, _):
            return [t.name for t in (await s.list_tools()).tools]
    assert not [n for n in run(go()) if any(w in n for w in ("write", "delete", "update", "create", "save"))]
