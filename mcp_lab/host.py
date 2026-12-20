"""The MCP HOST: the AI application that owns the clients, decides which tools the model may see,
and enforces policy (allow-list + human approval for tools that change things).

        user  <->  HOST  --(one client per server)-->  server A / server B / ...

The host is where trust decisions belong. A server is only a provider of capabilities.
"""
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from mcp_lab.client_raw import RawMCPClient, MCPError


@dataclass
class ServerConfig:
    """One entry of the host's "mcpServers" configuration (like claude_desktop_config.json)."""
    name: str
    command: List[str]
    env: Dict[str, str] = field(default_factory=dict)
    cwd: Optional[str] = None


@dataclass
class ToolOutcome:
    status: str                     # ok | error | denied | blocked
    text: str = ""
    structured: Any = None
    qualified_name: str = ""


class MCPHost:
    def __init__(self, servers: List[ServerConfig], approver: Optional[Callable[[dict, dict], bool]] = None,
                 allowed_tools: Optional[set] = None, on_message: Optional[Callable] = None):
        self.configs = {s.name: s for s in servers}
        self.approver = approver                # (tool_info, arguments) -> bool ; None = deny everything that needs approval
        self.allowed_tools = allowed_tools      # None = allow all discovered tools; else a set of qualified names
        self.on_message = on_message
        self.clients: Dict[str, RawMCPClient] = {}
        self._catalog: Dict[str, dict] = {}

    # ------------------------------------------------------------------ connections
    def connect_all(self) -> "MCPHost":
        for cfg in self.configs.values():
            client = RawMCPClient(cfg.command, env=cfg.env, cwd=cfg.cwd,
                                  on_message=(lambda d, m, n=cfg.name: self.on_message(n, d, m)) if self.on_message else None)
            client.connect()
            self.clients[cfg.name] = client
        self.refresh_catalog()
        return self

    def close(self) -> None:
        for client in self.clients.values():
            client.close()
        self.clients.clear()

    def __enter__(self) -> "MCPHost":
        return self.connect_all()

    def __exit__(self, *exc) -> None:
        self.close()

    # ------------------------------------------------------------------ discovery
    def refresh_catalog(self) -> Dict[str, dict]:
        """Aggregate every server's tools under a qualified name `server__tool` so names can never collide."""
        self._catalog = {}
        for server, client in self.clients.items():
            for tool in client.list_tools():
                qualified = f"{server}__{tool['name']}"
                if self.allowed_tools is not None and qualified not in self.allowed_tools:
                    continue
                self._catalog[qualified] = {**tool, "server": server, "qualified_name": qualified}
        return self._catalog

    def catalog(self) -> List[dict]:
        return list(self._catalog.values())

    def to_openai_tools(self) -> List[dict]:
        """The same catalog as function-calling tool definitions (what you would hand to an LLM API)."""
        return [{"type": "function", "function": {"name": t["qualified_name"], "description": t.get("description", ""),
                                                  "parameters": t["inputSchema"]}} for t in self.catalog()]

    # ------------------------------------------------------------------ policy
    @staticmethod
    def needs_approval(tool: dict) -> bool:
        """Secure default: only tools that EXPLICITLY declare readOnlyHint=true run without a human.

        Tool annotations are hints from the server, not guarantees. They are only as trustworthy as the server.
        """
        return (tool.get("annotations") or {}).get("readOnlyHint") is not True

    # ------------------------------------------------------------------ execution
    def call_tool(self, qualified_name: str, arguments: Optional[dict] = None) -> ToolOutcome:
        arguments = arguments or {}
        tool = self._catalog.get(qualified_name)
        if tool is None:
            return ToolOutcome("blocked", f"Tool {qualified_name!r} is not available to the model.", None, qualified_name)
        if self.needs_approval(tool):
            approved = bool(self.approver and self.approver(tool, arguments))
            if not approved:
                return ToolOutcome("denied", "A human did not approve this action.", None, qualified_name)
        try:
            result = self.clients[tool["server"]].call_tool(tool["name"], arguments)
        except MCPError as exc:
            return ToolOutcome("error", f"Protocol error: {exc}", None, qualified_name)
        text = " ".join(block.get("text", "") for block in result.get("content", []) if block.get("type") == "text")
        return ToolOutcome("error" if result.get("isError") else "ok", text, result.get("structuredContent"), qualified_name)
