"""Offline tests for the evaluation kit (hash embedder, extractive generator, mocked HTTP). Run: python3 tests/test_evalkit.py"""
import csv
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["EMBEDDER"] = "hash"
os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ["LLM_PROVIDER"] = "extractive"

import httpx

from evalkit import ReplayGenerator, evaluate, load_golden, write_reports
from evalkit import metrics as M
from evalkit.judge import ClaudeJudge, JudgeError
from rag import build_pipeline, get_settings
from rag.chunking import Chunk

GOLDEN = load_golden(ROOT / "golden" / "golden_dataset.json")
TMP = tempfile.mkdtemp()


def pipe(**kw):
    return build_pipeline(get_settings(index_dir=tempfile.mkdtemp(dir=TMP), **kw))


def ch(file, text, page=None, cid="c"):
    return Chunk(cid, "d", file, "T", "S", page, 0, text)


GOLD = [{"file": "a.md", "page": None, "quote": "Employees receive 25 days of paid annual leave per year."}]
REL = ch("a.md", "Employees receive 25 days of paid annual leave per year. Up to 5 days carry over.", cid="rel")
NOISE = ch("b.md", "Passwords must be at least 14 characters long.", cid="noise")
SAMEFILE_OTHER = ch("a.md", "Core working hours are 10:00 to 16:00 local time.", cid="other")


def test_golden_set_is_valid():
    import subprocess
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_golden.py")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert 15 <= len(GOLDEN) <= 20
    assert {g["category"] for g in GOLDEN} >= {"factoid", "paraphrase", "multi-source", "negative", "hard-negative"}


def test_relevance_needs_same_file_and_page():
    assert M.relevant_chunk(REL, GOLD) and not M.relevant_chunk(NOISE, GOLD) and not M.relevant_chunk(SAMEFILE_OTHER, GOLD)
    pdf_gold = [{"file": "x.pdf", "page": 2, "quote": GOLD[0]["quote"]}]
    assert not M.relevant_chunk(ch("x.pdf", REL.text, page=3), pdf_gold) and M.relevant_chunk(ch("x.pdf", REL.text, page=2), pdf_gold)


def test_precision_recall_mrr_and_context_precision_by_hand():
    m = M.retrieval_metrics([NOISE, REL, SAMEFILE_OTHER, NOISE], GOLD)
    assert m["precision"] == 0.25 and m["recall"] == 1.0 and m["hit"] and m["rr"] == 0.5 and m["first_relevant_rank"] == 2
    assert abs(m["context_precision"] - 0.5) < 1e-9                    # precision@2 = 1/2, one relevant chunk
    first = M.retrieval_metrics([REL, NOISE], GOLD)
    assert first["context_precision"] == 1.0 and first["rr"] == 1.0   # same chunk ranked first scores higher
    miss = M.retrieval_metrics([NOISE, SAMEFILE_OTHER], GOLD)
    assert miss["recall"] == 0.0 and not miss["hit"] and miss["rr"] == 0.0 and miss["context_precision"] == 0.0


def test_recall_unions_chunks_that_split_a_quote():
    gold = [{"file": "a.md", "page": None, "quote": "alpha bravo charlie delta echo foxtrot golf hotel"}]
    left, right = ch("a.md", "alpha bravo charlie delta"), ch("a.md", "echo foxtrot golf hotel")
    assert M.retrieval_metrics([left], gold)["recall"] == 0.0
    assert M.retrieval_metrics([left, right], gold)["recall"] == 1.0


def test_faithfulness_catches_wrong_numbers_and_invented_claims():
    f = lambda a: M.faithfulness(a, [REL])["score"]
    assert f("Employees receive 25 days of paid annual leave per year [1].") == 1.0
    assert f("Employees receive 30 days of paid annual leave per year [1].") == 0.0          # number not in context
    assert f("Employees receive 25 days of paid annual leave per year [1]. Unused days are paid out in cash.") == 0.5
    assert f("I can't find this in the provided documents.") is None


def test_fact_recall_normalises_numbers_and_alternatives():
    assert M.fact_recall("It allows 1,000 requests per minute [1].", ["1000 requests per minute"])["score"] == 1.0
    assert M.fact_recall("about 5 min", ["5 minutes|5 min"])["score"] == 1.0
    r = M.fact_recall("14 characters", ["14 characters", "180 days"])
    assert r["score"] == 0.5 and r["missing"] == ["180 days"]


def test_token_f1_and_citation_metrics():
    assert M.token_f1("25 days of leave", "25 days of leave") == 1.0 and M.token_f1("blue sky", "25 days") == 0.0
    cm = M.citation_metrics([REL, NOISE], GOLD)
    assert cm["precision"] == 0.5 and cm["recall"] == 1.0
    assert M.citation_metrics([], GOLD) == {"precision": None, "recall": 0.0}


