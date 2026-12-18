"""
Plumbing tests: they check FAISS / Chroma / Pinecone wrappers and the search maths WITHOUT needing the sentence-transformers
model (so they run offline). They prove the machinery is right; they do not judge semantic quality, which depends on the model.

Run:  python tests/test_plumbing.py     (or: pytest)
"""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vecsearch.chroma_store import ChromaStore  # noqa: E402
from vecsearch.data import load_corpus, load_queries, precision_at_k  # noqa: E402
from vecsearch.embedder import HashEmbedder  # noqa: E402
from vecsearch.faiss_store import FaissIndex  # noqa: E402
from vecsearch.keyword import KeywordIndex  # noqa: E402
from vecsearch.pinecone_store import PineconeStore  # noqa: E402


def clustered(n, dim, clusters=40, noise=0.35, seed=0, centers_seed=123):
    """Synthetic 'embeddings': points scattered around cluster centres. Same centres for the same centers_seed."""
    centers = np.random.default_rng(centers_seed).normal(size=(clusters, dim))
    rng = np.random.default_rng(seed)
    x = centers[rng.integers(0, clusters, n)] + noise * rng.normal(size=(n, dim))
    return (x / np.linalg.norm(x, axis=1, keepdims=True)).astype("float32")


def recall(found, truth):
    return float(np.mean([len(set(f) & set(t)) / len(t) for f, t in zip(found, truth)]))


def test_flat_equals_brute_force():
    x, q = clustered(5000, 64), clustered(50, 64, seed=1)
    idx = FaissIndex(64, "flat")
    idx.add(x)
    _, ids = idx.search_batch(q, 10)
    brute = np.argsort(-(q @ x.T), axis=1)[:, :10]
    assert (ids == brute).all()


def test_ann_indexes_have_high_recall():
    # well-separated clusters, like real embeddings where true neighbours are clearly closer than the rest
    x, q = clustered(20000, 64, clusters=300, noise=0.15), clustered(100, 64, clusters=300, noise=0.15, seed=2)
    flat = FaissIndex(64, "flat"); flat.add(x)
    _, truth = flat.search_batch(q, 10)
    hnsw = FaissIndex(64, "hnsw", m=16, ef_construction=100, ef_search=64); hnsw.add(x)
    ivf = FaissIndex(64, "ivf", nlist=64, nprobe=16); ivf.add(x)
    assert recall(hnsw.search_batch(q, 10)[1], truth) >= 0.95
    assert recall(ivf.search_batch(q, 10)[1], truth) >= 0.95


def test_search_effort_knob_trades_accuracy_for_speed():
    # hard data (500 near-equidistant points per cluster): low effort misses neighbours, high effort finds them
    x, q = clustered(20000, 64), clustered(100, 64, seed=2)
    flat = FaissIndex(64, "flat"); flat.add(x)
    _, truth = flat.search_batch(q, 10)
    hnsw = FaissIndex(64, "hnsw", m=16, ef_construction=100); hnsw.add(x)
    hnsw.set_search_effort(16); low = recall(hnsw.search_batch(q, 10)[1], truth)
    hnsw.set_search_effort(1024); high = recall(hnsw.search_batch(q, 10)[1], truth)
    assert low < high and high >= 0.95, (low, high)
    ivf = FaissIndex(64, "ivf", nlist=64); ivf.add(x)
    ivf.set_search_effort(1); low = recall(ivf.search_batch(q, 10)[1], truth)
    ivf.set_search_effort(64); high = recall(ivf.search_batch(q, 10)[1], truth)
    assert low < high and high >= 0.99, (low, high)


def test_save_load_roundtrip():
    emb = HashEmbedder()
    docs = load_corpus()
    idx = FaissIndex(emb.dim, "flat")
    idx.add(emb.encode([d["text"] for d in docs]), docs)
    qv = emb.encode(["docker containers"])
    before = idx.search(qv, 3)
    with tempfile.TemporaryDirectory() as tmp:
        idx.save(tmp)
        after = FaissIndex.load(tmp).search(qv, 3)
    assert before == after and len(before) == 3


def test_min_score_filters_results():
    emb = HashEmbedder()
    docs = load_corpus()
    idx = FaissIndex(emb.dim, "flat")
    idx.add(emb.encode([d["text"] for d in docs]), docs)
    hits = idx.search(emb.encode(["zzz qqq"]), 5, min_score=0.5)
    assert hits == []


