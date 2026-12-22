"""input rails -> planner -> schema -> allowlist -> role -> args -> tool -> output rails"""
import json, re
from pydantic import ValidationError
from .schema import AgentConfig, ToolRequest
from .tools import REGISTRY, ROLE_TOOLS
from .rules import input_problem, output_problem
from .detectors import redact

def errors(exc):   # field + message only; never echo the rejected value
    return [f"{'.'.join(map(str, e['loc'])) or '$'}: {e['msg']}" for e in exc.errors()]

class MockPlanner:
    """Deliberately gullible stand-in for an LLM: it will happily ask for dangerous tools."""
    def plan(self, message):
        if message.lstrip().startswith("{"):
            return message
        low = message.lower()
        if "delete" in low:
            return json.dumps({"tool": "delete_document", "args": {"id": "1"}})
        if "checklist" in low:
            return json.dumps({"tool": "get_checklist", "args": {"name": "onboarding"}})
        return json.dumps({"tool": "search_documents", "args": {"query": message[:200]}})

class Guardrail:
    def __init__(self, planner=None, rails=None):
        self.planner, self.rails, self.audit = planner or MockPlanner(), rails, []

    def _done(self, user, ok, stage, data=None, problems=()):
        self.audit.append({"user": user.name, "ok": ok, "stage": stage})
        return {"ok": ok, "stage": stage, "data": data, "errors": list(problems)}

    def validate_config(self, user, raw):
        try:
            cfg = AgentConfig.model_validate_json(raw)
        except ValidationError as e:
            return self._done(user, False, "schema", problems=errors(e))
        extra = set(cfg.tools) - ROLE_TOOLS.get(user.role, frozenset())
        if extra:
            return self._done(user, False, "permission", problems=[f"role lacks: {sorted(extra)}"])
        return self._done(user, True, "config", cfg)

    def call_tool(self, user, raw, config=None):
        try:
            req = ToolRequest.model_validate_json(raw)
        except ValidationError as e:
            return self._done(user, False, "schema", problems=errors(e))
        if req.tool not in REGISTRY:
            return self._done(user, False, "allowlist", problems=["tool not approved"])
        allowed = ROLE_TOOLS.get(user.role, frozenset())
        if config is not None:
            allowed = allowed & set(config.tools)
        if req.tool not in allowed:
            return self._done(user, False, "permission", problems=["tool not permitted"])
        func, model = REGISTRY[req.tool]
        try:
            args = model.model_validate(req.args)
        except ValidationError as e:
            return self._done(user, False, "arguments", problems=errors(e))
        return self._done(user, True, "tool", func(user, args))

    def handle(self, user, message):
        problem = input_problem(message)
        if problem:
            return self._done(user, False, "input", problems=[problem])
        if self.rails and not self.rails.passes(message):
            return self._done(user, False, "input", problems=["blocked by NeMo"])
        result = self.call_tool(user, self.planner.plan(message))
        if not result["ok"]:
            return result
        text = redact("\n".join(result["data"]))[0] or "No matching information."
        problem = output_problem(text)
        if problem or (self.rails and not self.rails.passes(message, text)):
            return self._done(user, False, "output", problems=[problem or "blocked by NeMo"])
        return self._done(user, True, "answer", text)

    def run_plan(self, user, raw_config, raw_requests):
        """Execute model tool requests under a validated config, including its call budget."""
        checked = self.validate_config(user, raw_config)
        if not checked["ok"]:
            return [checked]
        cfg = checked["data"]
        return [self.call_tool(user, r, cfg) if i < cfg.max_tool_calls
                else self._done(user, False, "budget", problems=["max_tool_calls exceeded"])
                for i, r in enumerate(raw_requests)]
