"""Deterministic evaluation metrics (Steps 2 & 4 offline counterparts of the Ragas metrics).

retrieval  : hit@k, recall@k, precision@k, MRR              (vs. reference_doc_ids)
context    : fact_recall  ~ Ragas context_recall            (key facts present in retrieved text)
answer     : fact_coverage ~ answer correctness             (key facts present in the answer)
groundedness: share of answer sentences supported by context ~ Ragas faithfulness (lexical proxy)

LIMITATION: lexical metrics cannot judge paraphrases or logic. They are fast, free and reproducible
(ideal for CI/regression), but must be complemented by LLM judges (Ragas) and human review.
"""
from __future__ import annotations

from .text import content_terms, normalize, split_sentences


def retrieval_metrics(retrieved_doc_ids: list[str], reference_ids: list[str]) -> dict:
    ref = set(reference_ids)
    uniq = set(retrieved_doc_ids)
    first = next((i for i, d in enumerate(retrieved_doc_ids, 1) if d in ref), None)
    return {
        "hit": float(bool(ref & uniq)),
        "recall": len(ref & uniq) / len(ref) if ref else 1.0,
        "precision": (sum(d in ref for d in retrieved_doc_ids) / len(retrieved_doc_ids)) if retrieved_doc_ids else 0.0,
        "mrr": 1.0 / first if first else 0.0,
    }


def fact_coverage(text: str, key_facts: list[str]) -> float:
    if not key_facts:
        return 1.0
    t = normalize(text)
    return sum(normalize(f) in t for f in key_facts) / len(key_facts)


def groundedness(answer: str, contexts: list[str], support_threshold: float = 0.7) -> dict:
    """Sentence is 'supported' if >= threshold of its content terms occur in the retrieved context
    and every number it states also occurs there."""
    from .generator import is_abstain

    if is_abstain(answer):
        return {"score": 1.0, "unsupported": [], "abstained": True}  # makes no claims
    ctx_terms = set(content_terms(" ".join(contexts)))
    sents = split_sentences(answer)
    if not sents:
        return {"score": 0.0, "unsupported": [], "abstained": False}
    unsupported = []
    for s in sents:
        terms = content_terms(s)
        if not terms:
            continue
        support = sum(t in ctx_terms for t in terms) / len(terms)
        # numbers are the riskiest claims: ONE unsupported number is enough to flag the sentence
        bad_number = any(t[0].isdigit() and t not in ctx_terms for t in terms)
        if support < support_threshold or bad_number:
            unsupported.append(s)
    return {"score": round(1 - len(unsupported) / len(sents), 4), "unsupported": unsupported, "abstained": False}
