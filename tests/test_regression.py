"""Step 7 - regression testing against the stored baseline + meta-tests of the detector itself."""
import copy

import pytest

from fde_eval.evaluation import evaluate_config
from fde_eval.pipeline import CONFIGS
from fde_eval.regression import compare, load_baseline


def test_baseline_meets_quality_gates(baseline_eval, thresholds):
    a = baseline_eval["aggregate"]
    failures = {m: (a[m], t) for m, t in thresholds.items() if not m.startswith("_") and a[m] < t}
    assert not failures, f"below threshold: {failures}"


def test_current_pipeline_matches_stored_baseline(baseline_eval):
    """THE regression test: any code/prompt/retrieval change that moves results shows up here."""
    result = compare(load_baseline(), baseline_eval)
    assert result["verdict"] == "PASS", result


def test_baseline_is_reproducible(baseline_eval):
    assert baseline_eval["aggregate"] == load_baseline()["aggregate"]


@pytest.mark.parametrize("name", ["tiny_chunks_top1", "terse_prompt"])
def test_detector_flags_known_bad_changes(name, kb, golden):
    cmp = compare(load_baseline(), evaluate_config(CONFIGS[name], kb, golden))
    assert cmp["verdict"] == "FAIL" and cmp["regressed_metrics"] and cmp["newly_failed"]


def test_detector_accepts_neutral_change(kb, golden):
    cmp = compare(load_baseline(), evaluate_config(CONFIGS["wider_retrieval"], kb, golden))
    assert cmp["verdict"] == "PASS", cmp


def test_tolerance_boundary_is_five_points():
    base = load_baseline()
    for drop, expect in [(0.04, "ok"), (0.06, "REGRESSION")]:
        cand = copy.deepcopy(base)
        cand["aggregate"]["groundedness"] = round(base["aggregate"]["groundedness"] - drop, 4)
        status = next(m["status"] for m in compare(base, cand)["metrics"] if m["metric"] == "groundedness")
        assert status == expect


def test_per_question_regression_is_detected_even_if_averages_hold():
    base = load_baseline()
    cand = copy.deepcopy(base)
    flipped = next(q for q in cand["questions"] if q["passed"])
    flipped["passed"] = False
    assert compare(base, cand)["newly_failed"] == [flipped["id"]]
