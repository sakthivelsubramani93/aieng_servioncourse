"""MCP server (stdio) exposing two read-only tools. Run: python -m app.mcp_server"""

import json

from mcp.server.mcpserver import MCPServer

from . import rag

server = MCPServer("cxone-knowledge")


@server.tool()
def search_documents(query: str) -> list[dict]:
    """Search approved implementation notes."""
    return rag.search(query[:200])


@server.tool()
def get_checklist(topics: list[str]) -> list[str]:
    """Return go-live checklist items for the given topics."""
    lists = json.loads((rag.DATA / "checklists.json").read_text())
    return [item for t in ["base", *topics[:20]] for item in lists.get(t, [])]


if __name__ == "__main__":
    server.run()
