"""
The RAG pipeline, v1 (hardened):

  question -> validate -> RETRIEVE (hybrid + metadata filters + relevance gate)
           -> [fallback 1: nothing relevant -> widen the search query with the glossary and retry]
           -> no relevant context?  NO-ANSWER with a reason code, closest topics and no LLM call
           -> ASSEMBLE context -> GENERATE (LLM error -> [fallback: extractive answer from the same sources])
           -> CHECK grounding (fail -> [fallback: retry once with a strict prompt -> else extractive answer from the sources])
           -> answer + status + confidence + sources + the list of fallbacks that fired
"""
import time
from dataclasses import replace

from .assembly import assemble
from .generator import Generation, GenerationError, Generator
from .grounding import check_answer, is_refusal, strip_invalid_citations
from .hardening import REASONS, closest_topics, expand_query, load_glossary
from .display import render_markdown
from .prompts import REFUSAL, build_messages

SNIPPET_CHARS = 320
VERSION = "1.0"


def _snippet(text: str) -> str:
    return text if len(text) <= SNIPPET_CHARS else text[:SNIPPET_CHARS].rsplit(" ", 1)[0] + "..."


def hit_to_dict(h) -> dict:
    c = h.chunk
    return {"rank": h.rank, "chunk_id": c.chunk_id, "file": c.filename, "title": c.title, "section": c.section,
            "page": c.page, "relevant": h.relevant, "meta": c.meta,
            "scores": {"vector": round(h.vector_score, 3), "keyword": round(h.keyword_score, 2),
                       "fused": round(h.fused_score, 4), "coverage": round(h.coverage, 2)},
            "text": c.text}


