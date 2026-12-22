"""Step 1 - the golden dataset is itself tested: bad test data = meaningless evaluation."""
import pytest

from fde_eval.kb import load_golden
from fde_eval.text import normalize

REQUIRED = {"id", "question", "ground_truth", "reference_doc_ids", "key_facts", "category", "answerable"}


def test_size_is_15_to_20(golden):
    assert 15 <= len(golden) <= 20


def test_ids_unique_and_fields_complete(golden):
    assert len({g["id"] for g in golden}) == len(golden)
    for g in golden:
        assert REQUIRED <= set(g), f"{g['id']} missing {REQUIRED - set(g)}"
        assert g["question"].strip().endswith("?") and g["ground_truth"].strip()


def test_reference_docs_exist(golden, kb):
    ids = {d["id"] for d in kb}
    for g in golden:
        assert set(g["reference_doc_ids"]) <= ids


@pytest.mark.parametrize("qid", [g["id"] for g in load_golden() if g["answerable"]])
def test_key_facts_are_present_in_reference_docs(qid, golden, kb):
    """Guards against golden answers that no document can support."""
    g = next(x for x in golden if x["id"] == qid)
    text = normalize(" ".join(d["text"] for d in kb if d["id"] in g["reference_doc_ids"]))
    for fact in g["key_facts"]:
        assert normalize(fact) in text, f"{qid}: key fact '{fact}' not found in reference docs"


def test_dataset_is_diverse(golden):
    cats = {g["category"] for g in golden}
    assert len(cats) >= 4
    assert sum(not g["answerable"] for g in golden) >= 2, "need unanswerable questions to test abstention"
    assert sum(len(g["reference_doc_ids"]) > 0 for g in golden) >= 15
    covered = {d for g in golden for d in g["reference_doc_ids"]}
    assert len(covered) >= 8, "golden questions should cover most documents"
