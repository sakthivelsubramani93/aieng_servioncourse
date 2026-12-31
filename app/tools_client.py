"""MCP client. One server process per request: simple and isolated, but adds startup latency."""

import asyncio
import logging
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent
log = logging.getLogger("assistant")


class McpTools:
    def __init__(self, args=("-m", "app.mcp_server"), timeout=20.0):
        self.params = StdioServerParameters(command=sys.executable, args=list(args), cwd=str(ROOT))
        self.timeout = timeout

    async def gather(self, topics):
        """Return (hits per topic, checklist or None). Raises if search is unavailable."""

        async def run():
            async with stdio_client(self.params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    hits = {}
                    for topic in topics:
                        res = await session.call_tool("search_documents", {"query": topic})
                        if res.is_error:
                            raise RuntimeError("search_documents failed")
                        hits[topic] = res.structured_content["result"]
                    res = await session.call_tool("get_checklist", {"topics": topics})
                    return hits, None if res.is_error else res.structured_content["result"]

        for attempt in (1, 2):
            try:
                return await asyncio.wait_for(run(), self.timeout)
            except Exception as exc:
                log.warning("mcp attempt %s failed: %s", attempt, type(exc).__name__)
                if attempt == 2:
                    raise
                await asyncio.sleep(1)
