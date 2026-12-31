"""Small BM25 retriever over data/knowledge."""

import math
import re
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def search(query, k=2, min_score=0.5):
    docs = []
    for path in sorted((DATA / "knowledge").glob("*.md")):
        body = path.read_text().split("\n\n", 1)[1].strip()
        docs.append((path.name, body, Counter(tokens(path.stem + " " + body))))
    if not docs:
        raise FileNotFoundError("knowledge base is empty")
    average = sum(sum(d[2].values()) for d in docs) / len(docs)
    hits = []
    for name, body, counts in docs:
        score = 0.0
        for term in set(tokens(query)):
            seen = sum(term in d[2] for d in docs)
            if counts[term]:
                idf = math.log(1 + (len(docs) - seen + 0.5) / (seen + 0.5))
                norm = 1.5 * (0.25 + 0.75 * sum(counts.values()) / average)
                score += idf * counts[term] * 2.5 / (counts[term] + norm)
        if score >= min_score:
            hits.append({"source": name, "text": body, "score": round(score, 3)})
    return sorted(hits, key=lambda h: -h["score"])[:k]
