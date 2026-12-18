"""
02 - Keyword (lexical, BM25) search vs semantic (embedding) search on the same 48 documents.

    python 02_keyword_vs_semantic.py [--k 3]

Each query has a labelled topic. A hit counts as correct if the retrieved document is of that topic (precision@k).
Many queries are deliberately phrased with different words than the documents ("itching" vs "scratching").
"""
import argparse

import numpy as np

from vecsearch.data import load_corpus, load_queries, precision_at_k
from vecsearch.embedder import encode_cached, get_embedder
from vecsearch.faiss_store import FaissIndex
from vecsearch.keyword import KeywordIndex

ap = argparse.ArgumentParser()
ap.add_argument("--k", type=int, default=3)
k = ap.parse_args().k

docs, queries = load_corpus(), load_queries()
texts = [d["text"] for d in docs]
emb = get_embedder()
index = FaissIndex(emb.dim, "flat")
index.add(encode_cached(emb, texts), docs)
keyword = KeywordIndex(texts)
print(f"Embedder: {emb.name}   corpus: {len(docs)} docs   top-{k} per query\n")

p_kw, p_sem = [], []
for q in queries:
    kw_hits = [docs[i] for s, i in keyword.search(q["query"], k) if s > 0]
    sem_hits = [p for _, p in index.search(emb.encode([q["query"]]), k)]
    p_kw.append(precision_at_k([d["topic"] for d in kw_hits], q["topic"], k) if kw_hits else 0.0)
    p_sem.append(precision_at_k([d["topic"] for d in sem_hits], q["topic"], k))
    mark = lambda d: "OK " if d["topic"] == q["topic"] else "-- "
    print(f"Q: {q['query']!r}   (expected topic: {q['topic']})")
    print(f"  keyword : " + (" | ".join(f"{mark(d)}{d['text'][:48]}" for d in kw_hits[:2]) or "(no word matches at all)"))
    print(f"  semantic: " + " | ".join(f"{mark(d)}{d['text'][:48]}" for d in sem_hits[:2]))
    print()

print("=" * 70)
print(f"Mean precision@{k}   keyword (BM25): {np.mean(p_kw):.2f}    semantic ({emb.name}): {np.mean(p_sem):.2f}")
print("=" * 70)
if emb.name == "hash":
    print("NOTE: EMBEDDER=hash only matches shared words (a cruder version of keyword search), so these scores say nothing about semantic search. Use the real model (the default).\n")

# The Apple problem, end to end ---------------------------------------------------------------------------
print("\nThe 'Apple' problem: one ambiguous word, context decides")
for q in ["apple stock price", "apple pie recipe", "apple"]:
    hits = index.search(emb.encode([q]), 3)
    print(f"\n  query {q!r}")
    for s, d in hits:
        print(f"    {s:.2f} [{d['topic']:<5}] {d['text'][:70]}")
print("\n  A bare 'apple' is genuinely ambiguous: expect a mix of both topics. Adding context resolves it.")
