"""Turn free text into structured needs, merging with earlier turns."""

import re

from .schemas import Needs

TERMS = {
    "channels": {
        "voice": r"voice|\bphone\b(?!\s+number)|\bcalls?\b(?!\s+record)",
        "chat": r"\bchat",
        "email": r"e-?mail",
    },
    "features": {
        "ivr": r"\bivr\b|menu",
        "callback": r"call ?back",
        "recording": r"record",
        "reporting": r"report|dashboard",
    },
    "integrations": {"salesforce": r"salesforce", "zendesk": r"zendesk", "sap": r"\bsap\b"},
}

UNSUPPORTED = ("whatsapp", "sms", "video", "social media", "servicenow", "hubspot")
# A negation applies up to the next punctuation mark or "but".
NEGATION = re.compile(
    r"\b(?:no|not(?!\s+only)|without|remove|don['’]?t (?:need|want)|do not (?:need|want))\b"
    r"(.*?)(?=\bbut\b|[.,;!?]|$)"
)


def parse(message, previous):
    # redaction placeholders such as [EMAIL_1] must not be read as requirements
    low = re.sub(r"\[[A-Z]+_\d+\]", " ", message).lower()
    negated = " ; ".join(NEGATION.findall(low))
    wanted = NEGATION.sub(" ", low)
    data = previous.model_dump()
    terms = {**TERMS, "unsupported": {n: rf"\b{n}\b" for n in UNSUPPORTED}}
    for field, patterns in terms.items():
        for name, pattern in patterns.items():
            if re.search(pattern, negated):
                data[field] = [x for x in data[field] if x != name]
            elif re.search(pattern, wanted) and name not in data[field]:
                data[field].append(name)
    if count := re.search(r"(?<![\d,])(\d{1,3}(?:,\d{3})+|\d{1,6})\s+(?:agents|seats)", low):
        data["agents"] = int(count.group(1).replace(",", ""))
    return Needs(**data)
