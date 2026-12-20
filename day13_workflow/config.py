"""Tunable settings for the workflow (kept in one place so they are easy to explain and change)."""

DEFAULT_MAX_ATTEMPTS = 3   # how many drafts we allow before falling back
DEFAULT_TOP_K = 2          # documents retrieved on the first attempt (small on purpose, to show refinement)
TOP_K_STEP = 2             # extra documents requested on every retry
MIN_COVERAGE = 1.0         # share of required topics the draft must mention (1.0 = all of them)
MIN_WORDS = 15             # minimum draft length
MIN_DOC_SCORE = 1.0        # best retrieved document must score at least this to count as relevant
