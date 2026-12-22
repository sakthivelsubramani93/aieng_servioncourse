"""Steps 2/3 - retrieval quality (deterministic counterpart of Ragas context recall/precision)."""
import pytest

from fde_eval.kb import load_golden
from fde_eval.metrics import retrieval_metrics

ANSWERABLE = [g["id"] for g in load_golden() if g["answerable"]]


@pytest.mark.parametrize("qid", ANSWERABLE)
def test_reference_document_is_retrieved(qid, golden, pipeline):
    g = next(x for x in golden if x["id"] == qid)
    docs = [c.doc_id for c in pipeline.retrieve(g["question"])]
    assert set(g["reference_doc_ids"]) & set(docs), f"{qid}: expected {g['reference_doc_ids']} in {docs}"


@pytest.mark.parametrize("qid", ANSWERABLE)
def test_retrieved_context_contains_key_facts(qid, golden, pipeline):
    from fde_eval.metrics import fact_coverage
    g = next(x for x in golden if x["id"] == qid)
    ctx = " ".join(c.text for c in pipeline.retrieve(g["question"]))
    assert fact_coverage(ctx, g["key_facts"]) == 1.0


def test_aggregate_retrieval_thresholds(baseline_eval, thresholds):
    a = baseline_eval["aggregate"]
    for m in ("retrieval_hit_rate", "retrieval_mrr", "context_fact_recall"):
        assert a[m] >= thresholds[m], f"{m}={a[m]} < {thresholds[m]}"


def test_retrieval_is_deterministic(pipeline):
    q = "What is the refund window for monthly plans?"
    assert [c.chunk_id for c in pipeline.retrieve(q)] == [c.chunk_id for c in pipeline.retrieve(q)]


# --- metric sanity checks (evaluate the evaluator) ---
def test_metric_perfect_and_miss():
    assert retrieval_metrics(["d01"], ["d01"]) == {"hit": 1.0, "recall": 1.0, "precision": 1.0, "mrr": 1.0}
    assert retrieval_metrics(["d02", "d03"], ["d01"])["hit"] == 0.0


def test_metric_partial_and_rank():
    m = retrieval_metrics(["d09", "d01", "d02"], ["d01", "d02", "d05"])
    assert m["mrr"] == 0.5 and round(m["recall"], 2) == 0.67 and round(m["precision"], 2) == 0.67
