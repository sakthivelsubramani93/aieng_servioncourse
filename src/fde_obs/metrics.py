"""Latency / token / cost aggregation (Steps 4 and 5)."""
from __future__ import annotations

from typing import Any


def merge_dicts(a: dict | None, b: dict | None) -> dict:
    out = dict(a or {})
    out.update(b or {})
    return out


def extract_usage(message: Any) -> dict:
    """Token usage from a LangChain AIMessage (`usage_metadata`)."""
    usage = getattr(message, "usage_metadata", None) or {}
    inp = int(usage.get("input_tokens", 0) or 0)
    out = int(usage.get("output_tokens", 0) or 0)
    return {
        "input_tokens": inp,
        "output_tokens": out,
        "total_tokens": int(usage.get("total_tokens", inp + out) or (inp + out)),
    }


def summarize(timings: dict, usage: dict) -> dict:
    """Roll stage-level telemetry up to run-level numbers."""
    bottleneck = max(timings, key=timings.get) if timings else None
    total_time = round(sum(timings.values()), 3)
    share = {k: round(100 * v / total_time, 1) for k, v in timings.items()} if total_time else {}
    return {
        "stage_timings": {k: round(v, 3) for k, v in timings.items()},
        "stage_time_share_pct": share,
        "bottleneck_stage": bottleneck,
        "total_input_tokens": sum(u.get("input_tokens", 0) for u in usage.values()),
        "total_output_tokens": sum(u.get("output_tokens", 0) for u in usage.values()),
        "total_tokens": sum(u.get("total_tokens", 0) for u in usage.values()),
        "total_cost_usd": round(sum(u.get("estimated_cost_usd", 0.0) for u in usage.values()), 8),
    }
