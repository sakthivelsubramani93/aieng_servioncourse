"""Transport-independent logic of the sandbox server: its tools, resources and prompts.

Nothing in this file knows about JSON-RPC or MCP messages. Both the from-scratch server (server_raw.py)
and the official-SDK server (server_sdk.py) are thin wrappers around these functions.

Security design (the point of a "sandbox"):
  * only files directly inside <sandbox>/docs can be read (no sub-folders, no `..`, no absolute paths)
  * the only thing that can be written is <sandbox>/workspace/notes.json
  * the calculator parses with `ast` and never calls eval()
  * there is no shell, no network and no environment access
"""
import ast
import json
import operator
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

SERVER_NAME = "mcp-lab-sandbox"
SERVER_VERSION = "1.0.0"
INSTRUCTIONS = (
    "Sandbox demo server. Use search_docs to look things up in the handbook, FAQ and MCP primer, "
    "calculator for arithmetic, and the note tools for short notes. add_note and delete_note change state."
)
DEFAULT_SANDBOX = Path(__file__).resolve().parent.parent / "sandbox"
ALLOWED_SUFFIXES = {".md", ".txt"}


class ToolError(Exception):
    """An expected failure whose message is meant to be read by the model so it can correct itself."""


class ResourceNotFound(Exception):
    pass


class PromptError(Exception):
    pass


def sandbox_root() -> Path:
    return Path(os.environ.get("MCP_LAB_SANDBOX") or DEFAULT_SANDBOX)


def docs_dir() -> Path:
    return sandbox_root() / "docs"


def workspace_dir() -> Path:
    return sandbox_root() / "workspace"


# --------------------------------------------------------------------------- path safety
def safe_doc_path(name: str) -> Path:
    """Resolve a file name to a path that is guaranteed to be a direct child of the docs folder."""
    if not name or "\x00" in name:
        raise ToolError("Invalid file name.")
    base = docs_dir().resolve()
    candidate = (base / name).resolve()
    if candidate.parent != base or candidate.suffix.lower() not in ALLOWED_SUFFIXES:
        raise ToolError(f"Access denied: {name!r} is outside the sandbox docs folder.")
    return candidate


# --------------------------------------------------------------------------- calculator
_BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
           ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and (abs(right) > 100 or abs(left) > 1_000_000):
            raise ToolError("Exponent too large.")
        try:
            return _BINARY[type(node.op)](left, right)
        except ZeroDivisionError:
            raise ToolError("Division by zero.") from None
    raise ToolError("Only numbers and + - * / // % ** ( ) are allowed.")


def calculator(expression: str) -> Tuple[str, Dict[str, Any]]:
    if len(expression) > 200:
        raise ToolError("Expression is too long (max 200 characters).")
    try:
        result = _eval(ast.parse(expression.strip(), mode="eval"))
    except SyntaxError:
        raise ToolError("Could not parse the expression.") from None
    except (RecursionError, OverflowError):
        raise ToolError("Expression is too complex.") from None
    if not isinstance(result, (int, float)):
        raise ToolError("The result is not a real number.")
    if isinstance(result, float):
        result = round(result, 10)
    return f"{expression.strip()} = {result}", {"expression": expression.strip(), "result": result}


# --------------------------------------------------------------------------- docs search
def search_docs(query: str, max_results: int = 3) -> Tuple[str, Dict[str, Any]]:
    terms = sorted({t for t in re.findall(r"[a-z0-9]+", query.lower()) if len(t) > 2})
    if not terms:
        raise ToolError("The query needs at least one word with 3 or more letters.")
    hits = []
    for path in sorted(docs_dir().glob("*")):
        if path.suffix.lower() not in ALLOWED_SUFFIXES or not path.is_file():
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            score = sum(1 for t in terms if t in line.lower())
            if score:
                hits.append((-score, path.name, number, line.strip()))
    hits.sort()
    matches = [{"file": f, "line": n, "score": -s, "snippet": text[:200]} for s, f, n, text in hits[:max_results]]
    text = "\n".join(f"{m['file']}:{m['line']}: {m['snippet']}" for m in matches) or "No matches."
    return text, {"query": query, "matches": matches}


# --------------------------------------------------------------------------- notes (the only writable state)
def _notes_path() -> Path:
    return workspace_dir() / "notes.json"


def _load_notes() -> Dict[str, Any]:
    path = _notes_path()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"next_id": 1, "notes": []}


