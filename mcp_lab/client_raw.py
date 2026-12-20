"""A from-scratch MCP client over stdio (standard library only).

What it demonstrates:
  * launching a server as a subprocess and speaking newline-delimited JSON-RPC over its stdin/stdout
  * version negotiation exactly as the 2026-07-28 stdio spec describes: PROBE with `server/discover` first;
    if the server answers, it is modern; if it answers with something else (or not at all), fall back to the
    legacy `initialize` handshake - but never fall back when a modern server says "unsupported version"
  * a wire log of every message, so the protocol is visible
"""
import json
import os
import queue
import subprocess
import threading
import time
from typing import Any, Callable, Dict, List, Optional

MODERN_VERSION = "2026-07-28"
LEGACY_VERSION = "2025-11-25"
META_VERSION = "io.modelcontextprotocol/protocolVersion"
META_CLIENT_INFO = "io.modelcontextprotocol/clientInfo"
META_CLIENT_CAPS = "io.modelcontextprotocol/clientCapabilities"
META_SERVER_INFO = "io.modelcontextprotocol/serverInfo"

# Like the official SDK, give the child a minimal environment instead of inheriting every secret you have.
_ENV_ALLOWLIST = ("PATH", "HOME", "LOGNAME", "SHELL", "TERM", "USER", "SYSTEMROOT", "TEMP", "TMP", "LANG", "LC_ALL")


