"""Step 5 - structured LLM output validated against a JSON schema."""
import json

import pytest

from fde_eval import SCHEMA_DIR
from fde_eval.structured import SOLUTION_BRIEF_SCHEMA, SchemaError, generate_brief, parse_llm_json, validate_brief
from fde_eval.suites import SCHEMA_CASES, run_schema_suite
from helpers import needs_llm


@pytest.mark.parametrize("name,obj,expect_valid", SCHEMA_CASES)
def test_schema_cases(name, obj, expect_valid):
    errors = validate_brief(obj)
    assert (not errors) == expect_valid, f"{name}: {errors}"


def test_parser_and_schema_suite_all_pass():
    assert all(r["passed"] for r in run_schema_suite())


def test_parse_handles_fenced_and_prose_wrapped_json():
    raw = '```json\n{"a": 1}\n```'
    assert parse_llm_json(raw) == {"a": 1}
    assert parse_llm_json('Sure! {"a": 1} done') == {"a": 1}
    with pytest.raises(Exception):
        parse_llm_json("no json here")


def test_schema_file_matches_code():
    on_disk = json.loads((SCHEMA_DIR / "solution_brief.schema.json").read_text())
    assert on_disk == SOLUTION_BRIEF_SCHEMA, "run: python scripts/export_schema.py"


@pytest.mark.parametrize("qid", ["q05", "q08", "q12", "q16"])
def test_offline_generated_briefs_are_valid(qid, golden, pipeline):
    g = next(x for x in golden if x["id"] == qid)
    brief = generate_brief(g["question"], pipeline.retrieve(g["question"]), mode="offline")
    assert validate_brief(brief) == []
    assert set(brief["sources"]) & set(g["reference_doc_ids"])


def test_schema_error_exposes_details():
    err = SchemaError(["x"], raw="{}")
    assert err.errors == ["x"] and err.raw == "{}"


@needs_llm
@pytest.mark.parametrize("qid", ["q05", "q12", "q17"])
def test_live_llm_output_conforms_to_schema(qid, golden, pipeline):
    g = next(x for x in golden if x["id"] == qid)
    brief = generate_brief(g["question"], pipeline.retrieve(g["question"]), mode="llm")
    assert validate_brief(brief) == []
