"""Turn free text into structured needs, merging with earlier turns."""
import re

from .schemas import Needs

TERMS = {
    "channels": {"voice": r"voice|phone|calls?\b", "chat": r"\bchat", "email": r"e-?mail"},
    "features": {"ivr": r"\bivr\b|menu", "callback": r"call ?back", "recording": r"record",
                 "reporting": r"report|dashboard"},
    "integrations": {"salesforce": r"salesforce", "zendesk": r"zendesk", "sap": r"\bsap\b"},
}

def parse(message, previous):
    low, data = message.lower(), previous.model_dump()
    for field, terms in TERMS.items():
        for name, pattern in terms.items():
            if re.search(rf"\b(?:no|without|remove)\s+(?:the\s+)?(?:{pattern})", low):
                data[field] = [x for x in data[field] if x != name]
            elif re.search(pattern, low) and name not in data[field]:
                data[field].append(name)
    if count := re.search(r"(\d{1,5})\s+(?:agents|seats)", low):
        data["agents"] = int(count.group(1))
    return Needs(**data)
