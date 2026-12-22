"""Baseline storage + comparison (Step 7)."""
from __future__ import annotations

import json
from pathlib import Path

from . import BASELINE_DIR

# metric -> higher is better
TRACKED = ["retrieval_hit_rate", "retrieval_recall", "retrieval_mrr", "context_fact_recall",
           "answer_fact_coverage", "groundedness", "abstention_accuracy", "overall_pass_rate"]
MAX_DROP = 0.05  # same rule as the company release gate: >5 percentage points blocks the release


def save_baseline(result: dict, path: Path | None = None) -> Path:
    path = path or BASELINE_DIR / "baseline.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2))
    return path


def load_baseline(path: Path | None = None) -> dict:
    return json.loads((path or BASELINE_DIR / "baseline.json").read_text())


def compare(baseline: dict, candidate: dict, max_drop: float = MAX_DROP) -> dict:
    metrics = []
    for m in TRACKED:
        b, c = baseline["aggregate"][m], candidate["aggregate"][m]
        delta = round(c - b, 4)
        status = "REGRESSION" if delta < -max_drop else "improved" if delta > max_drop else "ok"
        metrics.append({"metric": m, "baseline": b, "candidate": c, "delta": delta, "status": status})
    bq = {q["id"]: q for q in baseline["questions"]}
    newly_failed = [q["id"] for q in candidate["questions"] if bq[q["id"]]["passed"] and not q["passed"]]
    fixed = [q["id"] for q in candidate["questions"] if not bq[q["id"]]["passed"] and q["passed"]]
    regressed = [m["metric"] for m in metrics if m["status"] == "REGRESSION"]
    return {"baseline_config": baseline["config"]["name"], "candidate_config": candidate["config"]["name"],
            "metrics": metrics, "regressed_metrics": regressed, "newly_failed": newly_failed, "newly_passing": fixed,
            "verdict": "FAIL" if regressed or newly_failed else "PASS"}
