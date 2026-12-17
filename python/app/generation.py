"""The 'G' in RAG: answer a question from the retrieved chunks only."""
import re

import httpx

from .embeddings import tokenize

SYSTEM = ("You answer questions using ONLY the numbered context passages. Cite passages like [1]. "
          "If the context does not contain the answer, say you don't know. Be concise.")


def build_prompt(question: str, hits) -> str:
    ctx = "\n\n".join(f"[{i}] ({h.payload['filename']} > {h.payload['heading'] or 'intro'})\n{h.payload['text']}"
                      for i, h in enumerate(hits, 1))
    return f"<context>\n{ctx}\n</context>\n\nQuestion: {question}"


class Generator:
    def __init__(self, settings):
        self.s = settings
        self.mode = settings.llm_provider

    def answer(self, question: str, hits) -> tuple[str, str]:
        if not hits:
            return "I don't have information about that in the ingested documents.", "no-context"
        prompt = build_prompt(question, hits)
        try:
            if self.mode == "ollama":
                r = httpx.post(f"{self.s.ollama_url}/api/chat", timeout=180, json={
                    "model": self.s.ollama_chat_model, "stream": False,
                    "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]})
                r.raise_for_status()
                return r.json()["message"]["content"], f"ollama:{self.s.ollama_chat_model}"
            if self.mode == "anthropic":
                if not self.s.anthropic_api_key:
                    raise RuntimeError("LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set")
                r = httpx.post("https://api.anthropic.com/v1/messages", timeout=120,
                               headers={"x-api-key": self.s.anthropic_api_key, "anthropic-version": "2023-06-01"},
                               json={"model": self.s.anthropic_model, "max_tokens": 500, "system": SYSTEM,
                                     "messages": [{"role": "user", "content": prompt}]})
                r.raise_for_status()
                return r.json()["content"][0]["text"], f"anthropic:{self.s.anthropic_model}"
        except httpx.HTTPError as ex:
            raise RuntimeError(f"LLM call failed: {ex}") from ex
        return self._extractive(question, hits[0]), "extractive"

    @staticmethod
    def _extractive(question: str, hit) -> str:
        """No-LLM fallback: return the sentences of the best chunk that overlap most with the question."""
        q = set(tokenize(question))
        sents = [x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+", hit.payload["text"]) if x.strip()]   # sentences, or lines (PDF titles)
        scored = [len(q & set(tokenize(s))) for s in sents]
        best = max(scored)
        keep = [s for s, n in zip(sents, scored) if n >= max(1, 0.7 * best)]
        return " ".join(keep) + f" [1]"
