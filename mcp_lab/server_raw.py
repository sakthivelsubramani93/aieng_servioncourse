"""A from-scratch MCP server over stdio (standard library only) so you can SEE the protocol.

It speaks two protocol "eras":
  * MODERN  - spec 2026-07-28: stateless. No handshake. Every request carries its protocol version in `_meta`.
              `server/discover` returns identity + capabilities. Results carry `resultType: "complete"`.
  * LEGACY  - spec 2025-11-25 and earlier: `initialize` request -> `notifications/initialized` -> normal requests.

Run:   python -m mcp_lab.server_raw                 (dual-era)
       python -m mcp_lab.server_raw --legacy-only   (pretends to be an older server, to test client fallback)

Wire format (stdio transport): one JSON-RPC 2.0 message per line. stdout is ONLY for protocol messages;
anything for humans goes to stderr.
"""
import argparse
import json
import sys
from typing import Any, Dict, Optional

from mcp_lab.capabilities import (
    INSTRUCTIONS, PROMPTS, SERVER_NAME, SERVER_VERSION, TOOLS, PromptError, ResourceNotFound, ToolError,
    find_tool, get_prompt, list_resource_templates, list_resources, public_tool, read_resource, run_tool,
)

MODERN_VERSION = "2026-07-28"
LEGACY_VERSION = "2025-11-25"
SUPPORTED_VERSIONS = [MODERN_VERSION]
META_VERSION = "io.modelcontextprotocol/protocolVersion"
META_SERVER_INFO = "io.modelcontextprotocol/serverInfo"
SERVER_INFO = {"name": SERVER_NAME, "version": SERVER_VERSION}

# JSON-RPC error codes
PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS, INTERNAL_ERROR = -32700, -32600, -32601, -32602, -32603
RESOURCE_NOT_FOUND = -32002


class RpcError(Exception):
    def __init__(self, code: int, message: str, data: Any = None):
        super().__init__(message)
        self.code, self.message, self.data = code, message, data


def log(text: str) -> None:
    print(f"[server_raw] {text}", file=sys.stderr, flush=True)


