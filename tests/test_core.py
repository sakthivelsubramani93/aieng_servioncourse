"""Offline tests - no API keys, network or Langfuse required."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fde_obs.metrics import extract_usage, merge_dicts, summarize  # noqa: E402
from fde_obs.pricing import estimate_cost  # noqa: E402
from fde_obs.tools import retrieve_with_retry  # noqa: E402

Q = "rag retrieval vector search for support documents"
FAST = dict(max_retries=1, timeout_s=0.2, backoff_s=0.01)


def test_cost_estimate_known_and_unknown():
    assert estimate_cost("gpt-4o-mini", 1_000_000, 1_000_000) == 0.75
    assert estimate_cost("some-unknown-model", 100, 100) == 0.0


def test_merge_and_usage_extract():
    assert merge_dicts({"a": 1}, {"b": 2}) == {"a": 1, "b": 2}

    class Msg:
        usage_metadata = {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}

    assert extract_usage(Msg())["total_tokens"] == 15
    assert extract_usage(object())["total_tokens"] == 0


def test_summarize_finds_bottleneck():
    s = summarize({"a": 1.0, "b": 3.0}, {"a": {"input_tokens": 5, "output_tokens": 5, "total_tokens": 10, "estimated_cost_usd": 0.1}})
    assert s["bottleneck_stage"] == "b" and s["total_tokens"] == 10 and s["stage_time_share_pct"]["b"] == 75.0


def test_retrieval_happy():
    r = retrieve_with_retry(Q, fail_mode="none", **FAST)
    assert r["status"] == "ok" and r["docs"] and r["attempts"] == 1


def test_retrieval_flaky_recovers_on_retry():
    r = retrieve_with_retry(Q, fail_mode="flaky", **FAST)
    assert r["status"] == "ok" and r["attempts"] == 2


def test_retrieval_tool_error_degrades_gracefully():
    r = retrieve_with_retry(Q, fail_mode="tool_error", **FAST)
    assert r["status"] == "degraded" and "ToolExecutionError" in r["error"] and r["docs"] == []


def test_retrieval_timeout_degrades_gracefully():
    r = retrieve_with_retry(Q, fail_mode="timeout", **FAST)
    assert r["status"] == "degraded" and "ToolTimeoutError" in r["error"]
