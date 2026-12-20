"""Tunable settings, kept in one place."""

DEFAULT_MAX_ERROR_RETRIES = 2   # extra generation attempts after a failure (so up to 3 tries per generation)
DEFAULT_MAX_REVIEW_ROUNDS = 3   # reject / request-changes rounds allowed before the review is closed
MAX_INVALID_INPUTS = 3          # unusable human replies tolerated before giving up
MIN_RECOMMENDATIONS = 3         # a recommendation set smaller than this is treated as a failed generation

# Alternative approaches. A *rejection* moves to the next one; "request changes" keeps the current one.
STRATEGY_NAMES = [
    "Managed cloud services",
    "Open-source self-hosted stack",
    "Hybrid, incremental rollout",
]
