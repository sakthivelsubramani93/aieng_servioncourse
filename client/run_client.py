"""Connects to the server over stdio like any MCP host would, exercises both tools,
checks error handling and proves read-only behaviour. Writes outputs/sample_outputs.txt."""
from __future__ import annotations
import asyncio, hashlib, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcp_client import connect, text_of, json_of

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs" / "sample_outputs.txt"


def snapshot() -> dict:
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((ROOT / "data").rglob("*")) if p.is_file()}


async def main():
    lines = []
    def log(s=""):
        print(s); lines.append(s)

    before = snapshot()
    async with connect() as (s, init):
        log(f"## 1. initialize -> server={init.serverInfo.name} protocol={init.protocolVersion}")
        tools = (await s.list_tools()).tools
        log(f"\n## 2. tools/list -> {len(tools)} tools")
        for t in tools:
            log(f"\n### {t.name}\nannotations: {t.annotations.model_dump(exclude_none=True) if t.annotations else None}")
            log(f"description: {t.description}\ninputSchema: {json.dumps(t.inputSchema, indent=2)}")

        async def call(title, name, args):
            r = await s.call_tool(name, args)
            log(f"\n## {title}\n-> tools/call {name} {json.dumps(args)[:160]}\n   isError={r.isError}")
            body = text_of(r)
            log(body if len(body) < 1800 else body[:1800] + "\n   ...[truncated for this log]")
            return r

        log("\n\n# HAPPY PATHS")
        await call("3. search: lost laptop", "search_documents", {"query": "how fast must I report a lost laptop", "top_k": 2})
        await call("4. search: filtered to one document", "search_documents", {"query": "breach notification", "document": "customer_data_handling.md", "top_k": 1})
        await call("5. search: no match returns empty list (not an error)", "search_documents", {"query": "quantum spaceship warp drive"})
        await call("6. checklist: onboarding, remote", "get_checklist", {"scenario": "onboarding", "requirements": ["remote"]})
        await call("7. checklist: expense, unknown tag reported", "get_checklist", {"scenario": "expense report", "requirements": ["travel", "yacht"]})

        log("\n\n# ERROR HANDLING (all must return isError=True, server must stay alive)")
        bad = [
            ("E1 missing query", "search_documents", {}),
            ("E2 empty query", "search_documents", {"query": "   "}),
            ("E3 stopwords only", "search_documents", {"query": "the of and"}),
            ("E4 top_k too large", "search_documents", {"query": "vpn", "top_k": 99}),
            ("E5 top_k wrong type", "search_documents", {"query": "vpn", "top_k": "many"}),
            ("E6 path traversal in document", "search_documents", {"query": "vpn", "document": "../../etc/passwd"}),
            ("E7 unknown document", "search_documents", {"query": "vpn", "document": "nope.md"}),
            ("E8 query too long", "search_documents", {"query": "x" * 301}),
            ("E9 missing scenario", "get_checklist", {}),
            ("E10 unknown scenario", "get_checklist", {"scenario": "world_domination"}),
            ("E11 requirements wrong type", "get_checklist", {"scenario": "onboarding", "requirements": "remote"}),
            ("E12 too many requirements", "get_checklist", {"scenario": "onboarding", "requirements": ["a"] * 11}),
            ("E13 unknown tool", "delete_document", {"name": "x.md"}),
        ]
        failures = 0
        for title, name, args in bad:
            try:
                r = await call(title, name, args)
                if not r.isError:
                    failures += 1; log("   !! EXPECTED AN ERROR")
            except Exception as e:  # protocol-level error is also acceptable
                log(f"   (raised {type(e).__name__}: {e})")
        # server still alive after all the bad calls?
        r = await s.call_tool("search_documents", {"query": "password length", "top_k": 1})
        log(f"\n## 8. still alive after errors -> isError={r.isError}, top hit: {json_of(r)['results'][0]['doc']}")

    after = snapshot()
    log("\n\n# READ-ONLY PROOF")
    log(f"files hashed under data/: {len(before)}")
    log(f"identical before/after all calls (incl. 13 bad ones): {before == after}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    sys.exit(0 if (before == after and failures == 0) else 1)


asyncio.run(main())
