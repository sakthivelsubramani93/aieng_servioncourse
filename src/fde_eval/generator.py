"""Answer generators.

* ExtractiveGenerator - deterministic, offline. Selects the best-supported sentences. Makes
  the regression suite reproducible in CI without API keys.
* LLMGenerator        - the real thing. Two prompt versions so prompt regressions can be tested.
"""
from __future__ import annotations

from .kb import Chunk
from .retriever import BM25Retriever
from .text import content_terms, split_sentences

ABSTAIN_TEXT = "I don't know based on the provided documents."
_ABSTAIN_MARKERS = ("don't know", "do not know", "cannot find", "can't find", "not contain", "no information", "not mentioned", "not provided")

PROMPTS = {
    "v1": (
        "You answer questions using ONLY the provided context. Be concise and keep exact numbers and terms "
        f"from the context. If the context does not contain the answer, reply exactly: {ABSTAIN_TEXT}"
    ),
    # deliberately weaker prompt: terse, no grounding / abstention rule -> used to demonstrate prompt regressions
    "v2": "Answer the question in one short sentence.",
}


def is_abstain(answer: str) -> bool:
    a = answer.lower().replace("’", "'")
    return any(m in a for m in _ABSTAIN_MARKERS)


class ExtractiveGenerator:
    def __init__(self, retriever: BM25Retriever, max_sentences: int = 2, min_coverage: float = 0.5):
        self.retriever, self.max_sentences, self.min_coverage = retriever, max_sentences, min_coverage

    def generate(self, question: str, chunks: list[Chunk]) -> str:
        q_terms = set(content_terms(question))
        if not q_terms or not chunks:
            return ABSTAIN_TEXT
        total = sum(self.retriever.idf(t) for t in q_terms)
        cands, seen = [], set()
        for rank, c in enumerate(chunks):
            for s in split_sentences(c.text):
                if s in seen:
                    continue
                seen.add(s)
                terms = set(content_terms(s))
                cov = sum(self.retriever.idf(t) for t in q_terms & terms) / total
                cands.append((cov, -rank, s))
        cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
        if not cands or cands[0][0] < self.min_coverage:
            return ABSTAIN_TEXT
        return " ".join(s for cov, _, s in cands[: self.max_sentences] if cov > 0)


class LLMGenerator:
    def __init__(self, prompt_version: str = "v1"):
        from .llm import get_chat_model

        self.prompt_version = prompt_version
        self.llm = get_chat_model()

    def generate(self, question: str, chunks: list[Chunk]) -> str:
        from langchain_core.messages import HumanMessage, SystemMessage

        ctx = "\n\n".join(f"[{c.doc_id}] {c.text}" for c in chunks) or "(no context retrieved)"
        resp = self.llm.invoke([SystemMessage(content=PROMPTS[self.prompt_version]),
                                HumanMessage(content=f"Context:\n{ctx}\n\nQuestion: {question}")])
        content = resp.content
        if isinstance(content, list):
            content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
        return str(content).strip()
