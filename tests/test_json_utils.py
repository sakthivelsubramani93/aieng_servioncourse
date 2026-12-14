import pytest
from llm_connector import extract_json


def test_plain_json():
    assert extract_json('{"a": 1}') == {"a": 1}


def test_fenced_json():
    assert extract_json('Here you go:\n```json\n{"a": 1}\n```\nHope it helps') == {"a": 1}


def test_json_inside_chatter():
    assert extract_json('Sure. {"a": {"b": 2}} Anything else?') == {"a": {"b": 2}}


def test_no_json_raises():
    with pytest.raises(ValueError):
        extract_json("I cannot do that.")
