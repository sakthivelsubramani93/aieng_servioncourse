"""Approximate per-1M-token prices (USD) for LOCAL cost estimates.

Langfuse computes its own cost from its model-price table; this table lets us
attach an estimate to every stage and cross-check the dashboard.
Prices change - verify against your provider's pricing page before relying on them.
"""
from __future__ import annotations

# (input_per_1M, output_per_1M)
PRICE_PER_1M: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gemini-2.5-flash": (0.30, 2.50),
    "gemini-2.0-flash": (0.10, 0.40),
}


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Estimated USD cost; 0.0 if the model is not in the table."""
    key = None
    for name in sorted(PRICE_PER_1M, key=len, reverse=True):  # longest prefix wins
        if model.startswith(name):
            key = name
            break
    if key is None:
        return 0.0
    in_p, out_p = PRICE_PER_1M[key]
    return round((input_tokens * in_p + output_tokens * out_p) / 1_000_000, 8)