def _save_notes(data: Dict[str, Any]) -> None:
    workspace_dir().mkdir(parents=True, exist_ok=True)
    _notes_path().write_text(json.dumps(data, indent=2), encoding="utf-8")


def add_note(text: str) -> Tuple[str, Dict[str, Any]]:
    text = text.strip()
    if not text:
        raise ToolError("Note text must not be empty.")
    if len(text) > 500:
        raise ToolError("Note text is too long (max 500 characters).")
    data = _load_notes()
    note = {"id": data["next_id"], "text": text}
    data["notes"].append(note)
    data["next_id"] += 1
    _save_notes(data)
    return f"Saved note #{note['id']}.", note


def list_notes() -> Tuple[str, Dict[str, Any]]:
    notes = _load_notes()["notes"]
    text = "\n".join(f"#{n['id']}: {n['text']}" for n in notes) or "No notes yet."
    return text, {"count": len(notes), "notes": notes}


def delete_note(id: int) -> Tuple[str, Dict[str, Any]]:  # noqa: A002 - "id" is the public argument name
    data = _load_notes()
    remaining = [n for n in data["notes"] if n["id"] != id]
    if len(remaining) == len(data["notes"]):
        raise ToolError(f"No note with id {id}.")
    data["notes"] = remaining
    _save_notes(data)
    return f"Deleted note #{id}.", {"deleted": id}


# --------------------------------------------------------------------------- tool registry
def _annotations(read_only: bool, destructive: bool = False, idempotent: bool = True) -> Dict[str, bool]:
    return {"readOnlyHint": read_only, "destructiveHint": destructive, "idempotentHint": idempotent, "openWorldHint": False}


TOOLS: List[Dict[str, Any]] = [
    {
        "name": "calculator", "title": "Calculator",
        "description": "Evaluate an arithmetic expression such as 12*(3+4). Supports + - * / // % ** and parentheses.",
        "inputSchema": {"type": "object", "properties": {"expression": {"type": "string", "description": "Arithmetic expression"}},
                        "required": ["expression"], "additionalProperties": False},
        "annotations": _annotations(read_only=True), "handler": calculator,
    },
    {
        "name": "search_docs", "title": "Search documents",
        "description": "Keyword search across the sandbox handbook, FAQ and primer. Returns file, line and snippet.",
        "inputSchema": {"type": "object",
                        "properties": {"query": {"type": "string", "description": "Words to look for"},
                                       "max_results": {"type": "integer", "minimum": 1, "maximum": 10, "description": "Default 3"}},
                        "required": ["query"], "additionalProperties": False},
        "annotations": _annotations(read_only=True), "handler": search_docs,
    },
    {
        "name": "add_note", "title": "Add note",
        "description": "Save a short note (max 500 characters) to the sandbox workspace. Changes state.",
        "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"], "additionalProperties": False},
        "annotations": _annotations(read_only=False, idempotent=False), "handler": add_note,
    },
    {
        "name": "list_notes", "title": "List notes",
        "description": "List all saved notes.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": _annotations(read_only=True), "handler": list_notes,
    },
    {
        "name": "delete_note", "title": "Delete note",
        "description": "Permanently delete a note by id. Destructive.",
        "inputSchema": {"type": "object", "properties": {"id": {"type": "integer", "description": "Note id"}},
                        "required": ["id"], "additionalProperties": False},
        "annotations": _annotations(read_only=False, destructive=True, idempotent=False), "handler": delete_note,
    },
]


def public_tool(tool: Dict[str, Any]) -> Dict[str, Any]:
    """What goes on the wire in tools/list: the definition without the Python handler."""
    return {k: v for k, v in tool.items() if k != "handler"}


def find_tool(name: str):
    return next((t for t in TOOLS if t["name"] == name), None)


_TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool}


def validate_arguments(schema: Dict[str, Any], arguments: Any) -> None:
    """A tiny JSON-Schema subset (type, required, additionalProperties, minimum, maximum)."""
    if not isinstance(arguments, dict):
        raise ToolError("Invalid arguments: expected an object.")
    props = schema.get("properties", {})
    for key in schema.get("required", []):
        if key not in arguments:
            raise ToolError(f"Invalid arguments: missing required field '{key}'.")
    for key, value in arguments.items():
        if key not in props:
            if schema.get("additionalProperties") is False:
                raise ToolError(f"Invalid arguments: unexpected field '{key}'.")
            continue
        spec = props[key]
        expected = _TYPES.get(spec.get("type"))
        is_bool = isinstance(value, bool)
        if expected and (is_bool != (spec.get("type") == "boolean") or not isinstance(value, expected)):
            raise ToolError(f"Invalid arguments: '{key}' must be of type {spec['type']}.")
        if isinstance(value, (int, float)) and not is_bool:
            if "minimum" in spec and value < spec["minimum"]:
                raise ToolError(f"Invalid arguments: '{key}' must be >= {spec['minimum']}.")
            if "maximum" in spec and value > spec["maximum"]:
                raise ToolError(f"Invalid arguments: '{key}' must be <= {spec['maximum']}.")


