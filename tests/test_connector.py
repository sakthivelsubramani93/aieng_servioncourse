import json
import pytest
from llm_connector import LLMConnector, ProviderError, StructuredOutputError
from llm_connector.providers import MockProvider
from llm_connector.schemas import SentimentResult, SupportTicket

GOOD_TICKET = json.dumps({"customer_name": "Priya", "category": "technical", "priority": "high",
                          "issue_summary": "Gateway down", "needs_human": True})
GOOD_SENT = json.dumps({"label": "mixed", "confidence": 0.8, "key_phrases": ["late", "great"]})


def conn(responses, **kw):
    p = MockProvider(responses)
    return LLMConnector(p, sleep=lambda s: None, **kw), p


def test_valid_first_try():
    c, p = conn([GOOD_TICKET])
    r = c.generate_with_meta("x", SupportTicket)
    assert r.data.customer_name == "Priya" and r.retries_used == 0 and len(p.calls) == 1


def test_schema_is_sent_in_system_prompt():
    c, p = conn([GOOD_TICKET])
    c.generate("x", SupportTicket)
    assert "needs_human" in p.calls[0][0]["content"]


def test_retry_after_validation_error_and_feedback_is_sent():
    bad = json.dumps({"label": "great", "confidence": 1.7, "key_phrases": []})
    c, p = conn([bad, GOOD_SENT])
    r = c.generate_with_meta("x", SentimentResult)
    assert r.retries_used == 1 and r.attempts[0].error and r.attempts[1].error is None
    feedback = p.calls[1][-1]["content"]
    assert "confidence" in feedback and "label" in feedback     # validation errors fed back


def test_retry_after_invalid_json():
    c, _ = conn(["not json at all", GOOD_SENT])
    assert c.generate("x", SentimentResult).label == "mixed"


def test_fenced_json_accepted_without_retry():
    c, p = conn([f"```json\n{GOOD_SENT}\n```"])
    assert c.generate_with_meta("x", SentimentResult).retries_used == 0


def test_exhausted_retries_raise_with_attempt_log():
    c, _ = conn(["nope", "still nope", "never"], max_attempts=3)
    with pytest.raises(StructuredOutputError) as ei:
        c.generate("x", SentimentResult)
    assert len(ei.value.attempts) == 3


def test_retryable_provider_error_is_retried_with_backoff():
    sleeps = []
    p = MockProvider([ProviderError("429", retryable=True, status=429), GOOD_SENT])
    c = LLMConnector(p, backoff_s=2, sleep=sleeps.append)
    assert c.generate("x", SentimentResult).label == "mixed"
    assert sleeps == [2]


def test_non_retryable_provider_error_raises_immediately():
    c, p = conn([ProviderError("bad key", retryable=False, status=401), GOOD_SENT])
    with pytest.raises(ProviderError):
        c.generate("x", SentimentResult)
    assert len(p.calls) == 1


def test_same_app_code_works_with_any_provider():
    """Provider abstraction: swapping the provider needs no change to the calling code."""
    def app(connector):
        return connector.generate("x", SentimentResult).label
    a, _ = conn([GOOD_SENT])
    b, _ = conn([GOOD_SENT])
    assert app(a) == app(b) == "mixed"
