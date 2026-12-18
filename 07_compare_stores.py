"""
07 - Same embeddings, same queries, different stores: FAISS vs Chroma (and Pinecone if you have a key).

    python 07_compare_stores.py [--pinecone]

Because all stores hold the SAME vectors and use cosine similarity, their top results should agree. The differences
are in what surrounds the search: persistence, filters, updates, hosting, scale and cost (see the table at the end).
"""
import argparse
import os
import time

import numpy as np

from vecsearch.chroma_store import ChromaStore
from vecsearch.data import load_corpus, load_queries, precision_at_k
from vecsearch.embedder import encode_cached, get_embedder
from vecsearch.faiss_store import FaissIndex

ap = argparse.ArgumentParser()
ap.add_argument("--pinecone", action="store_true", help="also test Pinecone (needs PINECONE_API_KEY; creates and deletes an index)")
args = ap.parse_args()

emb, docs, queries = get_embedder(), load_corpus(), load_queries()
vecs = encode_cached(emb, [d["text"] for d in docs])

stores = {}
faiss_idx = FaissIndex(emb.dim, "flat"); faiss_idx.add(vecs, docs)
stores["FAISS"] = lambda qv, k: faiss_idx.search(qv, k)
chroma = ChromaStore("compare", reset=True)
chroma.add([d["id"] for d in docs], vecs, [d["text"] for d in docs], [{"topic": d["topic"]} for d in docs])
stores["Chroma"] = lambda qv, k: chroma.search(qv[0], k)

pine = None
if args.pinecone:
    if not os.getenv("PINECONE_API_KEY"):
        raise SystemExit("--pinecone needs PINECONE_API_KEY")
    from vecsearch.pinecone_store import PineconeStore
    pine = PineconeStore("day8-compare", dim=emb.dim, namespace="docs")
    pine.upsert([d["id"] for d in docs], vecs, [{"topic": d["topic"]} for d in docs])
    pine.wait_until_count(len(docs))
    stores["Pinecone"] = lambda qv, k: pine.search(qv[0], k)

try:
    print(f"Embedder: {emb.name} | {len(docs)} docs | {len(queries)} queries | stores: {', '.join(stores)}\n")
    agree = {n: [] for n in stores}
    prec = {n: [] for n in stores}
    lat = {n: [] for n in stores}
    for q in queries:
        qv = emb.encode([q["query"]])
        results = {}
        for name, fn in stores.items():
            t = time.perf_counter()
            results[name] = fn(qv, 5)
            lat[name].append((time.perf_counter() - t) * 1000)
        ref = [p["id"] for _, p in results["FAISS"]]
        for name, res in results.items():
            ids = [p["id"] for _, p in res]
            agree[name].append(len(set(ids) & set(ref)) / 5)
            topics = [p["topic"] for _, p in res]
            prec[name].append(precision_at_k(topics, q["topic"], 3))
        tops = " | ".join(f"{n}: {results[n][0][1]['id']}" for n in stores)
        print(f"{q['query'][:58]:<60} top-1 -> {tops}")

    print(f"\n{'store':<10}{'top-5 overlap with FAISS':>26}{'precision@3':>13}{'ms/query':>11}")
    for n in stores:
        print(f"{n:<10}{np.mean(agree[n]):>26.2f}{np.mean(prec[n]):>13.2f}{np.mean(lat[n]):>11.2f}")
    if pine:
        print("(Pinecone latency includes a network round trip to the cloud)")
finally:
    if pine:
        pine.delete_index()

print("""
Choosing a store
  FAISS     library       fastest to start, runs in your process, full control of index types. You build persistence,
                          metadata filtering and updates yourself. Great for experiments, batch jobs, research.
  Chroma    embedded DB   adds documents, metadata filters, update/delete and disk persistence in one pip install.
                          Great for prototypes and small-to-medium apps, runs in-process or as a server.
  Pinecone  managed cloud nothing to host or tune, scales out, namespaces and filters, pay-as-you-go. Needs internet,
                          an account and a cost budget. Great when you do not want to operate infrastructure.
  (Day 7's Qdrant sits between Chroma and Pinecone: self-hosted server with strong filtering, also available as a cloud service.)""")
