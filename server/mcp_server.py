"""Local MCP server (FastMCP, stdio) exposing two READ-ONLY tools.

  search_documents  - BM25 keyword search over the local knowledge base
  get_checklist     - returns a checklist from a read-only template file

Run:  python server/mcp_server.py        (speaks MCP over stdio)
Never print to stdout in a stdio server: stdout carries the protocol. Log to stderr.
"""
from __future__ import annotations
import json, sys
from pathlib import Path
from typing import Annotated, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pydantic import Field
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
import core

mcp = FastMCP("northwind-knowledge")
INDEX = core.DocIndex()
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)


@mcp.tool(annotations=READ_ONLY)
def search_documents(
    query: Annotated[str, Field(min_length=1, max_length=core.MAX_QUERY_CHARS,
                                description="Keywords or a short question, e.g. 'how long to report a lost laptop'.")],
    top_k: Annotated[int, Field(ge=1, le=core.MAX_TOP_K, description="How many passages to return (1-10).")] = 3,
    document: Annotated[Optional[str], Field(description="Optional bare filename to restrict the search, e.g. 'it_security_policy.md'.")] = None,
) -> str:
    """Search the local company knowledge base (policies, runbooks, FAQ) and return the best-matching passages with
    file name, section and BM25 score. Read-only: never modifies documents. Returns JSON. An empty 'results' list
    means nothing matched - do not guess an answer in that case."""
    q = core.validate_query(query)
    k = core.validate_top_k(top_k)
    doc = core.validate_doc(document)
    res = INDEX.search(q, k, doc)
    print(f"[search_documents] q={q!r} k={k} doc={doc} -> {len(res)} hits", file=sys.stderr)
    return json.dumps({"query": q, "count": len(res), "results": res}, indent=2)


@mcp.tool(annotations=READ_ONLY)
def get_checklist(
    scenario: Annotated[str, Field(min_length=1, description="One of: onboarding, incident_response, expense_report, security_review.")],
    requirements: Annotated[Optional[list[str]], Field(max_length=core.MAX_REQUIREMENTS,
                            description="Optional situation tags that add conditional items, e.g. ['remote','customer-data','travel'].")] = None,
) -> str:
    """Return a task checklist for a scenario, tailored by requirement tags. Items come from a read-only template
    file derived from the knowledge base; each item says whether it came from the KB ('kb') or is a generic
    template addition. Unknown requirement tags are reported in 'requirements_ignored', not silently dropped.
    Read-only: generates a response only, never saves anything. Returns JSON."""
    out = core.build_checklist(scenario, requirements)
    print(f"[get_checklist] scenario={out['scenario']} applied={out['requirements_applied']} items={out['count']}", file=sys.stderr)
    return json.dumps(out, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
