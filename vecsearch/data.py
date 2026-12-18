import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def load_corpus() -> list[dict]:
    """48 short documents, 6 per topic: tech, food, health, finance, travel, sports, pets, programming."""
    return json.loads((DATA / "corpus.json").read_text())


def load_queries() -> list[dict]:
    """12 labelled queries; `topic` is the topic of the document(s) that should come back."""
    return json.loads((DATA / "queries.json").read_text())


def precision_at_k(retrieved_topics: list[str], expected: str, k: int = 3) -> float:
    top = retrieved_topics[:k]
    return sum(t == expected for t in top) / max(len(top), 1)
