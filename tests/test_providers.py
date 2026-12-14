"""Check each HTTP provider builds the right request and parses the right response (no network)."""
import pytest
from llm_connector import ProviderError, get_provider
from llm_connector.providers import AnthropicProvider, OllamaProvider, OpenAICompatProvider

MSGS = [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}]
SCHEMA = {"type": "object"}


def test_ollama(monkeypatch):
    seen = {}
    def fake(url, json, headers=None, timeout=0):
        seen.update(url=url, body=json)
        return {"message": {"content": "{}"}, "prompt_eval_count": 3, "eval_count": 4}
    monkeypatch.setattr("llm_connector.providers.ollama.post_json", fake)
    r = OllamaProvider(model="m", host="localhost:11434").complete(MSGS, schema=SCHEMA)
    assert seen["url"].endswith("/api/chat") and seen["body"]["format"] == SCHEMA
    assert (r.text, r.input_tokens, r.output_tokens) == ("{}", 3, 4)


def test_openai_compat(monkeypatch):
    seen = {}
    def fake(url, json, headers=None, timeout=0):
        seen.update(url=url, body=json, headers=headers)
        return {"choices": [{"message": {"content": "{}"}}], "usage": {"prompt_tokens": 1, "completion_tokens": 2}}
    monkeypatch.setattr("llm_connector.providers.openai_compat.post_json", fake)
    p = OpenAICompatProvider(model="m", base_url="http://localhost:11434/v1", api_key="k")
    r = p.complete(MSGS, schema=SCHEMA)
    assert seen["url"] == "http://localhost:11434/v1/chat/completions"
    assert seen["body"]["response_format"] == {"type": "json_object"}
    assert seen["headers"]["Authorization"] == "Bearer k" and r.output_tokens == 2


def test_anthropic_splits_system_prompt(monkeypatch):
    seen = {}
    def fake(url, json, headers=None, timeout=0):
        seen.update(body=json, headers=headers)
        return {"content": [{"type": "text", "text": "{}"}], "usage": {"input_tokens": 5, "output_tokens": 6}}
    monkeypatch.setattr("llm_connector.providers.anthropic.post_json", fake)
    r = AnthropicProvider(model="m", api_key="k").complete(MSGS)
    assert seen["body"]["system"] == "sys" and seen["body"]["messages"] == [MSGS[1]]
    assert seen["headers"]["x-api-key"] == "k" and r.text == "{}"


def test_missing_keys_are_non_retryable(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ProviderError) as ei:
        AnthropicProvider(model="m").complete(MSGS)
    assert ei.value.retryable is False


def test_factory():
    assert get_provider("ollama").name == "ollama"
    with pytest.raises(ValueError):
        get_provider("nope")
