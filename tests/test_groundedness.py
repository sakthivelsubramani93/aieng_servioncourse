"""Step 4 - groundedness / faithfulness checks, incl. negative controls and documented limits."""
import pytest

from fde_eval.generator import ABSTAIN_TEXT
from fde_eval.kb import load_golden
from fde_eval.metrics import groundedness

CTX = ["Customers may request a refund within 14 days of purchase for annual plans. Monthly plans are refundable within 7 days."]


def test_baseline_answers_are_grounded(baseline_eval, thresholds):
    assert baseline_eval["aggregate"]["groundedness"] >= thresholds["groundedness"]
    assert all(q["groundedness"] >= 0.8 for q in baseline_eval["questions"])


def test_supported_answer_scores_high():
    assert groundedness("Monthly plans are refundable within 7 days.", CTX)["score"] == 1.0


def test_negative_control_fabricated_claim_is_flagged():
    r = groundedness("Annual plans are refundable within 30 days and include free shipping.", CTX)
    assert r["score"] < 1.0 and r["unsupported"]


def test_negative_control_wrong_number_is_flagged():
    assert groundedness("Customers can request a refund within 90 days.", CTX)["score"] < 1.0


def test_abstention_counts_as_grounded():
    assert groundedness(ABSTAIN_TEXT, [])["score"] == 1.0


def test_known_limitation_correct_paraphrase_is_flagged():
    """Documents WHY lexical groundedness is not enough: a correct paraphrase fails the term-overlap check.
    LLM judges (Ragas faithfulness) + human review cover this gap."""
    r = groundedness("Shoppers have a fortnight to get their money back on yearly subscriptions.", CTX)
    assert r["score"] < 1.0


@pytest.mark.parametrize("qid", [g["id"] for g in load_golden() if not g["answerable"]])
def test_unanswerable_questions_abstain(qid, baseline_eval):
    q = next(x for x in baseline_eval["questions"] if x["id"] == qid)
    assert q["abstained"], f"{qid} should abstain but answered: {q['answer']}"