class RAGPipeline:
    def __init__(self, settings, index, embedder, retriever, generator: Generator | None = None, glossary: dict | None = None):
        self.s, self.index, self.embedder, self.retriever = settings, index, embedder, retriever
        self.generator = generator or Generator(settings)
        # The safety net must work whatever the main generator is (an LLM, a test double...): offline extractive answers.
        self._safety_net = Generator(replace(settings, llm_provider="extractive"))
        self.glossary = load_glossary(settings.kb_dir) if glossary is None else glossary
        self.enable_fallbacks = settings.fallbacks

    def retrieve(self, query: str, top_k: int | None = None, mode: str = "hybrid", files: list[str] | None = None,
                 where: dict | None = None) -> dict:
        t = time.perf_counter()
        hits = self.retriever.retrieve(query, top_k, mode, files, where)
        return {"query": query, "mode": mode, "filters": where, "took_ms": round((time.perf_counter() - t) * 1000, 1),
                "any_relevant": any(h.relevant for h in hits), "results": [hit_to_dict(h) for h in hits]}

    # ------------------------------------------------------------------------------------------------------------
    def _no_answer(self, question: str, reason: str, *, topics: list, where, files, t0: float, used: list, retrieval: dict,
                   search_query: str | None = None, warnings: list | None = None, provider: str = "gate", context=None) -> dict:
        message = REASONS[reason]
        if reason == "NOT_IN_SELECTED_SCOPE" and where:
            message += f" (filters: {', '.join(f'{k}={v}' for k, v in where.items())})"
        out = {"question": question, "answer": REFUSAL, "status": "no_answer", "reason": reason, "answerable": False,
               "confidence": None, "fallbacks_used": used, "search_query": search_query,
               "no_answer": {"reason": reason, "message": message, "closest_topics": topics},
               "citations": context or [], "sources": [], "filters": where,
               "grounding": {"refused": True, "passed": True, "citations_used": [], "invalid_citations": [],
                             "uncited_sentences": [], "unsupported_sentences": [], "supported_ratio": None},
               "retrieval": retrieval, "warnings": warnings or [],
               "provider": {"name": provider, "model": None, "usage": {}},
               "timings_ms": {"total": round((time.perf_counter() - t0) * 1000, 1)}}
        out["display"] = render_markdown(out)
        return out

    def ask(self, question: str, *, top_k: int | None = None, mode: str = "hybrid", files: list[str] | None = None,
            where: dict | None = None, fallback: bool | None = None, debug: bool = False) -> dict:
        t0 = time.perf_counter()
        fb = self.enable_fallbacks if fallback is None else fallback
        question = question.strip()
        k = top_k or self.s.top_k
        used: list[str] = []
        warnings: list[str] = []
        empty_retrieval = {"mode": mode, "retrieved": 0, "used_in_context": 0, "gate_passed": False, "dropped": [], "best_vector_score": 0.0}
        if len(question) < 3:
            return self._no_answer(question, "EMPTY_QUESTION", topics=[], where=where, files=files, t0=t0, used=used, retrieval=empty_retrieval)

        # ---- 1. retrieve (+ filters) -------------------------------------------------------------------------
        hits = self.retriever.retrieve(question, k, mode, files, where)       # ValueError for unknown filter keys: caller's mistake
        pack = assemble(hits, budget_tokens=self.s.context_token_budget, max_chunks=k)
        search_query = question

        # ---- fallback 1: widen the search query with document vocabulary --------------------------------------
        if not pack.items and fb:
            wider = expand_query(question, self.glossary)
            if wider != question:
                hits2 = self.retriever.retrieve(wider, k, mode, files, where)
                pack2 = assemble(hits2, budget_tokens=self.s.context_token_budget, max_chunks=k)
                if pack2.items:
                    hits, pack, search_query = hits2, pack2, wider
                    used.append("query_expansion")
        t1 = time.perf_counter()

        retrieval = {"mode": mode, "retrieved": len(hits), "used_in_context": len(pack.items), "gate_passed": bool(pack.items),
                     "dropped": pack.dropped, "best_vector_score": round(max((h.vector_score for h in hits), default=0.0), 3)}

        # ---- 2. nothing relevant: explain WHY and what is nearby, without calling the model --------------------
        if not pack.items:
            scoped = bool(where or files)
            if scoped and not self.index.filter_mask(files, where).any():
                reason, topics = "FILTER_EXCLUDED_ALL", []
            else:
                wide = self.retriever.retrieve(search_query, 5, mode)         # same question, no filters
                if scoped and any(h.relevant for h in wide):
                    reason, topics = "NOT_IN_SELECTED_SCOPE", closest_topics([h for h in wide if h.relevant])
                else:
                    reason, topics = "NO_RELEVANT_CONTEXT", closest_topics(hits or wide)
            return self._no_answer(question, reason, topics=topics, where=where, files=files, t0=t0, used=used,
                                   retrieval=retrieval, search_query=None if search_query == question else search_query)

        # ---- 3. generate (with a safety net for LLM outages) --------------------------------------------------
        hint = search_query if search_query != question else None
        try:
            gen = self.generator.generate(question, pack, hint=hint)
        except GenerationError as ex:
            if not fb:
                raise
            gen = self._safety_net.extractive(question, pack, "extractive_fallback", hint)
            used.append("extractive_on_llm_error")
            warnings.append(f"LLM call failed, answered from the sources directly: {str(ex)[:160]}")
        grounding = check_answer(gen.text, pack)

        # ---- fallback 2: answer failed the grounding check -> strict retry -> extractive answer ---------------
        if fb and not grounding["refused"] and not grounding["passed"] and gen.provider not in ("extractive", "extractive_fallback"):
            try:
                retry = self.generator.generate(question, pack, strict=True, hint=hint)
                g2 = check_answer(retry.text, pack)
                if g2["passed"] or g2["refused"]:
                    gen, grounding = retry, g2
                    used.append("strict_retry")
            except GenerationError:
                pass
            if not grounding["refused"] and not grounding["passed"]:
                gen = self._safety_net.extractive(question, pack, "extractive_fallback", hint)
                grounding = check_answer(gen.text, pack)
                used.append("extractive_fallback")
        t3 = time.perf_counter()

        # ---- fallback 3 (offline mode only): the extractive answerer matches words, so give it the glossary vocabulary ----
        if fb and grounding["refused"] and gen.provider == "extractive" and hint is None:
            wider = expand_query(question, self.glossary)
            if wider != question:
                retry = self._safety_net.extractive(question, pack, hint=wider)
                g2 = check_answer(retry.text, pack)
                if not g2["refused"]:
                    gen, grounding, search_query = retry, g2, wider
                    used.append("answer_expansion")

        # ---- 4. the model itself said "not in the sources" ------------------------------------------------------
        citations = self._citations(pack, grounding)
        if grounding["refused"]:
            return self._no_answer(question, "MODEL_DECLINED", topics=closest_topics([it.hit for it in pack.items]), where=where,
                                   files=files, t0=t0, used=used, retrieval=retrieval, provider=gen.provider, warnings=warnings,
                                   search_query=None if search_query == question else search_query, context=citations)

        valid = {it.ref for it in pack.items}
        answer = strip_invalid_citations(gen.text, valid)
        sources = [c for c in citations if c["cited_in_answer"]]
        out = {
            "question": question, "answer": answer, "status": "answered", "reason": None, "answerable": True,
            "confidence": self._confidence(pack, grounding, used), "fallbacks_used": used,
            "search_query": None if search_query == question else search_query, "no_answer": None,
            "citations": citations, "sources": sources, "filters": where,
            "grounding": {k_: v for k_, v in grounding.items() if k_ != "evidence"},
            "retrieval": retrieval, "warnings": warnings,
            "provider": {"name": gen.provider, "model": gen.model, "usage": gen.usage},
            "timings_ms": {"retrieve": round((t1 - t0) * 1000, 1), "generate_and_check": round((t3 - t1) * 1000, 1),
                           "total": round((t3 - t0) * 1000, 1)},
        }
        out["display"] = render_markdown(out)
        if debug:
            system, user = build_messages(question, pack.to_prompt_block())
            out["debug"] = {"system_prompt": system, "user_prompt": user, "context_tokens_estimate": pack.tokens,
                            "all_hits": [hit_to_dict(h) for h in hits]}
        return out

    # ------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _citations(pack, grounding) -> list[dict]:
        used = set(grounding["citations_used"])
        evidence = grounding.get("evidence", {})
        return [{
            "ref": it.ref, "cited_in_answer": it.ref in used, "chunk_id": it.chunk.chunk_id, "file": it.chunk.filename,
            "title": it.chunk.title, "section": it.chunk.section, "page": it.chunk.page,
            "doc_type": it.chunk.meta.get("doc_type"), "department": it.chunk.meta.get("department"),
            "updated": it.chunk.meta.get("updated"), "url": f"/chunks/{it.chunk.chunk_id}",
            "scores": {"vector": round(it.hit.vector_score, 3), "keyword": round(it.hit.keyword_score, 2),
                       "fused": round(it.hit.fused_score, 4)},
            "evidence": evidence.get(it.ref), "snippet": _snippet(it.chunk.text),
        } for it in pack.items]

    def _confidence(self, pack, grounding, used: list[str]) -> str:
        """Explainable, not calibrated: high = verified answer from a chunk that passes BOTH gate signals, no fallback needed;
        low = a safety-net fallback produced it or the grounding check failed; medium = everything in between."""
        if not grounding["passed"] or "extractive_fallback" in used or "extractive_on_llm_error" in used:
            return "low"
        cited = [it.hit for it in pack.items if it.ref in set(grounding["citations_used"])] or [pack.items[0].hit]
        both = any(h.vector_score >= self.s.min_vector_score and h.coverage >= self.s.min_coverage for h in cited)
        return "high" if both and not used else "medium"
