"""Langfuse setup + safe helpers.

Everything here degrades gracefully: if Langfuse is not installed or keys are
missing, the workflow still runs (just untraced).
"""
from __future__ import annotations

import logging
import os
from typing import Any, Optional

logger = logging.getLogger("fde_obs.tracing")

try:  # Langfuse Python SDK v3 (OpenTelemetry based)
    from langfuse import get_client, observe

    LANGFUSE_INSTALLED = True
except Exception:  # pragma: no cover
    LANGFUSE_INSTALLED = False
    get_client = None  # type: ignore

    def observe(*args, **kwargs):  # no-op shim so decorated code still runs
        if len(args) == 1 and callable(args[0]) and not kwargs:
            return args[0]

        def decorator(fn):
            return fn

        return decorator


def keys_present() -> bool:
    return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))


def tracing_enabled() -> bool:
    flag = os.getenv("LANGFUSE_TRACING_ENABLED", "true").lower() != "false"
    return LANGFUSE_INSTALLED and keys_present() and flag


# Step 1 - Langfuse setup ----------------------------------------------------
def init_langfuse(verify: bool = True):
    """Create the Langfuse client (reads LANGFUSE_* env vars) and verify credentials."""
    if not tracing_enabled():
        logger.warning("Langfuse tracing disabled (package missing or keys not set).")
        return None
    client = get_client()
    if verify:
        try:
            if not client.auth_check():
                logger.warning("Langfuse auth_check failed - check keys / LANGFUSE_HOST.")
                return None
        except Exception as exc:  # network etc.
            logger.warning("Langfuse auth_check error: %s", exc)
            return None
    return client


def get_callback_handler():
    """LangChain/LangGraph callback handler that turns every node + LLM call into spans."""
    if not tracing_enabled():
        return None
    from langfuse.langchain import CallbackHandler

    return CallbackHandler()


def flush() -> None:
    if tracing_enabled():
        try:
            get_client().flush()
        except Exception as exc:  # pragma: no cover
            logger.warning("Langfuse flush failed: %s", exc)


# Safe wrappers around the current trace / span ------------------------------
def _call(method: str, **kwargs) -> Any:
    if not tracing_enabled():
        return None
    try:
        return getattr(get_client(), method)(**kwargs)
    except Exception as exc:  # never let observability break the app
        logger.debug("Langfuse %s failed: %s", method, exc)
        return None


def update_trace(**kwargs) -> None:
    _call("update_current_trace", **kwargs)


def update_span(**kwargs) -> None:
    _call("update_current_span", **kwargs)


def mark_span(level: str, message: str, **metadata) -> None:
    """level: DEBUG | DEFAULT | WARNING | ERROR"""
    update_span(level=level, status_message=message, metadata=metadata or None)


def score_trace(name: str, value: float, comment: Optional[str] = None) -> None:
    _call("score_current_trace", name=name, value=float(value), comment=comment)


def current_trace_id() -> Optional[str]:
    return _call("get_current_trace_id")


def trace_url(trace_id: Optional[str]) -> Optional[str]:
    if not trace_id:
        return None
    return _call("get_trace_url", trace_id=trace_id)