def run_tool(tool: Dict[str, Any], arguments: Any) -> Tuple[str, Dict[str, Any]]:
    validate_arguments(tool["inputSchema"], arguments)
    return tool["handler"](**arguments)


# --------------------------------------------------------------------------- resources
def list_resources() -> List[Dict[str, Any]]:
    resources = [{"uri": "notes://all", "name": "notes", "title": "Saved notes",
                  "description": "All notes as JSON", "mimeType": "application/json"}]
    for path in sorted(docs_dir().glob("*")):
        if path.is_file() and path.suffix.lower() in ALLOWED_SUFFIXES:
            resources.append({"uri": f"docs://{path.name}", "name": path.name, "title": path.stem.replace("_", " ").title(),
                              "description": "Sandbox document", "mimeType": "text/markdown"})
    return resources


def list_resource_templates() -> List[Dict[str, Any]]:
    return [{"uriTemplate": "docs://{filename}", "name": "doc", "title": "Sandbox document",
             "description": "Read any document in the sandbox docs folder", "mimeType": "text/markdown"}]


def read_doc_text(filename: str) -> str:
    try:
        path = safe_doc_path(filename)
    except ToolError as exc:
        raise ResourceNotFound(str(exc)) from None
    if not path.is_file():
        raise ResourceNotFound(f"No such document: {filename}")
    return path.read_text(encoding="utf-8")


def read_resource(uri: str) -> Dict[str, Any]:
    if uri == "notes://all":
        return {"uri": uri, "mimeType": "application/json", "text": json.dumps(_load_notes()["notes"], indent=2)}
    if uri.startswith("docs://"):
        return {"uri": uri, "mimeType": "text/markdown", "text": read_doc_text(uri[len("docs://"):])}
    raise ResourceNotFound(f"Unknown resource: {uri}")


# --------------------------------------------------------------------------- prompts
PROMPTS: List[Dict[str, Any]] = [
    {"name": "summarize_doc", "title": "Summarize a document",
     "description": "Ask the model for a 3-bullet summary of one sandbox document.",
     "arguments": [{"name": "filename", "description": "e.g. handbook.md", "required": True}]},
    {"name": "explain_concept", "title": "Explain a concept",
     "description": "Explain a concept for a chosen audience.",
     "arguments": [{"name": "concept", "required": True}, {"name": "audience", "description": "default: beginner", "required": False}]},
    {"name": "triage_notes", "title": "Triage my notes",
     "description": "Group the saved notes by priority.", "arguments": []},
]


def get_prompt(name: str, arguments: Dict[str, str]) -> Dict[str, Any]:
    arguments = arguments or {}
    if name == "summarize_doc":
        if "filename" not in arguments:
            raise PromptError("Missing required argument: filename")
        try:
            body = read_doc_text(arguments["filename"])
        except ResourceNotFound as exc:
            raise PromptError(str(exc)) from None
        text = f"Summarize the following document in exactly 3 bullet points.\n\n---\n{body}\n---"
        return {"description": "Summarize a sandbox document", "messages": [{"role": "user", "content": {"type": "text", "text": text}}]}
    if name == "explain_concept":
        if "concept" not in arguments:
            raise PromptError("Missing required argument: concept")
        audience = arguments.get("audience") or "beginner"
        text = f"Explain '{arguments['concept']}' to a {audience}. Use one analogy and one concrete example."
        return {"description": "Explain a concept", "messages": [{"role": "user", "content": {"type": "text", "text": text}}]}
    if name == "triage_notes":
        listing, _ = list_notes()
        text = f"Group these notes into High / Medium / Low priority and say why:\n\n{listing}"
        return {"description": "Triage notes", "messages": [{"role": "user", "content": {"type": "text", "text": text}}]}
    raise PromptError(f"Unknown prompt: {name}")
