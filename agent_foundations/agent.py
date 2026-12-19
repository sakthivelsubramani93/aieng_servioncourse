"""A single AI agent, built from scratch (no framework).

The loop:   plan -> [ think -> choose ONE action -> run tool -> observe -> evaluate ] x N -> final_answer

- The model replies with one JSON object per turn: {"thought", "action", "args"}.
  The action is a tool name or "final_answer". We validate it (Pydantic) and repair-retry on failure.
- State (goal, plan, every step, seen citations, token use...) lives in AgentState and is returned for inspection.
- Guardrails: max steps, repeated-call detection, tool errors as observations, citation check on the final answer.
"""
from __future__ import annotations

import json
import logging
import re
import time
from collections import Counter
from dataclasses import dataclass, field

from pydantic import ValidationError

from .json_utils import extract_json
from .schemas import AgentStep, Plan
from .tokens import truncate_to_tokens
from .tools import ToolRegistry

log = logging.getLogger("agent_foundations")
CITE_RE = re.compile(r"\[([A-Za-z0-9_.\-]+\.md#[a-z0-9\-]+)\]")
FINAL = "final_answer"

SYSTEM_PROMPT = """You are a solutions-support agent for Zentrix Cloud (a fictional API platform).
You help users match their needs to the product using ONLY the documentation tools below.

You work in a loop. On EVERY turn reply with ONE JSON object and nothing else:
{{"thought": "<brief reasoning>", "action": "<tool name or final_answer>", "args": {{...}}}}

Tools:
{tools}
- final_answer: deliver the result. args: {{"answer": <string>, "sources": [<"file.md#section">, ...]}}

Rules:
1. If the user describes needs or constraints (volume, budget, region, SLA, features, team size), call parse_requirements first. For simple factual questions, skip it.
2. State product facts only after search_documents (or read_document) returned them. One search per topic. Never answer product facts from memory.
3. If sources conflict, prefer the most recently updated one and say that it changed.
4. Use calculate for ANY arithmetic. Do not do math in your head.
5. Never repeat a call with the same arguments. Stop as soon as you can answer.
6. The final answer must be concise, address each requirement (met / not met / unknown), and cite sources like [03_rate_limits.md#limits-per-plan]. If the documentation does not cover something, say so plainly. Do not guess.
{plan}{history}"""


# --------------------------------------------------------------------------- state
@dataclass
class StepRecord:
    n: int
    thought: str
    action: str
    args: dict
    observation: str
    ok: bool = True
    latency_s: float = 0.0


@dataclass
class AgentState:
    goal: str
    plan: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    seen_cites: set = field(default_factory=set)
    read_files: set = field(default_factory=set)
    tools_used: Counter = field(default_factory=Counter)
    status: str = "running"            # running | finished | max_steps | error
    answer: str = ""
    sources: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_s: float = 0.0

    def to_dict(self) -> dict:
        return {"goal": self.goal, "plan": self.plan, "status": self.status, "answer": self.answer,
                "sources": self.sources, "warnings": self.warnings,
                "tools_used": dict(self.tools_used), "llm_calls": self.llm_calls,
                "prompt_tokens": self.prompt_tokens, "completion_tokens": self.completion_tokens,
                "latency_s": round(self.latency_s, 2),
                "steps": [{"n": s.n, "thought": s.thought, "action": s.action, "args": s.args,
                           "ok": s.ok, "observation": s.observation} for s in self.steps]}

    def pretty(self, obs_chars: int = 260) -> str:
        out = [f"GOAL: {self.goal}"]
        if self.plan:
            out.append("PLAN:\n" + "\n".join(f"  {i}. {p}" for i, p in enumerate(self.plan, 1)))
        for s in self.steps:
            obs = " ".join(s.observation.split())
            obs = obs if len(obs) <= obs_chars else obs[:obs_chars] + " ..."
            out.append(f"\nSTEP {s.n} [{s.action}] {json.dumps(s.args, ensure_ascii=False)[:200]}"
                       f"\n  thought: {s.thought}\n  observation: {obs}" + ("" if s.ok else "  (not executed / failed)"))
        out.append(f"\nSTATUS: {self.status}\nANSWER: {self.answer}")
        if self.sources:
            out.append("SOURCES: " + ", ".join(self.sources))
        for w in self.warnings:
            out.append(f"WARNING: {w}")
        out.append(f"\nstats: tools={dict(self.tools_used)} | llm_calls={self.llm_calls} | "
                   f"tokens in/out={self.prompt_tokens}/{self.completion_tokens} | {self.latency_s:.1f}s")
        return "\n".join(out)


