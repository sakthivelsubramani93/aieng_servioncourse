"""Tools the agent can call, plus the registry that describes and runs them.

Every tool takes simple arguments and returns TEXT (the observation the model reads next).
Errors are returned as text starting with 'ERROR:' so the model can recover instead of crashing the loop.
"""
from __future__ import annotations

import ast
import json
import logging
import operator as op
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from pydantic import ValidationError

from .json_utils import extract_json
from .retriever import HybridRetriever
from .schemas import ParsedRequirements, Requirement

log = logging.getLogger("agent_foundations")

# --------------------------------------------------------------------------- registry
@dataclass
class Tool:
    name: str
    description: str
    params: dict          # JSON-schema "properties" for the arguments
    required: list
    fn: Callable[..., str]


class ToolRegistry:
    def __init__(self, tools: list[Tool] | None = None):
        self._tools: dict[str, Tool] = {}
        for t in tools or []:
            self.register(t)

    def register(self, tool: Tool):
        self._tools[tool.name] = tool

    def names(self) -> list[str]:
        return list(self._tools)

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def all_params(self) -> dict:
        merged: dict = {}
        for t in self._tools.values():
            merged.update(t.params)
        return merged

    def describe(self) -> str:
        lines = []
        for t in self._tools.values():
            args = ", ".join(f'"{k}": <{v.get("type", "any")}>' for k, v in t.params.items())
            lines.append(f"- {t.name}: {t.description} args: {{{args}}}")
        return "\n".join(lines)

    def call(self, name: str, args: dict) -> str:
        tool = self._tools.get(name)
        if tool is None:
            return f"ERROR: unknown tool '{name}'. Available: {', '.join(self.names())}"
        clean = {k: v for k, v in (args or {}).items() if k in tool.params and v not in (None, "")}
        missing = [r for r in tool.required if r not in clean]
        if missing:
            return f"ERROR: missing required argument(s): {', '.join(missing)}"
        try:
            return str(tool.fn(**clean))
        except Exception as e:                     # never let a tool crash the loop
            log.warning("tool %s failed: %s", name, e)
            return f"ERROR: {type(e).__name__}: {e}"


# --------------------------------------------------------------------------- calculator
_OPS = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.Mod: op.mod}


def safe_calculate(expression: str) -> str:
    """Arithmetic only (+ - * / %), parsed with ast. No eval, no names, no powers."""
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            return -ev(n.operand) if isinstance(n.op, ast.USub) else ev(n.operand)
        raise ValueError("unsupported expression")
    try:
        value = ev(ast.parse(expression.replace(",", "").replace("$", "").strip(), mode="eval"))
    except ZeroDivisionError:
        return "ERROR: division by zero"
    except Exception:
        return "ERROR: only basic arithmetic (+ - * / %) with numbers is supported"
    return str(round(value, 4) if isinstance(value, float) else value)


# --------------------------------------------------------------------------- requirement parsing
_REGIONS = {"us-east": r"\b(?:us-east|united states|us|usa|virginia)\b",
            "eu-west": r"\b(?:eu-west|eu|europe|european|gdpr|ireland)\b",
            "ap-south": r"\b(?:ap-south|india|mumbai|apac)\b"}
_UNIT_PER_DAY = {"day": 1, "daily": 1, "month": 1 / 30, "minute": 1440, "min": 1440, "hour": 24, "second": 86400}


def _num(s: str) -> float:
    s = s.lower().replace(",", "")
    mult = 1
    if s.endswith("k"):
        mult, s = 1_000, s[:-1]
    elif s.endswith("m"):
        mult, s = 1_000_000, s[:-1]
    return float(s) * mult


