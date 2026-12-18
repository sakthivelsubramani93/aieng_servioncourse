"""
The RAG pipeline end to end:

  question -> RETRIEVE (hybrid search + relevance gate) -> ASSEMBLE context (dedupe, budget, numbering)
           -> GENERATE (grounding prompt; or refuse early if nothing relevant) -> CHECK grounding -> answer + citations
"""
import time

from .assembly import assemble
from .generator import Generation, Generator
from .grounding import check_answer, strip_invalid_citations
from .prompts import REFUSAL, build_messages

SNIPPET_CHARS = 320


def _snippet(text: str) -> str:
    return text if len(text) <= SNIPPET_CHARS else text[:SNIPPET_CHARS].rsplit(" ", 1)[0] + "..."


def hit_to_dict(h) -> dict:
    c = h.chunk
    return {"rank": h.rank, "chunk_id": c.chunk_id, "file": c.filename, "title": c.title, "section": c.section,
            "page": c.page, "relevant": h.relevant,
            "scores": {"vector": round(h.vector_score, 3), "keyword": round(h.keyword_score, 2),
                       "fused": round(h.fused_score, 4), "coverage": round(h.coverage, 2)},
            "text": c.text}


class RAGPipeline:
    def __init__(self, settings, index, embedder, retriever, generator: Generator | None = None):
        self.s, self.index, self.embedder, self.retriever = settings, index, embedder, retriever
        self.generator = generator or Generator(settings)

    def retrieve(self, query: str, top_k: int | None = None, mode: str = "hybrid", files: list[str] | None = None) -> dict:
        t = time.perf_counter()
        hits = self.retriever.retrieve(query, top_k, mode, files)
        return {"query": query, "mode": mode, "took_ms": round((time.perf_counter() - t) * 1000, 1),
                "any_relevant": any(h.relevant for h in hits), "results": [hit_to_dict(h) for h in hits]}

    def ask(self, question: str, *, top_k: int | None = None, mode: str = "hybrid",
            files: list[str] | None = None, debug: bool = False) -> dict:
        t0 = time.perf_counter()
        k = top_k or self.s.top_k
        hits = self.retriever.retrieve(question, k, mode, files)
        t1 = time.perf_counter()
        pack = assemble(hits, budget_tokens=self.s.context_token_budget, max_chunks=k)
        t2 = time.perf_counter()

        gate_passed = bool(pack.items)
        if not gate_passed:                                      # nothing relevant: refuse WITHOUT calling the model
            gen = Generation(REFUSAL, "gate")
            grounding = {"refused": True, "passed": True, "citations_used": [], "invalid_citations": [],
                         "uncited_sentences": [], "unsupported_sentences": [], "supported_ratio": None, "evidence": {}}
        else:
            gen = self.generator.generate(question, pack)
            grounding = check_answer(gen.text, pack)
        t3 = time.perf_counter()

        valid = {it.ref for it in pack.items}
        answer = strip_invalid_citations(gen.text, valid)
        used = set(grounding["citations_used"])
        citations = [{
            "ref": it.ref, "cited_in_answer": it.ref in used,
            "chunk_id": it.chunk.chunk_id, "file": it.chunk.filename, "title": it.chunk.title,
            "section": it.chunk.section, "page": it.chunk.page,
            "scores": {"vector": round(it.hit.vector_score, 3), "keyword": round(it.hit.keyword_score, 2),
                       "fused": round(it.hit.fused_score, 4)},
            "evidence": grounding["evidence"].get(it.ref), "snippet": _snippet(it.chunk.text),
        } for it in pack.items]

        out = {
            "question": question,
            "answer": answer,
            "answerable": not grounding["refused"],
            "citations": citations,
            "grounding": {k: v for k, v in grounding.items() if k != "evidence"},
            "retrieval": {"mode": mode, "retrieved": len(hits), "used_in_context": len(pack.items),
                          "gate_passed": gate_passed, "dropped": pack.dropped,
                          "best_vector_score": round(max((h.vector_score for h in hits), default=0.0), 3)},
            "provider": {"name": gen.provider, "model": gen.model, "usage": gen.usage},
            "timings_ms": {"retrieve": round((t1 - t0) * 1000, 1), "assemble": round((t2 - t1) * 1000, 1),
                           "generate_and_check": round((t3 - t2) * 1000, 1), "total": round((t3 - t0) * 1000, 1)},
        }
        if debug:
            system, user = build_messages(question, pack.to_prompt_block())
            out["debug"] = {"system_prompt": system, "user_prompt": user, "context_tokens_estimate": pack.tokens,
                            "all_hits": [hit_to_dict(h) for h in hits]}
        return out
