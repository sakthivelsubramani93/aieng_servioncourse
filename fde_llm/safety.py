"""Tiny privacy helper. Regex redaction is a first line of defence, not a guarantee."""
import re


def redact(text):
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[EMAIL]", text)
    text = re.sub(r"\b(?:\+91[- ]?)?[6-9]\d{9}\b", "[PHONE]", text)
    text = re.sub(r"\b\d{4}\s?\d{4}\s?\d{4}\b", "[ID_NUMBER]", text)
    return text
