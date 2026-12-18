"""
Context assembly: turn ranked hits into the <sources> block of the prompt.

  1. keep only hits that passed the relevance gate
  2. drop near-duplicates (overlapping chunks repeat text and waste the budget)
  3. stop at the token budget / max chunk count (everything dropped is recorded with a reason)
  4. order for the READER: documents by best rank, chunks in reading order inside a document
  5. number the sources 1..n; these numbers are the citation handles ([1], [2], ...) the model must use
The text placed in the prompt has '<' and '>' escaped so a document cannot close the <source> tag and inject instructions.
"""
from dataclasses import dataclass, field

from .textutil import content_tokens, estimate_tokens


@dataclass
class ContextItem:
    ref: int
    hit: object

    @property
    def chunk(self):
        return self.hit.chunk


@dataclass
class ContextPack:
    items: list[ContextItem] = field(default_factory=list)
    dropped: list[dict] = field(default_factory=list)
    tokens: int = 0

    def by_ref(self, ref: int) -> ContextItem | None:
        return next((it for it in self.items if it.ref == ref), None)

    def to_prompt_block(self) -> str:
        parts = []
        for it in self.items:
            c = it.chunk
            attrs = f'id="{it.ref}" file="{_esc(c.filename)}" section="{_esc(c.section)}"' + (f' page="{c.page}"' if c.page else "")
            parts.append(f"<source {attrs}>\n{_esc(c.text)}\n</source>")
        return "<sources>\n" + "\n".join(parts) + "\n</sources>"


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "'")


def assemble(hits, *, budget_tokens: int = 1200, max_chunks: int = 4, dup_threshold: float = 0.8) -> ContextPack:
    pack, kept, kept_tokens = ContextPack(), [], []
    for h in hits:
        c = h.chunk
        if not h.relevant:
            pack.dropped.append({"chunk_id": c.chunk_id, "reason": "below relevance gate"})
            continue
        toks = set(content_tokens(c.text))
        dup = next((k.chunk.chunk_id for k, kt in zip(kept, kept_tokens)
                    if toks and kt and len(toks & kt) / len(toks | kt) >= dup_threshold), None)
        if dup:
            pack.dropped.append({"chunk_id": c.chunk_id, "reason": f"near-duplicate of {dup}"})
            continue
        cost = estimate_tokens(c.text) + 25                      # +25 for the <source ...> wrapper
        if len(kept) >= max_chunks:
            pack.dropped.append({"chunk_id": c.chunk_id, "reason": "max chunks reached"})
            continue
        if pack.tokens + cost > budget_tokens and kept:
            pack.dropped.append({"chunk_id": c.chunk_id, "reason": "over token budget"})
            continue
        kept.append(h)
        kept_tokens.append(toks)
        pack.tokens += cost

    best_rank = {}
    for h in kept:
        best_rank[h.chunk.doc_id] = min(best_rank.get(h.chunk.doc_id, 99), h.rank)
    kept.sort(key=lambda h: (best_rank[h.chunk.doc_id], h.chunk.doc_id, h.chunk.position))
    pack.items = [ContextItem(i, h) for i, h in enumerate(kept, 1)]
    return pack
