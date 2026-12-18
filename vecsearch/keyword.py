"""
Lexical (keyword) search with BM25: scores documents by shared words, weighted by rarity. No notion of meaning.
To be a fair baseline it does what standard search engines do: lower-case, drop stopwords ("the", "to"), light stemming
("markets" ~ "market"). It still cannot connect "itching" to "scratching" or "luggage" to "baggage".
"""
from rank_bm25 import BM25Okapi

from .embedder import _tokens as _tok


class KeywordIndex:
    def __init__(self, texts: list[str]):
        self.bm25 = BM25Okapi([_tok(t) for t in texts])

    def search(self, query: str, k: int = 3) -> list[tuple[float, int]]:
        scores = self.bm25.get_scores(_tok(query))
        order = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        return [(float(scores[i]), i) for i in order]
