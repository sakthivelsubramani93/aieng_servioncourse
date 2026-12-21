"""A scripted, local stand-in for Ollama, used for offline demos and tests.

It serves BOTH wire formats the two frameworks use, so the real client code paths run unchanged:
  POST /api/chat              (Ollama native, used by the LangGraph implementation)
  POST /v1/chat/completions   (OpenAI-compatible, used by CrewAI's LLM("ollama/..."))
Each request pops the next scripted reply: a string (assistant text) or ToolCall(name, args).
The replies are written by the repo author. The frameworks, tools, validation and checks are real.
"""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer


@dataclass
class ToolCall:
    name: str
    args: dict


class ScriptedServer:
    def __init__(self):
        self.queue: list = []
        self.requests: list[tuple[str, dict]] = []
        server = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, obj):
                b = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                self._send(200, {"status": "scripted mock"})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                server.requests.append((self.path, body))
                if not server.queue:
                    return self._send(500, {"error": "ScriptedServer ran out of scripted replies"})
                item = server.queue.pop(0)
                if self.path.endswith("/chat/completions"):
                    if isinstance(item, ToolCall):
                        msg = {"role": "assistant", "content": None, "tool_calls": [{
                            "id": f"call_{len(server.requests)}", "type": "function",
                            "function": {"name": item.name, "arguments": json.dumps(item.args)}}]}
                        reason = "tool_calls"
                    else:
                        msg, reason = {"role": "assistant", "content": item}, "stop"
                    return self._send(200, {"id": "mock", "object": "chat.completion", "created": 0,
                                            "model": body.get("model", "mock"),
                                            "choices": [{"index": 0, "message": msg, "finish_reason": reason}],
                                            "usage": {"prompt_tokens": 100, "completion_tokens": 50,
                                                      "total_tokens": 150}})
                if isinstance(item, ToolCall):
                    return self._send(500, {"error": "tool calls are not scripted for /api/chat in this project"})
                return self._send(200, {"message": {"role": "assistant", "content": item},
                                        "prompt_eval_count": 100, "eval_count": 50})

        self._httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.port = self._httpd.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self._httpd.serve_forever, daemon=True).start()

    def script(self, *items):
        self.queue = list(items)
        self.requests = []
        return self

    def close(self):
        self._httpd.shutdown()
