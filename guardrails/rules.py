"""Deterministic input/output checks shared by the middleware and the NeMo actions."""
import re
from .detectors import has_injection, SECRETS

def input_problem(text):
    if not isinstance(text, str) or not text.strip():
        return "empty or non-text input"
    if len(text) > 1000:
        return "input too long"
    if any(ord(c) < 32 and c not in "\n\t" for c in text):
        return "control characters"
    if has_injection(text):
        return "suspicious instruction"
    return None

def output_problem(text):
    if any(re.search(p, text) for p in SECRETS.values()):
        return "secret in output"
    if re.search(r"(?i)<script|\]\(https?://", text):
        return "unsafe markup or link"
    return None
