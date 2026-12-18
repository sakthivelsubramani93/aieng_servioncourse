"""
Post-generation grounding checks. Never trust a generated answer just because the prompt told the model to behave.

For every sentence of the answer we check:
  * does it cite a source at all?                      (uncited claims are flagged)
  * do the cited ids exist in this answer's context?   (invented citations are flagged and removed)
  * is the sentence actually supported by what it cites?  Lexical test: most of its content words, and ALL of its numbers,
    must appear in the cited chunk(s). This catches "30 days" when the source says "25 days".

HONEST LIMITS: this is a cheap, deterministic heuristic. It catches invented citations, missing citations and wrong numbers,
but it cannot detect a fluent sentence that reuses the right words with the wrong meaning. For that, use an LLM judge or an
NLI model (see README, "Going further").
"""
import re

from .prompts import REFUSAL
from .textutil import content_tokens, sentences

CITE = re.compile(r"\[(\d+)\]")
SUPPORT_THRESHOLD = 0.6
_REFUSAL_CORE = re.sub(r"[^a-z ]", "", REFUSAL.lower())


def is_refusal(answer: str) -> bool:
    norm = re.sub(r"[^a-z ]", "", answer.lower().replace("\u2019", "'"))
    return _REFUSAL_CORE in norm


def strip_invalid_citations(answer: str, valid_refs: set[int]) -> str:
    return CITE.sub(lambda m: m.group(0) if int(m.group(1)) in valid_refs else "", answer).replace("  ", " ")


def check_answer(answer: str, pack) -> dict:
    valid = {it.ref for it in pack.items}
    refused = is_refusal(answer)
    cited_all, invalid_all, uncited, unsupported, scores = set(), set(), [], [], []
    evidence: dict[int, str] = {}
    best_ev: dict[int, tuple[float, str]] = {}

    if not refused:
        for sent in sentences(answer):
            refs = [int(r) for r in CITE.findall(sent)]
            body = CITE.sub("", sent).strip(" \t-*•")
            toks = content_tokens(body)
            if len(toks) < 3:                                    # too short to be a factual claim ("Yes.", headers)
                continue
            good = [r for r in refs if r in valid]
            cited_all.update(good)
            invalid_all.update(r for r in refs if r not in valid)
            if not good:
                uncited.append(sent)
                continue
            src_tokens = set()
            for r in good:
                src_tokens |= set(content_tokens(pack.by_ref(r).chunk.text))
            s_tokens = set(toks)
            support = len(s_tokens & src_tokens) / len(s_tokens)
            missing_numbers = sorted(t for t in s_tokens if t.isdigit() and t not in src_tokens)
            scores.append(support)
            if support < SUPPORT_THRESHOLD or missing_numbers:
                unsupported.append({"sentence": sent, "cites": good, "support": round(support, 2),
                                    "numbers_not_in_source": missing_numbers})
            for r in good:                                       # evidence = the source sentence that best matches this claim
                for src_sent in sentences(pack.by_ref(r).chunk.text):
                    sc = len(s_tokens & set(content_tokens(src_sent))) / max(1, len(s_tokens))
                    if sc > best_ev.get(r, (0.0, ""))[0]:
                        best_ev[r] = (sc, src_sent)
    evidence = {r: s for r, (_, s) in best_ev.items()}
    passed = refused or (bool(cited_all) and not invalid_all and not uncited and not unsupported)
    return {
        "refused": refused,
        "citations_used": sorted(cited_all),
        "invalid_citations": sorted(invalid_all),
        "uncited_sentences": uncited,
        "unsupported_sentences": unsupported,
        "supported_ratio": round(sum(s >= SUPPORT_THRESHOLD for s in scores) / len(scores), 2) if scores else None,
        "passed": passed,
        "evidence": evidence,
    }
