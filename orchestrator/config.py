from dataclasses import dataclass

@dataclass(frozen=True)
class Limits:
    max_steps: int = 14            # hard cap on supervisor decisions (whole run)
    max_retrieval_rounds: int = 2  # bounded refine loop: retrieve -> design -> review -> retrieve
    max_design_revisions: int = 2
    node_timeout_s: float = 5.0    # per-node wall-clock limit
    total_timeout_s: float = 30.0  # whole-run deadline
    retries: int = 2               # extra attempts for a failing node (so 3 tries total)
    backoff_s: float = 0.05
    top_k: int = 3
    min_score: float = 3.5         # evidence below this BM25 score is treated as irrelevant
