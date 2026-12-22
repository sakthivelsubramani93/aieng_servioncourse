"""Optional end-to-end checks with a real LLM generator (skipped without API key)."""
import dataclasses

import pytest

from fde_eval.metrics import fact_coverage, groundedness
from fde_eval.pipeline import CONFIGS, RAGPipeline
from helpers import needs_llm


@needs_llm
@pytest.mark.parametrize("qid", ["q01", "q08", "q10", "q16"])
def test_llm_answers_contain_key_facts_and_are_grounded(qid, golden):
    pipe = RAGPipeline(dataclasses.replace(CONFIGS["baseline"], generator="llm", prompt_version="v1"))
    g = next(x for x in golden if x["id"] == qid)
    r = pipe.answer(g["question"])
    assert fact_coverage(r.answer, g["key_facts"]) == 1.0, r.answer
    assert groundedness(r.answer, r.contexts)["score"] >= 0.8


@needs_llm
def test_llm_abstains_on_unanswerable():
    pipe = RAGPipeline(dataclasses.replace(CONFIGS["baseline"], generator="llm", prompt_version="v1"))
    assert pipe.answer("What is the CEO's annual salary at Nimbus Telecom?").abstained