def test_end_to_end_offline_run():
    r = evaluate(pipe(), GOLDEN)
    assert len(r["rows"]) == 19 and r["aggregate"]["n_answerable"] == 15
    assert r["aggregate"]["correct_refusal_rate"] == 1.0                     # no hallucinated answers on the 4 negatives
    by = {x["id"]: x for x in r["rows"]}
    assert by["g01"]["diagnosis"] == "PASS" and by["g07"]["retrieval"]["first_relevant_rank"] == 1
    assert by["g14"]["retrieval"]["recall"] == 1.0                           # both sources found for the multi-source question
    assert all(x["diagnosis"] for x in r["rows"]) and sum(r["diagnosis"].values()) == 19
    for k in ("retrieval_precision", "retrieval_recall", "faithfulness", "mrr"):
        assert 0.0 <= r["aggregate"][k] <= 1.0


def test_diagnosis_distinguishes_failure_types_with_replayed_answers():
    answers = {"g01": "Full-time employees receive 30 days of paid annual leave per calendar year [1].",   # wrong number
               "g02": "The daily meal allowance while travelling is 60 USD [1]. Dessert is always free [1].",  # extra claim
               "g04": "I can't find this in the provided documents.",                                    # false refusal, evidence retrieved
               "g16": "The capital of France is Paris."}                                                  # hallucination
    p = pipe()
    p.generator = ReplayGenerator(answers, [g for g in GOLDEN if g["id"] in answers])
    r = evaluate(p, [g for g in GOLDEN if g["id"] in answers], fallback=False)   # fallbacks would repair the bad answers
    d = {x["id"]: x["diagnosis"] for x in r["rows"]}
    assert d["g01"] == "GENERATION_MISS" or d["g01"] == "UNFAITHFUL", d
    assert d["g02"] == "UNFAITHFUL", d
    assert d["g04"] == "WRONG_REFUSAL", d
    assert d["g16"] == "PASS", d       # the gate refuses before the model can invent anything
    loose = pipe(min_vector_score=0.0)                                         # a gate that lets everything through...
    loose.generator = ReplayGenerator(answers, [g for g in GOLDEN if g["id"] in answers])
    r2 = evaluate(loose, [g for g in GOLDEN if g["id"] == "g16"], fallback=False)
    assert r2["rows"][0]["diagnosis"] == "FALSE_ANSWER" and r2["aggregate"]["correct_refusal_rate"] == 0.0   # ...exposes the hallucination


def test_top_k_changes_precision_not_recall_for_a_single_fact():
    g = [x for x in GOLDEN if x["id"] == "g01"]
    r1, r4 = evaluate(pipe(), g, top_k=1), evaluate(pipe(), g, top_k=4)
    assert r1["aggregate"]["retrieval_precision"] > r4["aggregate"]["retrieval_precision"]
    assert r1["aggregate"]["retrieval_recall"] == r4["aggregate"]["retrieval_recall"] == 1.0


def test_reports_are_written():
    r = evaluate(pipe(), GOLDEN[:6])
    paths = write_reports(r, tempfile.mkdtemp(dir=TMP))
    assert "## Scores" in Path(paths["md"]).read_text()
    assert json.loads(Path(paths["json"]).read_text())["aggregate"]["n_answerable"] == 6
    rows = list(csv.DictReader(open(paths["csv"])))
    assert len(rows) == 6 and "human_faithfulness_1to5" in rows[0] and rows[0]["human_correct_yes_no"] == ""


def test_llm_judge_request_shape_and_parsing():
    seen = []

    def handler(req: httpx.Request):
        body = json.loads(req.content)
        seen.append((req.headers["x-api-key"], body))
        if "claims" in body["system"]:
            txt = '```json\n{"claims":[{"claim":"a","supported":true},{"claim":"b","supported":false}]}\n```'
        elif "Rate from 1" in body["system"]:
            txt = '{"score":5,"reason":"direct"}'
        else:
            txt = '{"correct":true,"reason":"same"}'
        return httpx.Response(200, json={"content": [{"type": "text", "text": txt}]})

    j = ClaudeJudge("k", "claude-sonnet-5-5", httpx.Client(transport=httpx.MockTransport(handler)))
    assert j.faithfulness("ans", "ctx")["score"] == 0.5
    assert j.relevancy("q", "a")["score"] == 1.0
    assert j.correctness("q", "e", "a")["score"] == 1.0
    key, body = seen[0]
    assert key == "k" and body["model"] == "claude-sonnet-5-5" and "<data>" in body["messages"][0]["content"] and "temperature" not in body
    try:
        ClaudeJudge("")
        raise AssertionError("empty key must fail")
    except JudgeError:
        pass
    bad = ClaudeJudge("k", http=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"content": [{"type": "text", "text": "{nope"}]}))))
    try:
        bad.relevancy("q", "a")
        raise AssertionError("bad JSON must raise")
    except JudgeError:
        pass


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted((n, f) for n, f in globals().items() if n.startswith("test_") and callable(f)):
        try:
            fn()
            print("ok  ", name)
        except Exception as ex:  # noqa: BLE001
            fails += 1
            print("FAIL", name, "->", type(ex).__name__, ex)
    print("ALL TESTS PASSED" if not fails else f"{fails} TEST(S) FAILED")
    sys.exit(1 if fails else 0)
