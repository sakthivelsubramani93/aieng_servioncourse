"""LLM adapters: MockLLM (offline), FlakyLLM (fails on purpose), OpenAILLM (optional)."""
import json
import os
import re
from typing import List

from day14_hitl.config import STRATEGY_NAMES
from day14_hitl.recommendations import RecommendationError


class TransientLLMError(RuntimeError):
    """Simulates a provider timeout / rate limit."""


# ----------------------------------------------------------------------------- mock content
_PHASES = [
    ("R1", "Architecture & scope"),
    ("R2", "Data & retrieval layer"),
    ("R3", "Core implementation"),
    ("R4", "Testing & evaluation"),
    ("R5", "Deployment & rollout"),
]

_STACKS = [
    {  # 0 - managed cloud
        "details": [
            "Serverless API on a managed container service in front of a hosted LLM, orchestrated as a LangGraph workflow.",
            "Managed vector database and object storage with a nightly ingestion job for new documents.",
            "Implement each step as a typed LangGraph node; call the hosted model through one thin adapter.",
            "Golden-question test set plus unit tests for every node and router.",
            "CI/CD to a managed platform with one-click rollback and separate staging and production projects.",
        ],
        "days": [2, 3, 6, 3, 2],
        "risk": ["low", "low", "medium", "low", "low"],
    },
    {  # 1 - open source
        "details": [
            "Self-hosted FastAPI service with an open-weights model served locally, orchestrated with LangGraph.",
            "Self-hosted Postgres with pgvector plus a scheduled ingestion script; no vendor lock-in.",
            "Implement each step as a typed LangGraph node; wrap the local model server behind one adapter.",
            "Offline evaluation set, unit tests per node and load tests on the model server.",
            "Docker Compose on your own servers with health checks, backups and a documented rollback.",
        ],
        "days": [3, 4, 8, 4, 4],
        "risk": ["low", "medium", "medium", "low", "medium"],
    },
    {  # 2 - hybrid
        "details": [
            "Start with a thin vertical slice: one workflow, one data source, hosted model behind an adapter.",
            "Begin with a single document collection in a managed index; add sources one at a time.",
            "Ship the human-approval path first, then add automation step by step behind feature flags.",
            "Pilot with a small user group; review failures weekly and grow the evaluation set from them.",
            "Gradual rollout (10% -> 50% -> 100%) with a kill switch and a migration plan to self-hosting if needed.",
        ],
        "days": [2, 3, 5, 3, 3],
        "risk": ["low", "low", "low", "low", "medium"],
    },
]

_THEMES = {
    "security": (("secur", "auth", "privacy", "pii", "complian", "access"), "Security & access control",
                 "Add role-based access, secrets management, PII filtering and an audit log of every AI action.", 3, "medium"),
    "monitoring": (("monitor", "observab", "logging", "alert", "dashboard"), "Observability & alerting",
                   "Add structured logs, a trace per graph run, latency/error dashboards and alerts on failure rates.", 2, "low"),
    "cost": (("cost", "cheap", "budget", "expens", "afford"), "Cost controls",
             "Cache repeated calls, set per-request token budgets, route easy tasks to a smaller model and track spend.", 2, "low"),
    "scale": (("scal", "traffic", "load", "throughput"), "Scalability plan",
              "Load-test, add autoscaling and queue-based processing for heavy tasks, and define SLOs.", 3, "medium"),
    "testing": (("test", "quality", "accuracy", "evaluat"), "Extended evaluation suite",
                "Grow the evaluation set, add regression tests to CI and track answer quality over time.", 3, "low"),
}


def _themes_in(text: str) -> List[str]:
    t = text.lower()
    return [name for name, (kws, *_rest) in _THEMES.items() if any(k in t for k in kws)]


class MockLLM:
    """Deterministic recommendation generator. No API key needed."""

    name = "mock-llm"

    def generate_recommendations(self, requirements: str, strategy_index: int, feedback: str, previous: List[dict]) -> List[dict]:
        stack = _STACKS[strategy_index % len(_STACKS)]
        recs = [
            {"id": rid, "title": title, "details": stack["details"][i], "effort_days": stack["days"][i], "risk": stack["risk"][i]}
            for i, (rid, title) in enumerate(_PHASES)
        ]
        # keep extras that earlier reviews asked for, then apply the new feedback
        extras = {r["id"]: r for r in previous if r["id"].startswith("X-")}
        for theme in _themes_in(feedback) + _themes_in(requirements):
            _, title, details, days, risk = _THEMES[theme]
            extras.setdefault(f"X-{theme}", {"id": f"X-{theme}", "title": title, "details": details, "effort_days": days, "risk": risk})
        if feedback and not _themes_in(feedback):
            extras["X-feedback"] = {
                "id": "X-feedback", "title": "Address review feedback",
                "details": f"Reviewer asked: \"{feedback.rstrip('.')}\". Add a task to the plan that resolves this explicitly.",
                "effort_days": 2, "risk": "low",
            }
        return recs + list(extras.values())


class FlakyLLM:
    """Wraps another LLM and raises TransientLLMError for the first `fail_times` calls."""

    def __init__(self, inner, fail_times: int):
        self.inner, self.fail_times, self.calls = inner, fail_times, 0
        self.name = f"flaky({inner.name}, fail_times={fail_times})"

    def generate_recommendations(self, *args, **kwargs):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise TransientLLMError(f"simulated provider timeout (call {self.calls})")
        return self.inner.generate_recommendations(*args, **kwargs)


class OpenAILLM:
    """Real generator via the OpenAI chat API (pip install openai). Output must be a JSON array."""

    def __init__(self, model: str = "", api_key: str = ""):
        from openai import OpenAI  # lazy import: the offline path needs no extra package

        self.client = OpenAI(api_key=api_key or os.environ["OPENAI_API_KEY"])
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.name = f"openai:{self.model}"

    def generate_recommendations(self, requirements: str, strategy_index: int, feedback: str, previous: List[dict]) -> List[dict]:
        approach = STRATEGY_NAMES[strategy_index % len(STRATEGY_NAMES)]
        system = (
            "You are a solutions architect. Reply with ONLY a JSON array of 4-8 implementation recommendations. "
            'Each item: {"id": "R1", "title": str, "details": str, "effort_days": int, "risk": "low|medium|high"}.'
        )
        user = f"Requirements: {requirements}\nApproach to follow: {approach}"
        if previous:
            user += f"\nPrevious proposal titles: {[r['title'] for r in previous]}"
        if feedback:
            user += f"\nA human reviewer gave this feedback - address it: {feedback}"
        response = self.client.chat.completions.create(
            model=self.model, temperature=0.3,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        text = (response.choices[0].message.content or "").strip()
        text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise RecommendationError(f"model did not return valid JSON ({exc})") from exc


def get_llm():
    """OpenAI when a key is available, otherwise the offline mock."""
    if os.getenv("OPENAI_API_KEY"):
        try:
            return OpenAILLM()
        except Exception as exc:
            print(f"[llm] OpenAI unavailable ({exc}); using MockLLM instead.")
    return MockLLM()