# --------------------------------------------------------------------------- agent
class Agent:
    def __init__(self, llm, tools: ToolRegistry, *, max_steps: int = 6, plan: bool = True,
                 max_repairs: int = 2, max_observation_tokens: int = 500, max_history_turns: int = 4,
                 max_final_rejections: int = 1):
        self.llm, self.tools = llm, tools
        self.max_steps, self.use_plan = max_steps, plan
        self.max_repairs = max_repairs
        self.max_observation_tokens = max_observation_tokens
        self.max_history_turns = max_history_turns
        self.max_final_rejections = max_final_rejections
        self.history: list[tuple[str, str]] = []        # (user goal, final answer) across turns

    # ---- public ---------------------------------------------------------
    def run(self, goal: str) -> AgentState:
        t0 = time.perf_counter()
        state = AgentState(goal=goal)
        if self.use_plan:
            state.plan = self._make_plan(goal, state)
        messages = [{"role": "system", "content": self._system_prompt(state.plan)},
                    {"role": "user", "content": goal}]
        seen_calls: set[str] = set()
        rejections = 0

        for n in range(1, self.max_steps + 1):
            last = n == self.max_steps
            allowed = [FINAL] if last else self.tools.names() + [FINAL]
            if last and n > 1:
                messages.append({"role": "user", "content":
                                 "Step limit reached. Reply NOW with final_answer using only what you have gathered."})
            t_step = time.perf_counter()
            got = self._next_action(messages, allowed, state)
            if got is None:
                state.status = "error"
                state.warnings.append("The model never produced a valid action.")
                break
            step, raw = got
            messages.append({"role": "assistant", "content": raw})

            # ---- final answer (with evaluation) ----
            if step.action == FINAL:
                answer, sources, problem = self._check_final(state, step.args)
                if problem and rejections < self.max_final_rejections and not last:
                    rejections += 1
                    state.steps.append(StepRecord(n, step.thought, FINAL, step.args, f"REJECTED: {problem}",
                                                  ok=False, latency_s=time.perf_counter() - t_step))
                    messages.append({"role": "user", "content": f"Your final_answer was rejected: {problem}"})
                    continue
                if problem:
                    state.warnings.append(problem)
                    sources = [s for s in sources if self._cite_ok(state, s)]
                state.steps.append(StepRecord(n, step.thought, FINAL, step.args, "(final answer)",
                                              latency_s=time.perf_counter() - t_step))
                state.answer, state.sources, state.status = answer or "(empty answer)", sources, "finished"
                break

            # ---- tool call ----
            key = step.action + json.dumps({k: v for k, v in step.args.items() if v not in (None, "")},
                                           sort_keys=True, default=str)
            if key in seen_calls:
                obs, ok = ("You already made this exact call and the result has not changed. "
                           "Use the earlier observation, change the query, or give final_answer."), False
            else:
                seen_calls.add(key)
                obs = self.tools.call(step.action, step.args)
                ok = not obs.startswith("ERROR")
                state.tools_used[step.action] += 1
                self._record_evidence(state, step.action, step.args, obs)
            obs = truncate_to_tokens(obs, self.max_observation_tokens)
            state.steps.append(StepRecord(n, step.thought, step.action, step.args, obs, ok,
                                          time.perf_counter() - t_step))
            messages.append({"role": "user", "content": f"Observation from {step.action}:\n{obs}"})

        if state.status == "running":
            state.status = "max_steps"
            state.answer = "I could not complete the task within the step limit."
        state.latency_s = time.perf_counter() - t0
        if state.status == "finished":
            self.history.append((goal, state.answer))
            self.history = self.history[-self.max_history_turns:]
        return state

    def reset(self):
        self.history = []

    # ---- internals ------------------------------------------------------
    def _system_prompt(self, plan: list) -> str:
        plan_txt = ("\nInitial plan (adapt it if observations change things):\n"
                    + "\n".join(f"{i}. {p}" for i, p in enumerate(plan, 1)) + "\n") if plan else ""
        hist_txt = ("\nConversation so far (most recent last):\n"
                    + "\n".join(f"User: {u}\nAssistant: {a}" for u, a in self.history) + "\n") if self.history else ""
        return SYSTEM_PROMPT.format(tools=self.tools.describe(), plan=plan_txt, history=hist_txt)

    def _action_schema(self, actions: list[str]) -> dict:
        args = {**self.tools.all_params(), "answer": {"type": "string"},
                "sources": {"type": "array", "items": {"type": "string"}}}
        return {"type": "object", "required": ["thought", "action", "args"],
                "properties": {"thought": {"type": "string"},
                               "action": {"type": "string", "enum": actions},
                               "args": {"type": "object", "properties": args}}}

    def _make_plan(self, goal: str, state: AgentState) -> list[str]:
        """Planning: decompose the goal into a few steps BEFORE acting. Failure is non-fatal."""
        schema = Plan.model_json_schema()
        msgs = [{"role": "system", "content": (
                    "You plan for a support agent that has these tools:\n" + self.tools.describe() +
                    "\nWrite a short plan (2-5 steps) to handle the user's request. Each step is one short sentence "
                    'that names the tool to use when relevant. Reply with JSON only: {"steps": ["..."]}')},
                {"role": "user", "content": goal}]
        try:
            res = self.llm.chat(msgs, schema=schema, temperature=0.0, max_tokens=300)
            state.llm_calls += 1
            state.prompt_tokens += res.prompt_tokens
            state.completion_tokens += res.completion_tokens
            return Plan.model_validate(extract_json(res.text)).steps
        except Exception as e:
            log.warning("planning skipped: %s", e)
            state.warnings.append(f"Planning skipped ({type(e).__name__})")
            return []

    def _next_action(self, messages: list, allowed: list[str], state: AgentState):
        schema = self._action_schema(allowed)
        for _ in range(self.max_repairs + 1):
            res = self.llm.chat(messages, schema=schema, temperature=0.0, max_tokens=700)
            state.llm_calls += 1
            state.prompt_tokens += res.prompt_tokens
            state.completion_tokens += res.completion_tokens
            try:
                step = AgentStep.model_validate(extract_json(res.text))
            except (ValueError, ValidationError) as e:
                messages += [{"role": "assistant", "content": res.text[:1500]},
                             {"role": "user", "content": "Invalid reply: " + str(e)[:300] +
                              '\nReply with ONE JSON object: {"thought", "action", "args"}.'}]
                continue
            if step.action not in allowed:
                messages += [{"role": "assistant", "content": res.text[:1500]},
                             {"role": "user", "content": f"Unknown action '{step.action}'. Choose one of: {', '.join(allowed)}."}]
                continue
            return step, res.text
        return None

    @staticmethod
    def _record_evidence(state: AgentState, action: str, args: dict, obs: str):
        if action == "read_document" and not obs.startswith("ERROR"):
            state.read_files.add(str(args.get("name", "")).split("/")[-1])
        state.seen_cites.update(CITE_RE.findall(obs))

    @staticmethod
    def _cite_ok(state: AgentState, cite: str) -> bool:
        return cite in state.seen_cites or cite.split("#")[0] in state.read_files

    def _check_final(self, state: AgentState, args: dict):
        """Evaluate the draft answer: non-empty, and every cited source was actually retrieved."""
        answer = str(args.get("answer", "")).strip()
        if not answer:
            return "", [], "final_answer needs a non-empty 'answer' string."
        raw_sources = args.get("sources") or []
        if not isinstance(raw_sources, list):
            raw_sources = [raw_sources]
        sources = []
        for s in [str(x).strip().strip("[]") for x in raw_sources] + CITE_RE.findall(answer):
            if s and s not in sources:
                sources.append(s)
        unknown = [s for s in sources if not self._cite_ok(state, s)]
        if unknown:
            return answer, sources, ("these sources were never retrieved: " + ", ".join(unknown) +
                                     ". Cite only sources returned by search_documents/read_document, or search for them first.")
        return answer, sources, None
