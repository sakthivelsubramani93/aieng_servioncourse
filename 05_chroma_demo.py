"""
05 - Chroma: a vector DATABASE (vectors + documents + metadata, with filters, updates, deletes and persistence).

    python 05_chroma_demo.py
"""
import shutil
from pathlib import Path

from vecsearch.chroma_store import ChromaStore
from vecsearch.data import load_corpus
from vecsearch.embedder import encode_cached, get_embedder

emb = get_embedder()
docs = load_corpus()
vecs = encode_cached(emb, [d["text"] for d in docs])
path = Path("outputs/chroma_db")
shutil.rmtree(path, ignore_errors=True)

# 1. Create + add: ids, embeddings, the original text, and metadata that we can filter on --------------------------
store = ChromaStore("day8_docs", persist_path=str(path), reset=True)
store.add([d["id"] for d in docs], vecs, [d["text"] for d in docs], [{"topic": d["topic"]} for d in docs])
print(f"1) added {store.count()} documents to a persistent Chroma collection at {path}/")


def show(title, hits):
    print(f"\n{title}")
    for s, p in hits:
        print(f"   {s:.3f}  [{p['topic']:<11}] {p['text'][:75]}")


# 2. Plain semantic search -------------------------------------------------------------------------------------
q = emb.encode(["apple"])[0]
show("2) query 'apple', no filter (ambiguous word -> mixed topics)", store.search(q, 4))

# 3. Metadata filters: similarity search RESTRICTED to documents matching a condition ------------------------------
show("3a) same query, only topic == 'food'", store.search(q, 3, where={"topic": "food"}))
show("3b) same query, only topic == 'tech'", store.search(q, 3, where={"topic": "tech"}))
show("3c) topic in ['health', 'sports']", store.search(emb.encode(["getting fitter"])[0], 3,
                                                       where={"topic": {"$in": ["health", "sports"]}}))

# 4. Update and delete -------------------------------------------------------------------------------------------
store.update_text("d00", emb.encode(["Apple is hiring chip designers."])[0], "Apple is hiring chip designers.")
print("\n4) updated d00 ->", store.col.get(ids=["d00"])["documents"][0])
store.delete(where={"topic": "pets"})
print(f"   deleted all 'pets' documents -> {store.count()} left")

# 5. Persistence: open the folder again as if the program had restarted ------------------------------------------------
del store
again = ChromaStore("day8_docs", persist_path=str(path), reset=False)
print(f"\n5) re-opened from disk: {again.count()} documents still there")
print("\nChroma vs FAISS: Chroma adds the 'database' parts (metadata, filters, updates, persistence) around a vector index.")
