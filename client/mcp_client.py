"""Tiny reusable MCP client helper (official SDK, stdio transport)."""
from __future__ import annotations
import json, sys
from contextlib import asynccontextmanager
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = Path(__file__).resolve().parent.parent / "server" / "mcp_server.py"


@asynccontextmanager
async def connect(server_path: Path = SERVER):
    params = StdioServerParameters(command=sys.executable, args=["-I", str(server_path)])
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            init = await s.initialize()
            yield s, init


def text_of(result) -> str:
    return "".join(c.text for c in result.content if getattr(c, "type", "") == "text")


def json_of(result):
    return json.loads(text_of(result))