def minimal_env(extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    env = {k: os.environ[k] for k in _ENV_ALLOWLIST if k in os.environ}
    env.update(extra or {})
    return env


class MCPError(Exception):
    """The server answered with a JSON-RPC error object."""

    def __init__(self, code: int, message: str, data: Any = None):
        super().__init__(f"[{code}] {message}")
        self.code, self.message, self.data = code, message, data


class RawMCPClient:
    def __init__(self, command: List[str], env: Optional[Dict[str, str]] = None, cwd: Optional[str] = None,
                 client_name: str = "mcp-lab-client", client_version: str = "1.0.0",
                 timeout: float = 10.0, probe_timeout: float = 3.0,
                 on_message: Optional[Callable[[str, dict], None]] = None):
        self.command, self.env, self.cwd = command, env, cwd
        self.client_info = {"name": client_name, "version": client_version}
        self.timeout, self.probe_timeout, self.on_message = timeout, probe_timeout, on_message
        self.wire: List[Dict[str, Any]] = []           # every message, in order
        self.mode: Optional[str] = None                 # "modern" | "legacy"
        self.protocol_version: Optional[str] = None
        self.server_info: Optional[dict] = None
        self.capabilities: Optional[dict] = None
        self.instructions: Optional[str] = None
        self._proc: Optional[subprocess.Popen] = None
        self._inbox: "queue.Queue[Optional[dict]]" = queue.Queue()
        self._next_id = 0
        self.stderr_lines: List[str] = []
        self._threads: List[threading.Thread] = []

    # ------------------------------------------------------------------ lifecycle
    def __enter__(self) -> "RawMCPClient":
        self.connect()
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def connect(self) -> "RawMCPClient":
        self._spawn()
        try:
            result = self._request("server/discover", {}, era="modern", timeout=self.probe_timeout)
        except MCPError as err:
            if isinstance(err.data, dict) and "supported" in err.data:
                raise        # a modern server that does not speak our version: do NOT fall back to initialize
            self._legacy_handshake()
        except TimeoutError:
            self._legacy_handshake()
        else:
            self._adopt_modern(result)
        return self

    def close(self) -> None:
        """Shutdown per the stdio spec: close stdin, wait, then terminate if the server lingers."""
        proc, self._proc = self._proc, None
        if proc is None:
            return
        try:
            proc.stdin.close()
            proc.wait(timeout=3)
        except Exception:  # noqa: BLE001
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        for thread in self._threads:        # readers end on EOF once the process is gone
            thread.join(timeout=2)
        for pipe in (proc.stdout, proc.stderr):
            try:
                pipe.close()
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------------ plumbing
    def _spawn(self) -> None:
        self._proc = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      text=True, encoding="utf-8", bufsize=1, env=self.env, cwd=self.cwd)
        self._threads = [threading.Thread(target=self._read_stdout, daemon=True),
                         threading.Thread(target=self._read_stderr, daemon=True)]
        for thread in self._threads:
            thread.start()

    def _read_stdout(self) -> None:
        for line in self._proc.stdout:
            line = line.strip()
            if line:
                try:
                    self._inbox.put(json.loads(line))
                except json.JSONDecodeError:
                    self.stderr_lines.append(f"(non-JSON on stdout) {line}")
        self._inbox.put(None)  # EOF sentinel

    def _read_stderr(self) -> None:
        for line in self._proc.stderr:
            self.stderr_lines.append(line.rstrip())

    def _log(self, direction: str, msg: dict) -> None:
        self.wire.append({"dir": direction, "msg": msg})
        if self.on_message:
            self.on_message(direction, msg)

    def _send(self, msg: dict) -> None:
        self._log("->", msg)
        self._proc.stdin.write(json.dumps(msg, separators=(",", ":")) + "\n")
        self._proc.stdin.flush()

    def _meta(self) -> dict:
        return {META_VERSION: MODERN_VERSION, META_CLIENT_INFO: self.client_info, META_CLIENT_CAPS: {}}

    def _request(self, method: str, params: Optional[dict] = None, era: Optional[str] = None,
                 timeout: Optional[float] = None) -> dict:
        era = era or self.mode
        params = dict(params or {})
        if era == "modern":
            params["_meta"] = {**params.get("_meta", {}), **self._meta()}   # EVERY modern request is self-describing
        self._next_id += 1
        request_id = self._next_id
        self._send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})

        deadline = time.monotonic() + (timeout or self.timeout)
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"No response to {method} within {timeout or self.timeout}s")
            try:
                msg = self._inbox.get(timeout=remaining)
            except queue.Empty:
                raise TimeoutError(f"No response to {method} within {timeout or self.timeout}s") from None
            if msg is None:
                raise ConnectionError("The server process closed its stdout")
            self._log("<-", msg)
            if msg.get("id") != request_id:
                continue        # a late answer to an abandoned request, or a notification
            if "error" in msg:
                err = msg["error"]
                raise MCPError(err.get("code", -1), err.get("message", ""), err.get("data"))
            return msg["result"]

    # ------------------------------------------------------------------ version negotiation
    def _adopt_modern(self, result: dict) -> None:
        supported = result.get("supportedVersions", [])
        if MODERN_VERSION not in supported:
            raise MCPError(-32000, f"No mutually supported protocol version (server supports {supported})")
        self.mode, self.protocol_version = "modern", MODERN_VERSION
        self.server_info = (result.get("_meta") or {}).get(META_SERVER_INFO)
        self.capabilities, self.instructions = result.get("capabilities"), result.get("instructions")

    def _legacy_handshake(self) -> None:
        result = self._request("initialize", {"protocolVersion": LEGACY_VERSION, "capabilities": {},
                                              "clientInfo": self.client_info}, era="legacy")
        self.mode, self.protocol_version = "legacy", result.get("protocolVersion")
        self.server_info, self.capabilities, self.instructions = result.get("serverInfo"), result.get("capabilities"), result.get("instructions")
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    # ------------------------------------------------------------------ MCP verbs
    def list_tools(self) -> List[dict]:
        return self._request("tools/list")["tools"]

    def call_tool(self, name: str, arguments: Optional[dict] = None) -> dict:
        return self._request("tools/call", {"name": name, "arguments": arguments or {}})

    def list_resources(self) -> List[dict]:
        return self._request("resources/list")["resources"]

    def list_resource_templates(self) -> List[dict]:
        return self._request("resources/templates/list")["resourceTemplates"]

    def read_resource(self, uri: str) -> List[dict]:
        return self._request("resources/read", {"uri": uri})["contents"]

    def list_prompts(self) -> List[dict]:
        return self._request("prompts/list")["prompts"]

    def get_prompt(self, name: str, arguments: Optional[Dict[str, str]] = None) -> dict:
        return self._request("prompts/get", {"name": name, "arguments": arguments or {}})

    def ping(self) -> dict:
        """Legacy-era only: `ping` was removed in 2026-07-28."""
        return self._request("ping")
