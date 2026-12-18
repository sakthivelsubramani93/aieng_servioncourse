"""
Metric definitions. Everything here is a plain function of text and numbers, so every score can be checked by hand.

RETRIEVAL (is the right evidence found?)                      judged against `gold_evidence` quotes in the golden set
  relevant chunk      same file (and page, for PDFs) and contains >= 50% of a gold quote's content words
  precision@k         relevant chunks / chunks retrieved
  context recall      gold quotes whose words are >= 80% covered by the union of the retrieved chunks / all gold quotes
  context precision   rank-aware precision (Ragas-style): mean of precision@i over the ranks i holding a relevant chunk,
                      so relevant chunks ranked first score higher than the same chunks ranked last
  hit / MRR           any relevant chunk retrieved / 1 / rank of the first relevant chunk

ANSWER (is the answer good?)
  faithfulness        share of answer sentences supported by the context the model was given (HEURISTIC: word overlap +
                      numbers must appear). Use evalkit.judge for an LLM-as-judge version.
  answer relevancy    cosine similarity between question and answer embeddings (HEURISTIC and weak: see README)
  fact recall         share of the golden `key_facts` present in the answer (this is the correctness check)
  token F1            word-overlap F1 against the expected answer (diagnostic only; it punishes correct paraphrases)
  citation precision  cited chunks that are relevant / cited chunks      citation recall: gold quotes covered by cited chunks
  refusal             unanswerable question refused = correct; answerable question refused = false refusal
"""
import re

import numpy as np

from rag.grounding import is_refusal
from rag.textutil import content_tokens, sentences

REL_THRESHOLD = 0.5       # a chunk is "relevant" if it holds this share of a gold quote's words
COVER_THRESHOLD = 0.8     # a gold quote is "recalled" if the retrieved chunks hold this share of its words
CITE = re.compile(r"\s*\[\d+\]")


def strip_citations(text: str) -> str:
    return CITE.sub("", text).strip()


def norm(text: str) -> str:
    """Lower-case, drop thousands separators and citations, collapse spaces, so '1,000' == '1000'."""
    t = CITE.sub("", text.lower())
    t = re.sub(r"(?<=\d),(?=\d{3})", "", t)
    return re.sub(r"\s+", " ", t).strip()


# ---------------------------------------------------------------------------------------------------------------- retrieval
def _containment(quote_tokens: set, chunk_tokens: set) -> float:
    return len(quote_tokens & chunk_tokens) / len(quote_tokens) if quote_tokens else 0.0


def _same_place(chunk, gold: dict) -> bool:
    if chunk.filename != gold["file"]:
        return False
    return not (gold.get("page") and chunk.page and chunk.page != gold["page"])


def relevant_chunk(chunk, golds: list[dict]) -> bool:
    toks = set(content_tokens(chunk.text))
    return any(_same_place(chunk, g) and _containment(set(content_tokens(g["quote"])), toks) >= REL_THRESHOLD for g in golds)


def covered_quotes(chunks: list, golds: list[dict]) -> list[bool]:
    out = []
    for g in golds:
        union = set()
        for c in chunks:
            if _same_place(c, g):
                union |= set(content_tokens(c.text))
        out.append(_containment(set(content_tokens(g["quote"])), union) >= COVER_THRESHOLD)
    return out


def retrieval_metrics(chunks: list, golds: list[dict]) -> dict:
    """`chunks` in rank order. Only meaningful when the question has gold evidence."""
    flags = [relevant_chunk(c, golds) for c in chunks]
    n_rel = sum(flags)
    prec_at_i, hits = [], 0
    for i, f in enumerate(flags, 1):
        hits += f
        prec_at_i.append(hits / i)
    ctx_prec = (sum(p for p, f in zip(prec_at_i, flags) if f) / n_rel) if n_rel else 0.0
    first = next((i for i, f in enumerate(flags, 1) if f), None)
    cov = covered_quotes(chunks, golds)
    return {"precision": (n_rel / len(chunks)) if chunks else 0.0,
            "recall": (sum(cov) / len(golds)) if golds else None,
            "context_precision": ctx_prec, "hit": bool(n_rel), "rr": (1 / first) if first else 0.0,
            "first_relevant_rank": first, "relevant_flags": flags, "n": len(chunks)}


# ---------------------------------------------------------------------------------------------------------------- answers
def _numbers(text: str) -> set:
    return set(re.findall(r"\d+", norm(text)))


def faithfulness(answer: str, context_chunks: list) -> dict:
    """A claim (answer sentence) is supported if some window of up to 2 consecutive context sentences contains >= 70%
    of its content words AND every number in the claim appears in that window. Refusals have no claims -> score None."""
    if is_refusal(answer):
        return {"score": None, "claims": []}
    windows = []
    for c in context_chunks:
        ss = sentences(c.text)
        for i in range(len(ss)):
            windows.append(" ".join(ss[i:i + 2]))
            windows.append(ss[i])
    claims = [strip_citations(s) for s in sentences(answer)]
    claims = [c for c in claims if len(content_tokens(c)) >= 2]
    results = []
    for claim in claims:
        ct, cn = set(content_tokens(claim)), _numbers(claim)
        best = 0.0
        ok = False
        for w in windows:
            ratio = _containment(ct, set(content_tokens(w)))
            best = max(best, ratio)
            if ratio >= 0.7 and cn <= _numbers(w):
                ok = True
                break
        results.append({"claim": claim, "supported": ok, "best_overlap": round(best, 2)})
    if not results:
        return {"score": None, "claims": []}
    return {"score": sum(r["supported"] for r in results) / len(results), "claims": results}


def fact_recall(answer: str, key_facts: list[str]) -> dict:
    a = norm(answer)
    found = [any(alt.strip().lower() in a for alt in f.split("|")) for f in key_facts]
    return {"score": (sum(found) / len(found)) if found else None,
            "missing": [f for f, ok in zip(key_facts, found) if not ok]}


def token_f1(answer: str, expected: str) -> float:
    a, e = content_tokens(norm(answer)), content_tokens(norm(expected))
    if not a or not e:
        return 0.0
    common = sum(min(a.count(w), e.count(w)) for w in set(a))
    if common == 0:
        return 0.0
    p, r = common / len(a), common / len(e)
    return 2 * p * r / (p + r)


def answer_relevancy(question: str, answer: str, embedder) -> float | None:
    if is_refusal(answer):
        return None
    q, a = embedder.encode([question, strip_citations(answer)])
    return float(max(0.0, np.dot(q, a)))


def citation_metrics(cited_chunks: list, golds: list[dict]) -> dict:
    if not cited_chunks:
        return {"precision": None, "recall": 0.0 if golds else None}
    prec = sum(relevant_chunk(c, golds) for c in cited_chunks) / len(cited_chunks)
    cov = covered_quotes(cited_chunks, golds)
    return {"precision": prec, "recall": (sum(cov) / len(golds)) if golds else None}


def mean(values) -> float | None:
    v = [x for x in values if x is not None]
    return float(np.mean(v)) if v else None
