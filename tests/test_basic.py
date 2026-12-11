"""Offline tests: no Ollama server needed."""
import pytest
from fde_llm import cosine, redact
from scripts.tool_agent import calculate, lookup_order


def test_cosine_identical_and_orthogonal():
    assert cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine([1, 0], [0, 1]) == pytest.approx(0.0)


def test_redact_email_and_id():
    out = redact("mail a@b.com id 1234 5678 9012")
    assert "[EMAIL]" in out and "[ID_NUMBER]" in out
    assert "a@b.com" not in out


def test_calculator_is_restricted():
    assert calculate("(1250*18)/100") == "225.0"
    assert calculate("__import__('os').system('ls')").startswith("Error")


def test_lookup_order():
    assert lookup_order("a101").startswith("Shipped")
    assert lookup_order("zzz") == "Order not found"