class RawServer:
    def __init__(self, legacy_only: bool = False):
        self.legacy_only = legacy_only
        self._initialize_seen = False   # legacy handshake state
        self._initialized = False

    # ------------------------------------------------------------------ message level
    def handle(self, msg: Any) -> Optional[Dict[str, Any]]:
        """Take one decoded JSON-RPC message, return the response to send (or None for notifications)."""
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            return self._error(None, INVALID_REQUEST, "Invalid Request")
        method, request_id = msg.get("method"), msg.get("id")
        params = msg.get("params") or {}
        if method is None:          # a response from the client - servers on stdio never expect these
            return None
        if "id" not in msg:         # notification: never answered
            if method == "notifications/initialized" and self._initialize_seen:
                self._initialized = True
            return None
        try:
            result = self._dispatch(method, params)
            return {"jsonrpc": "2.0", "id": request_id, "result": result}
        except RpcError as exc:
            return self._error(request_id, exc.code, exc.message, exc.data)
        except Exception as exc:  # noqa: BLE001 - never crash the server, never leak internals to the client
            log(f"internal error in {method}: {type(exc).__name__}: {exc}")
            return self._error(request_id, INTERNAL_ERROR, "Internal error")

    @staticmethod
    def _error(request_id, code, message, data=None) -> Dict[str, Any]:
        error = {"code": code, "message": message}
        if data is not None:
            error["data"] = data
        return {"jsonrpc": "2.0", "id": request_id, "error": error}

    # ------------------------------------------------------------------ era handling
    def _dispatch(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        meta = params.get("_meta") or {}
        version = None if self.legacy_only else meta.get(META_VERSION)

        if method == "initialize":                                   # legacy handshake
            return self._initialize()
        if method == "ping":                                         # legacy only (removed in 2026-07-28)
            if self._initialized:
                return {}
            raise RpcError(METHOD_NOT_FOUND, "Method not found")
        if method == "server/discover":                              # modern only
            if self.legacy_only:
                raise RpcError(METHOD_NOT_FOUND, "Method not found")
            self._check_version(version)
            return self._discover()
        if version is not None:                                      # modern request
            self._check_version(version)
            return self._modernize(method, self._route(method, params))
        if self._initialized:                                        # legacy request after the handshake
            return self._route(method, params)
        raise RpcError(INVALID_PARAMS,
                       f"Missing _meta['{META_VERSION}'] and no initialize handshake has been completed.")

    @staticmethod
    def _check_version(version: Optional[str]) -> None:
        if version is not None and version not in SUPPORTED_VERSIONS:
            raise RpcError(INVALID_PARAMS, "Unsupported protocol version",
                           {"requested": version, "supported": SUPPORTED_VERSIONS})

    def _initialize(self) -> Dict[str, Any]:
        self._initialize_seen = True
        return {
            "protocolVersion": LEGACY_VERSION,
            "capabilities": {"tools": {"listChanged": False}, "resources": {"subscribe": False, "listChanged": False},
                             "prompts": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
            "instructions": INSTRUCTIONS,
        }

    def _discover(self) -> Dict[str, Any]:
        return {
            "resultType": "complete",
            "supportedVersions": SUPPORTED_VERSIONS,
            "capabilities": {"tools": {}, "resources": {}, "prompts": {}},
            "_meta": {META_SERVER_INFO: SERVER_INFO},
            "instructions": INSTRUCTIONS,
            "ttlMs": 3_600_000,
            "cacheScope": "public",
        }

    @staticmethod
    def _modernize(method: str, result: Dict[str, Any]) -> Dict[str, Any]:
        """Add the fields every 2026-07-28 result carries."""
        out = {"resultType": "complete", **result, "_meta": {META_SERVER_INFO: SERVER_INFO}}
        if method.endswith("/list"):
            out.update({"ttlMs": 60_000, "cacheScope": "public"})  # list results are cacheable
        return out

    # ------------------------------------------------------------------ the actual MCP methods (same in both eras)
    def _route(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        if method == "tools/list":
            return {"tools": [public_tool(t) for t in TOOLS]}
        if method == "tools/call":
            return self._call_tool(params)
        if method == "resources/list":
            return {"resources": list_resources()}
        if method == "resources/templates/list":
            return {"resourceTemplates": list_resource_templates()}
        if method == "resources/read":
            uri = params.get("uri")
            if not isinstance(uri, str):
                raise RpcError(INVALID_PARAMS, "'uri' is required")
            try:
                return {"contents": [read_resource(uri)]}
            except ResourceNotFound as exc:
                raise RpcError(RESOURCE_NOT_FOUND, str(exc), {"uri": uri}) from None
        if method == "prompts/list":
            return {"prompts": PROMPTS}
        if method == "prompts/get":
            try:
                return get_prompt(params.get("name", ""), params.get("arguments") or {})
            except PromptError as exc:
                raise RpcError(INVALID_PARAMS, str(exc)) from None
        raise RpcError(METHOD_NOT_FOUND, "Method not found")

    @staticmethod
    def _call_tool(params: Dict[str, Any]) -> Dict[str, Any]:
        name = params.get("name")
        tool = find_tool(name) if isinstance(name, str) else None
        if tool is None:   # protocol error: the client asked for something that does not exist
            raise RpcError(INVALID_PARAMS, f"Unknown tool: {name}")
        try:
            text, structured = run_tool(tool, params.get("arguments") or {})
        except ToolError as exc:   # tool EXECUTION error: reported in the result so the model can read it and retry
            return {"content": [{"type": "text", "text": str(exc)}], "isError": True}
        except Exception as exc:  # noqa: BLE001
            log(f"tool {name} crashed: {type(exc).__name__}: {exc}")
            return {"content": [{"type": "text", "text": "Internal tool error."}], "isError": True}
        return {"content": [{"type": "text", "text": text}], "structuredContent": structured, "isError": False}

    # ------------------------------------------------------------------ transport: stdio
    def serve(self, stdin=None, stdout=None) -> None:
        stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
        log(f"ready (legacy_only={self.legacy_only}); waiting for messages on stdin")
        for line in stdin:                      # EOF on stdin = the client is shutting us down
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                response = self._error(None, PARSE_ERROR, "Parse error")
            else:
                response = self.handle(msg)
            if response is not None:
                stdout.write(json.dumps(response, separators=(",", ":")) + "\n")   # one message per line, no embedded newlines
                stdout.flush()
        log("stdin closed; exiting")


def main() -> None:
    parser = argparse.ArgumentParser(description="From-scratch MCP sandbox server (stdio)")
    parser.add_argument("--legacy-only", action="store_true", help="behave like a pre-2026 server (no server/discover)")
    RawServer(legacy_only=parser.parse_args().legacy_only).serve()


if __name__ == "__main__":
    main()
