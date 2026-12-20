"""Keyword retriever: transparent and deterministic, so the graph behaviour is easy to follow."""
from collections import Counter
from typing import Dict, List, Optional

from day13_workflow.knowledge_base import KNOWLEDGE_BASE
from day13_workflow.state import Document
from day13_workflow.text_utils import stem, stems


class KeywordRetriever:
    def __init__(self, corpus: Optional[List[Dict[str, str]]] = None):
        self.corpus = corpus if corpus is not None else KNOWLEDGE_BASE
        self._index = [
            (doc, Counter(stems(doc["title"])), Counter(stems(doc["text"]))) for doc in self.corpus
        ]

    def search(self, topics: List[str], top_k: int, boost_topics: Optional[List[str]] = None) -> List[Document]:
        """Score documents by topic matches (title hits count double); boosted topics weigh 3x."""
        boost = {stem(t) for t in (boost_topics or [])}
        scored = []
        for order, (doc, title_counts, text_counts) in enumerate(self._index):
            score = 0.0
            for topic in topics:
                ts = stem(topic)
                weight = 3.0 if ts in boost else 1.0
                hit = 0.0
                if title_counts[ts]:
                    hit += 2.0
                if text_counts[ts]:
                    hit += 1.0 + 0.25 * min(text_counts[ts] - 1, 3)
                score += weight * hit
            if score > 0:
                scored.append((score, order, doc))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [
            Document(id=d["id"], title=d["title"], text=d["text"], score=round(s, 2))
            for s, _, d in scored[:top_k]
        ]
