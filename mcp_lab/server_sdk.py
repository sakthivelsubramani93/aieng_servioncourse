"""The same sandbox server, written with the OFFICIAL MCP Python SDK (v2, spec 2026-07-28).

    pip install "mcp[cli]"                 # SDK v2: Python 3.11+
    python -m mcp_lab.server_sdk           # stdio (waits for a host; prints nothing)
    mcp dev mcp_lab/server_sdk.py          # opens the MCP Inspector (needs Node.js / npx)

Compare with server_raw.py: here the SDK does the protocol work (JSON-RPC, version negotiation, schemas
from type hints, validation). All real logic still lives in capabilities.py.

NOTE: v1 code used `from mcp.server.fastmcp import FastMCP`. In v2 that import path is gone:
      the class is `MCPServer` in `mcp.server`.
"""
from typing import Any, Dict

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError as SDKToolError
from mcp.types import ToolAnnotations

from mcp_lab import capabilities as cap

mcp = MCPServer(cap.SERVER_NAME, version=cap.SERVER_VERSION, instructions=cap.INSTRUCTIONS)


def _run(handler, **kwargs) -> Dict[str, Any]:
    """Call shared logic; turn our ToolError into the SDK's ToolError (message becomes model-readable content)."""
    try:
        _text, structured = handler(**kwargs)
    except cap.ToolError as exc:
        raise SDKToolError(str(exc)) from exc
    return structured


# ------------------------------------------------------------------ tools (type hints become the JSON Schema)
@mcp.tool(title="Calculator", annotations=ToolAnnotations(read_only_hint=True))
def calculator(expression: str) -> Dict[str, Any]:
    """Evaluate an arithmetic expression such as 12*(3+4). Supports + - * / // % ** and parentheses."""
    return _run(cap.calculator, expression=expression)


@mcp.tool(title="Search documents", annotations=ToolAnnotations(read_only_hint=True))
def search_docs(query: str, max_results: int = 3) -> Dict[str, Any]:
    """Keyword search across the sandbox handbook, FAQ and primer. Returns file, line and snippet."""
    if not 1 <= max_results <= 10:
        raise SDKToolError("max_results must be between 1 and 10.")
    return _run(cap.search_docs, query=query, max_results=max_results)


@mcp.tool(title="Add note", annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False))
def add_note(text: str) -> Dict[str, Any]:
    """Save a short note (max 500 characters) to the sandbox workspace. Changes state."""
    return _run(cap.add_note, text=text)


@mcp.tool(title="List notes", annotations=ToolAnnotations(read_only_hint=True))
def list_notes() -> Dict[str, Any]:
    """List all saved notes."""
    return _run(cap.list_notes)


@mcp.tool(title="Delete note", annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True))
def delete_note(id: int) -> Dict[str, Any]:  # noqa: A002
    """Permanently delete a note by id. Destructive."""
    return _run(cap.delete_note, id=id)


# ------------------------------------------------------------------ resources
@mcp.resource("notes://all")
def all_notes() -> str:
    """All notes as JSON."""
    return cap.read_resource("notes://all")["text"]


@mcp.resource("docs://{filename}")
def read_doc(filename: str) -> str:
    """Read a document from the sandbox docs folder (path traversal is rejected)."""
    try:
        return cap.read_doc_text(filename)
    except cap.ResourceNotFound as exc:
        raise ValueError(str(exc)) from exc


# ------------------------------------------------------------------ prompts
def _prompt_text(name: str, **arguments: str) -> str:
    try:
        return cap.get_prompt(name, arguments)["messages"][0]["content"]["text"]
    except cap.PromptError as exc:
        raise ValueError(str(exc)) from exc


@mcp.prompt(title="Summarize a document")
def summarize_doc(filename: str) -> str:
    """Ask the model for a 3-bullet summary of one sandbox document."""
    return _prompt_text("summarize_doc", filename=filename)


@mcp.prompt(title="Explain a concept")
def explain_concept(concept: str, audience: str = "beginner") -> str:
    """Explain a concept for a chosen audience."""
    return _prompt_text("explain_concept", concept=concept, audience=audience)


@mcp.prompt(title="Triage my notes")
def triage_notes() -> str:
    """Group the saved notes by priority."""
    return _prompt_text("triage_notes")


if __name__ == "__main__":
    mcp.run()   # no argument = stdio, the default
