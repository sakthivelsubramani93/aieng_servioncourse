"""Step 2 - Ragas LLM-judged metrics (skipped automatically without ragas + API key)."""
from fde_eval.pipeline import CONFIGS
from helpers import needs_ragas


@needs_ragas
def test_ragas_metrics_meet_release_gate(tmp_path):
    from fde_eval.ragas_eval import run_ragas
    out = run_ragas(CONFIGS["baseline"], limit=8, out=tmp_path / "ragas.json")
    agg = out["aggregate"]
    faith = next(v for k, v in agg.items() if "faith" in k)
    recall = next(v for k, v in agg.items() if "recall" in k)
    assert faith >= 0.85 and recall >= 0.80, agg  # the company's own release gate (doc d08)
