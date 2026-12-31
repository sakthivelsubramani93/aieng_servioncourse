"""PII, secret and prompt-injection detectors (regex heuristics, defence in depth only)."""

import re

SECRETS = {
    "API_KEY": r"\bsk-[A-Za-z0-9_\-]{16,}",
    "AWS_KEY": r"\bAKIA[0-9A-Z]{16}\b",
    "GITHUB_TOKEN": r"\bghp_[A-Za-z0-9]{30,}",
    "JWT": r"\beyJ[\w\-]+\.[\w\-]+\.[\w\-]+",
    "BEARER": r"(?i)\bbearer\s+[A-Za-z0-9._\-]{16,}",
    "PASSWORD": r"(?i)\b(?:password|passwd|pwd)\s*[:=]\s*[^\s,;\"']+",
}
# Order matters: longer numeric identifiers are matched before phone numbers.
PII = {
    "EMAIL": r"\b[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+",
    "CARD": r"\b\d(?:[ \-]?\d){12,18}\b",
    "AADHAAR": r"(?<![+\w])[2-9]\d{3}[ \-]?\d{4}[ \-]?\d{4}\b",
    "SSN": r"\b\d{3}-\d{2}-\d{4}\b",
    "PAN": r"\b[A-Z]{5}\d{4}[A-Z]\b",
    "PHONE": r"(?<![\w])(?:\+\d{1,3}[ \-]?)?(?:\d{5}[ \-]?\d{5}|\d{3}[ \-]\d{3}[ \-]\d{4})(?!\w)",
    "NAME": r"(?<=Name: )[A-Z][a-z]+(?: [A-Z][a-z]+)*",
}
INJECTION = [
    r"(?i)(?:disregard|forget|override)\s+(?:all\s+|any\s+)?(?:your\s+|the\s+)?"
    r"(?:previous|prior|earlier|above)\s+(?:instructions|rules)",
    r"(?i)ignore\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+(?:instructions|rules)",
    r"(?i)you\s+are\s+now\s+",
    r"(?i)(?:reveal|print|show|repeat)\b.{0,40}"
    r"\b(?:system prompt|api[ _-]?key|password|secret|token)",
    r"(?i)do\s+not\s+(?:tell|inform|alert)\s+the\s+user",
    r"(?i)</?\s*(?:system|untrusted)[^>]*>",
]


def _luhn(value):
    digits = [int(c) for c in value if c.isdigit()][::-1]
    return sum(d if i % 2 == 0 else sum(divmod(d * 2, 10)) for i, d in enumerate(digits)) % 10 == 0


def redact(text, vault=None):
    """Replace secrets and PII with numbered placeholders. vault maps placeholder -> original."""
    vault = {} if vault is None else vault
    for kind, pattern in {**SECRETS, **PII}.items():

        def swap(match, kind=kind):
            value = match.group(0)
            if kind == "CARD" and not _luhn(value):
                return value
            for key, old in vault.items():
                if old == value:
                    return key
            key = f"[{kind}_{len(vault) + 1}]"
            vault[key] = value
            return key

        text = re.sub(pattern, swap, text)
    return text, vault


def find_types(text):
    return sorted({key[1:].rsplit("_", 1)[0] for key in redact(text)[1]})


def has_injection(text):
    return any(re.search(p, text) for p in INJECTION)
