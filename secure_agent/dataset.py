"""Classify and redact tabular PII: by column name, then by value."""
import csv
from .detectors import redact, find_types

SENSITIVE_COLUMNS = {"name": "NAME", "email": "EMAIL", "phone": "PHONE",
                     "aadhaar": "AADHAAR", "pan": "PAN", "card": "CARD"}

def process(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    fields, masked = {}, []
    for row in rows:
        out = {}
        for col, value in row.items():
            kind = SENSITIVE_COLUMNS.get(col)
            found = ([kind] if kind else find_types(value)) if value else []
            fields.setdefault(col, set()).update(found)
            out[col] = f"[{kind}]" if kind and value else redact(value)[0]
        masked.append(out)
    return {k: sorted(v) for k, v in fields.items() if v}, masked
