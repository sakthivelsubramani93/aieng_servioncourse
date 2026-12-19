"""
Grounded generation. Three providers behind one interface:

  anthropic   Claude via the Messages API (set ANTHROPIC_API_KEY). Plain HTTPS, no SDK needed.
  ollama      a local model served by Ollama.
  extractive  OFFLINE mode, no LLM: quotes the best-matching sentences from the retrieved sources with their citations.
              It cannot reason or paraphrase, but it is grounded by construction and lets the whole pipeline run anywhere.
"""
import math
import os
from dataclasses import dataclass, field

import httpx

from .prompts import REFUSAL, STRICT_SUFFIX, build_messages
from .textutil import content_tokens, sentences


class GenerationError(RuntimeError):
    pass


@dataclass
class Generation:
    text: str
    provider: str
    model: str | None = None
    usage: dict = field(default_factory=dict)


class Generator:
    def __init__(self, settings, http: httpx.Client | None = None):
        self.s = settings
        self.http = http or httpx.Client(timeout=90)

    @property
    def provider(self) -> str:
        return self.s.resolved_llm

    def extractive(self, question: str, pack, provider: str = "extractive", hint: str | None = None) -> Generation:
        """Offline, grounded-by-construction answer; also the safety net used by the pipeline's fallbacks.
        `hint` is the widened search query: sentences are chosen with it, so vocabulary the glossary added can match."""
        return Generation(self._extractive(question, pack, hint), provider)

    def generate(self, question: str, pack, strict: bool = False, hint: str | None = None) -> Generation:
        if self.provider == "extractive":
            return self.extractive(question, pack, hint=hint)
        system, user = build_messages(question, pack.to_prompt_block())
        if strict:                                           # second attempt after a failed grounding check
            system += STRICT_SUFFIX
        if self.provider == "anthropic":
            return self._anthropic(system, user)
        if self.provider == "ollama":
            return self._ollama(system, user)
        raise GenerationError(f"Unknown LLM_PROVIDER '{self.provider}' (use auto, anthropic, ollama or extractive)")

    # ------------------------------------------------------------------------------------------------------------
    def _anthropic(self, system: str, user: str) -> Generation:
        if not self.s.anthropic_api_key:
            raise GenerationError("LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set")
        body = {"model": self.s.anthropic_model, "max_tokens": 700, "system": system,
                "messages": [{"role": "user", "content": user}]}
        if os.getenv("LLM_TEMPERATURE"):                         # optional: 0 gives the most repeatable answers
            body["temperature"] = float(os.environ["LLM_TEMPERATURE"])
        try:
            r = self.http.post("https://api.anthropic.com/v1/messages", json=body,
                               headers={"x-api-key": self.s.anthropic_api_key, "anthropic-version": "2023-06-01"})
            r.raise_for_status()
        except httpx.HTTPStatusError as ex:
            raise GenerationError(f"Anthropic API returned {ex.response.status_code}: {ex.response.text[:300]}") from ex
        except httpx.HTTPError as ex:
            raise GenerationError(f"Could not reach the Anthropic API: {ex}") from ex
        data = r.json()
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()
        return Generation(text, "anthropic", data.get("model", self.s.anthropic_model), data.get("usage", {}))

    def _ollama(self, system: str, user: str) -> Generation:
        try:
            r = self.http.post(f"{self.s.ollama_url}/api/chat", json={
                "model": self.s.ollama_model, "stream": False, "options": {"temperature": 0},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            r.raise_for_status()
        except httpx.HTTPError as ex:
            raise GenerationError(f"Ollama call failed ({ex}). Is it running at {self.s.ollama_url} with "
                                  f"`ollama pull {self.s.ollama_model}` done?") from ex
        data = r.json()
        return Generation(data["message"]["content"].strip(), "ollama", self.s.ollama_model,
                          {"input_tokens": data.get("prompt_eval_count"), "output_tokens": data.get("eval_count")})

    # ------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _extractive(question: str, pack, hint: str | None = None) -> str:
        own = set(content_tokens(question))
        q = own | set(content_tokens(hint or ""))               # glossary terms can match, but the bar stays tied to the real question
        need = max(1, math.ceil(0.34 * len(own)))
        cands = []
        for it in pack.items:
            for s in sentences(it.chunk.text):
                overlap = len(q & set(content_tokens(s)))
                if overlap >= need:
                    cands.append((overlap, it.hit.fused_score, it.ref, s))
        if not cands:
            return REFUSAL
        top = max(c[0] for c in cands)
        best = sorted((c for c in cands if c[0] >= max(need, 0.75 * top)), key=lambda c: (-c[0], -c[1]))[:2]
        best.sort(key=lambda c: (c[2], c[3]))                    # present in source order
        seen, out = set(), []
        for _, _, ref, s in best:
            if s in seen:
                continue
            seen.add(s)
            out.append(f"{s.rstrip('.!?')} [{ref}].")
        return " ".join(out)