class RuleBasedParser:
    """Deterministic requirement extractor. Used as an offline parser and as a fallback
    when the LLM parser cannot produce valid output."""
    name = "rule-based"

    def parse(self, text: str) -> ParsedRequirements:
        t = " " + text.lower() + " "
        reqs: list[Requirement] = []

        def add(cat, desc, value=None, must=True):
            reqs.append(Requirement(id=f"R{len(reqs) + 1}", category=cat, description=desc,
                                    value=value, priority="must" if must else "should"))

        m = re.search(r"(\d[\d,.]*\s*[km]?)\s*(?:api\s*)?(?:requests?|calls?)\s*(?:per|/|a)\s*(day|daily|month|minute|min|hour|second)", t)
        if m:
            per_day = _num(m.group(1).replace(" ", "")) * _UNIT_PER_DAY[m.group(2)]
            add("volume", f"About {int(per_day):,} API requests per day", str(int(per_day)))

        m = re.search(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s*(?:per month|/\s*month|a month|monthly|/mo)?", t)
        if m:
            add("budget", f"Budget of ${m.group(1)} per month", m.group(1).replace(",", ""))

        for region, pattern in _REGIONS.items():
            if re.search(pattern, t):
                add("region", f"Data must be stored in {region}", region)
                break

        m = re.search(r"(\d{2}(?:\.\d+)?)\s*%\s*(?:uptime|sla|availability)", t) or \
            re.search(r"(?:uptime|sla)\s*(?:of)?\s*(\d{2}(?:\.\d+)?)\s*%?", t)
        if m:
            add("sla", f"Uptime SLA of at least {m.group(1)}%", m.group(1))

        m = re.search(r"(\d+)\s*(?:users?|seats?|developers?|engineers?|people)", t)
        if m:
            add("team", f"{m.group(1)} users/developers", m.group(1))

        if "webhook" in t:
            add("feature", "Webhook support")
        if "sso" in t:
            add("security", "Single sign-on (SSO)")
        if "soc 2" in t or "soc2" in t:
            add("security", "SOC 2 compliance")
        if "24/7" in t or "24x7" in t:
            add("support", "24/7 support")

        nice = any(w in t for w in ("nice to have", "optional", "ideally"))
        if nice:
            for r in reqs:
                r.priority = "nice"
        if not reqs:
            reqs.append(Requirement(id="R1", category="other", description=text.strip()[:200]))

        cats = {r.category for r in reqs}
        questions = []
        if "volume" not in cats:
            questions.append("Expected request volume is not stated")
        if "budget" not in cats:
            questions.append("Budget is not stated")
        return ParsedRequirements(summary=" ".join(text.split())[:300], requirements=reqs,
                                  open_questions=questions)


class LLMRequirementParser:
    """Structured extraction with an LLM: validate against the schema, retry with feedback,
    fall back to the rule-based parser if it keeps failing (Day 5 pattern)."""
    name = "llm"

    def __init__(self, llm, max_attempts: int = 3, fallback: RuleBasedParser | None = None):
        self.llm, self.max_attempts = llm, max_attempts
        self.fallback = fallback or RuleBasedParser()
        self.last_source = "llm"

    def parse(self, text: str) -> ParsedRequirements:
        schema = ParsedRequirements.model_json_schema()
        messages = [
            {"role": "system", "content": (
                "Extract the user's requirements as ONE JSON object matching this JSON Schema. "
                "JSON only. Use ids R1, R2, ... Never invent requirements the user did not state.\n"
                + json.dumps(schema))},
            {"role": "user", "content": text},
        ]
        for attempt in range(1, self.max_attempts + 1):
            raw = self.llm.chat(messages, schema=schema, temperature=0.0, max_tokens=700).text
            try:
                parsed = ParsedRequirements.model_validate(extract_json(raw))
                self.last_source = "llm"
                return parsed
            except (ValueError, ValidationError) as e:
                messages += [{"role": "assistant", "content": raw[:1500]},
                             {"role": "user", "content": f"Invalid: {str(e)[:400]}\nReturn corrected JSON only."}]
        log.warning("LLM requirement parsing failed; using rule-based fallback")
        self.last_source = "rule-based (fallback)"
        return self.fallback.parse(text)


# --------------------------------------------------------------------------- default toolset
def build_default_tools(retriever: HybridRetriever, parser, docs_dir: str | Path) -> ToolRegistry:
    docs_dir = Path(docs_dir)

    def parse_requirements(text: str) -> str:
        parsed = parser.parse(text)
        source = getattr(parser, "last_source", getattr(parser, "name", "parser"))
        return f"(parsed by {source})\n" + parsed.model_dump_json(indent=None)

    def search_documents(query: str, k: int = 3) -> str:
        k = max(1, min(int(k), 5))
        hits = [h for h in retriever.search(query, k=k) if h.is_relevant()]
        if not hits:
            return "No relevant documents found for this query."
        return "\n\n".join(f"[{h.chunk.cite}] (updated {h.chunk.updated})\n{h.chunk.text}" for h in hits)

    def read_document(name: str) -> str:
        path = docs_dir / Path(name).name           # Path(name).name blocks '../' traversal
        if not path.exists():
            return f"ERROR: no document named '{name}'. Files: {', '.join(p.name for p in sorted(docs_dir.glob('*.md')))}"
        return path.read_text(encoding="utf-8")

    return ToolRegistry([
        Tool("parse_requirements",
             "Turn a free-text description of needs (volume, budget, region, SLA, features, team size) into structured requirements.",
             {"text": {"type": "string"}}, ["text"], parse_requirements),
        Tool("search_documents",
             "Search the product documentation; returns passages tagged with [file#section] citations. One topic per query.",
             {"query": {"type": "string"}, "k": {"type": "integer"}}, ["query"], search_documents),
        Tool("read_document",
             "Read one whole documentation file by file name (e.g. 04_changelog.md) when a snippet is not enough.",
             {"name": {"type": "string"}}, ["name"], read_document),
        Tool("calculate", "Evaluate arithmetic (+ - * / %). Use for any numbers or costs.",
             {"expression": {"type": "string"}}, ["expression"], safe_calculate),
    ])