def test_chroma_agrees_with_faiss_and_filters():
    emb = HashEmbedder()
    docs = load_corpus()
    vecs = emb.encode([d["text"] for d in docs])
    flat = FaissIndex(emb.dim, "flat"); flat.add(vecs, docs)
    chroma = ChromaStore("test_agree", reset=True)
    chroma.add([d["id"] for d in docs], vecs, [d["text"] for d in docs], [{"topic": d["topic"]} for d in docs])
    assert chroma.count() == len(docs)

    for qd in load_queries():
        qv = emb.encode([qd["query"]])[0]
        f = [p["id"] for _, p in flat.search(qv, 5)]
        c = [p["id"] for _, p in chroma.search(qv, 5)]
        assert len(set(f) & set(c)) >= 4, (qd["query"], f, c)
        fs, cs = flat.search(qv, 1)[0][0], chroma.search(qv, 1)[0][0]
        assert abs(fs - cs) < 1e-3, (fs, cs)               # cosine similarity matches (1 - distance)

    only_pets = chroma.search(emb.encode(["healthy"])[0], 10, where={"topic": "pets"})
    assert only_pets and all(p["topic"] == "pets" for _, p in only_pets)

    chroma.update_text("d00", vecs[0], "Replaced text")
    assert chroma.col.get(ids=["d00"])["documents"][0] == "Replaced text"
    chroma.delete(where={"topic": "pets"})
    assert chroma.count() == len(docs) - 6
    chroma.delete(ids=["d00"])
    assert chroma.count() == len(docs) - 7


def test_chroma_persists_to_disk():
    emb = HashEmbedder()
    with tempfile.TemporaryDirectory() as tmp:
        a = ChromaStore("persist_test", persist_path=tmp, reset=True)
        a.add(["x1"], emb.encode(["hello world"]), ["hello world"], [{"topic": "t"}])
        del a
        b = ChromaStore("persist_test", persist_path=tmp, reset=False)
        assert b.count() == 1


def test_pinecone_wrapper_call_shapes_with_fake_client():
    """No network: a fake client records what PineconeStore sends and returns canned responses."""
    calls = {"created": None, "upserts": [], "queries": []}

    class FakeIndex:
        def upsert(self, vectors, namespace):
            calls["upserts"].append((len(vectors), namespace, vectors[0]))
        def query(self, vector, top_k, include_metadata, namespace, filter):
            calls["queries"].append((top_k, namespace, filter))
            return {"matches": [{"id": "a", "score": 0.91, "metadata": {"topic": "pets"}}]}
        def describe_index_stats(self):
            return {"namespaces": {"docs": {"vector_count": 3}}}

    class FakePC:
        def list_indexes(self): return []
        def create_index(self, **kw): calls["created"] = kw
        def describe_index(self, name): return SimpleNamespace(status={"ready": True})
        def Index(self, name): return FakeIndex()

    store = PineconeStore("t", dim=8, namespace="docs", client=FakePC())
    assert calls["created"]["dimension"] == 8 and calls["created"]["metric"] == "cosine"
    store.upsert([f"id{i}" for i in range(250)], np.random.rand(250, 8), [{"topic": "x"}] * 250)
    assert [n for n, _, _ in calls["upserts"]] == [100, 100, 50]          # batched
    assert set(calls["upserts"][0][2]) == {"id", "values", "metadata"}
    res = store.search(np.random.rand(8), 3, filter={"topic": {"$eq": "pets"}})
    assert res == [(0.91, {"id": "a", "topic": "pets"})]
    assert calls["queries"][0] == (3, "docs", {"topic": {"$eq": "pets"}})
    assert store.wait_until_count(3, timeout=1)


def test_hash_embedder_and_metrics():
    emb = HashEmbedder()
    v = emb.encode(["docker containers package apps", "docker containers package apps", "cherry blossoms in Kyoto"])
    assert np.allclose(np.linalg.norm(v, axis=1), 1.0, atol=1e-5)
    assert np.allclose(v[0], v[1])
    assert float(v[0] @ v[1]) > float(v[0] @ v[2])
    assert precision_at_k(["a", "b", "a"], "a", 3) == 2 / 3


def test_keyword_search_finds_exact_words():
    docs = load_corpus()
    kw = KeywordIndex([d["text"] for d in docs])
    top = kw.search("Kyoto cherry blossoms", 1)[0][1]
    assert "Kyoto" in docs[top]["text"]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok  ", name)
    print("ALL PLUMBING TESTS PASSED")
