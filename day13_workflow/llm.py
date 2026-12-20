"""LLM adapters. MockLLM runs fully offline; OpenAILLM is used automatically when OPENAI_API_KEY is set."""
import os
from typing import List

from day13_workflow.state import Document
from day13_workflow.text_utils import first_sentence


class MockLLM:
    """Deterministic 'drafter': one cited bullet per retrieved document. No API key needed."""

    name = "mock-llm"

    def generate_draft(self, query: str, topics: List[str], documents: List[Document], feedback: str = "") -> str:
        if not documents:
            return "I could not find supporting information in the knowledge base for this request."
        lines = ["Based on the retrieved sources:"]
        for doc in documents:
            lines.append(f"- {first_sentence(doc['text'])} [{doc['id']}]")
        return "\n".join(lines)


class OpenAILLM:
    """Real drafter using the OpenAI chat API (pip install openai)."""

    def __init__(self, model: str = "", api_key: str = ""):
        from openai import OpenAI  # imported lazily so the offline path needs no extra package

        self.client = OpenAI(api_key=api_key or os.environ["OPENAI_API_KEY"])
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.name = f"openai:{self.model}"

    def generate_draft(self, query: str, topics: List[str], documents: List[Document], feedback: str = "") -> str:
        sources = "\n".join(f"[{d['id']}] {d['title']}: {d['text']}" for d in documents) or "(no sources found)"
        system = (
            "You answer ONLY from the provided sources. Write a concise answer as bullet points, each "
            "starting with '- ' and ending with the id of the supporting source in square brackets, "
            "e.g. [kb-nodes]. Cover every required topic. If the sources are insufficient, say so."
        )
        user = f"Question: {query}\nRequired topics: {', '.join(topics)}\n\nSources:\n{sources}"
        if feedback:
            user += f"\n\nYour previous draft was rejected for these reasons, fix them: {feedback}"
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=0.2,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return (response.choices[0].message.content or "").strip()


def get_llm():
    """Use OpenAI when a key is available, otherwise the offline mock."""
    if os.getenv("OPENAI_API_KEY"):
        try:
            return OpenAILLM()
        except Exception as exc:  # package missing or bad key -> stay usable offline
            print(f"[llm] OpenAI unavailable ({exc}); using MockLLM instead.")
    return MockLLM()
