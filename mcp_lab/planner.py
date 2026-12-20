"""A rule-based stand-in for the LLM, so the host loop can be demonstrated offline.

With a real model the loop is the same:
    1. send the user message + host.to_openai_tools() to the model
    2. the model answers with a tool call  (name + arguments)
    3. host.call_tool(name, arguments)  ->  result goes back to the model
This planner just maps a few phrasings to tool calls.
"""
import re
from typing import List, Tuple

_MATH = re.compile(r"(?<![\w.])(\(?\s*-?\d[\d\s.+\-*/%()]*[\d)])")


def plan(user_text: str, server: str = "sandbox") -> List[Tuple[str, dict]]:
    text = user_text.strip()
    low = text.lower()
    q = lambda tool: f"{server}__{tool}"  # noqa: E731

    m = re.search(r"delete note\s*#?(\d+)", low)
    if m:
        return [(q("delete_note"), {"id": int(m.group(1))})]
    if re.search(r"\b(list|show)\b.*\bnotes?\b|\bmy notes\b", low):
        return [(q("list_notes"), {})]
    m = re.search(r"(?:remember|save a note|add a note|note)\s*(?:that|:)?\s+(.+)", text, re.I)
    if m:
        return [(q("add_note"), {"text": m.group(1).strip().rstrip(".")})]
    m = re.search(r"(?:search|look up|find)(?: the docs)?(?: for| about)?\s+(.+?)[?.!]*$", text, re.I) \
        or re.search(r"what does the (?:handbook|faq|docs?) say about\s+(.+?)[?.!]*$", text, re.I)
    if m:
        return [(q("search_docs"), {"query": m.group(1).strip()})]
    m = _MATH.search(text)
    if m and re.search(r"\d\s*[-+*/%]\s*[\d(]", m.group(1)):
        return [(q("calculator"), {"expression": m.group(1).strip()})]
    return []
