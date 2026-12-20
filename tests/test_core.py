import json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
import core

IDX = core.DocIndex()


def test_index_loads_all_docs():
    assert len(IDX.documents) == 8 and len(IDX.chunks) >= 30


@pytest.mark.parametrize("q,doc", [
    ("how fast must I report a lost laptop", "it_security_policy.md"),
    ("minimum password characters", "it_security_policy.md"),
    ("breach notification customers hours", "customer_data_handling.md"),
    ("hotel nightly reimbursement limit", "expense_policy.md"),
    ("acknowledge severity 1 page minutes", "incident_runbook.md"),
])
def test_search_finds_right_doc(q, doc):
    assert IDX.search(q, 1)[0]["doc"] == doc


def test_search_no_match_is_empty_not_error():
    assert IDX.search("zzzxqv flurble", 3) == []


def test_search_scores_sorted_and_topk_respected():
    r = IDX.search("customer data", 4)
    assert len(r) <= 4 and [x["score"] for x in r] == sorted([x["score"] for x in r], reverse=True)


def test_doc_filter():
    assert {x["doc"] for x in IDX.search("policy", 10, "expense_policy.md")} <= {"expense_policy.md"}


@pytest.mark.parametrize("bad", [None, 5, "", "   ", "x" * 301])
def test_bad_query(bad):
    with pytest.raises(core.ToolInputError):
        core.validate_query(bad)


@pytest.mark.parametrize("bad", [0, 11, -1, "3", 2.5, True, None])
def test_bad_top_k(bad):
    with pytest.raises(core.ToolInputError):
        core.validate_top_k(bad)


@pytest.mark.parametrize("bad", ["../x", "a/b.md", "..\\x", "", 5])
def test_bad_doc_names(bad):
    with pytest.raises(core.ToolInputError):
        core.validate_doc(bad)


def test_stopword_only_query():
    with pytest.raises(core.ToolInputError):
        IDX.search("the of and")


def test_unknown_doc():
    with pytest.raises(core.ToolInputError):
        IDX.search("vpn", 1, "nope.md")


def test_checklist_base_vs_conditional():
    base = core.build_checklist("onboarding", [])
    rem = core.build_checklist("onboarding", ["remote"])
    assert rem["count"] > base["count"] and all(not i["conditional_on"] for i in base["items"])
    assert "remote" in rem["requirements_applied"]


def test_checklist_normalises_names_and_reports_ignored():
    c = core.build_checklist("Expense Report", ["Travel", "yacht", "TRAVEL"])
    assert c["scenario"] == "expense_report" and c["requirements_applied"] == ["travel"] and c["requirements_ignored"] == ["yacht"]


@pytest.mark.parametrize("sc,reqs", [(None, []), (3, []), ("nope", []), ("onboarding", "remote"),
                                      ("onboarding", [1]), ("onboarding", [""]), ("onboarding", ["a"] * 11),
                                      ("onboarding", ["x" * 41])])
def test_checklist_bad_inputs(sc, reqs):
    with pytest.raises(core.ToolInputError):
        core.build_checklist(sc, reqs)


def test_every_checklist_item_well_formed():
    data = core.load_checklists()
    for k, sc in data.items():
        assert (core.KB_DIR / sc["source_doc"]).exists(), k
        for i in sc["items"]:
            assert i["text"] and i["origin"] in {"kb", "template-addition"} and isinstance(i["tags"], list)


def test_core_has_no_write_apis():
    src = Path(core.__file__).read_text() + (Path(core.__file__).parent / "mcp_server.py").read_text()
    for banned in ["write_text", "write_bytes", "open(", "os.remove", "unlink", "shutil", "os.rename", "'w'", '"w"', "subprocess"]:
        assert banned not in src, banned
