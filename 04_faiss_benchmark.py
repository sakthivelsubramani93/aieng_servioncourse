"""
04 - FAISS index types compared on 100,000 vectors: exact (Flat) vs approximate (HNSW, IVF).

    python 04_faiss_benchmark.py                 # 100k vectors, 384 dims (the size of all-MiniLM-L6-v2 embeddings)
    python 04_faiss_benchmark.py --n 20000       # faster

The vectors are SYNTHETIC (random clusters), so this measures the index structures, not any embedding model.
Recall@10 = fraction of the true 10 nearest neighbours (from the exact Flat index) that the index also returned.
Latency is per single query, the way a web API would call it.
"""
import argparse
import time

import faiss
import numpy as np

from vecsearch.faiss_store import FaissIndex

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=100_000)
ap.add_argument("--dim", type=int, default=384)
ap.add_argument("--queries", type=int, default=200)
ap.add_argument("--clusters", type=int, default=100)
ap.add_argument("--noise", type=float, default=1.0)
args = ap.parse_args()
K = 10


def make(n, seed):
    centers = np.random.default_rng(7).normal(size=(args.clusters, args.dim))
    r = np.random.default_rng(seed)
    x = centers[r.integers(0, args.clusters, n)] + args.noise * r.normal(size=(n, args.dim))
    return (x / np.linalg.norm(x, axis=1, keepdims=True)).astype("float32")


print(f"Generating {args.n:,} vectors x {args.dim} dims (synthetic, {args.clusters} clusters)...")
data, queries = make(args.n, 1), make(args.queries, 2)
rows = []


def timed_queries(idx: FaissIndex) -> float:
    faiss.omp_set_num_threads(1)                    # single-threaded, one query at a time = API-style latency
    t = time.perf_counter()
    for q in queries:
        idx.search_batch(q[None, :], K)
    ms = (time.perf_counter() - t) * 1000 / len(queries)
    faiss.omp_set_num_threads(faiss.omp_get_max_threads())
    return ms


def build(kind, label, **kw):
    idx = FaissIndex(args.dim, kind, **kw)
    t = time.perf_counter()
    idx.add(data)
    return idx, time.perf_counter() - t


def mb(idx):
    return faiss.serialize_index(idx.index).nbytes / 1e6


flat, build_s = build("flat", "Flat")
_, truth = flat.search_batch(queries, K)
rows.append(("Flat (exact)", "-", build_s, timed_queries(flat), 1.0, mb(flat)))

hnsw, build_s = build("hnsw", "HNSW", m=32, ef_construction=100)
for ef in (16, 64, 256):
    hnsw.set_search_effort(ef)
    r = np.mean([len(set(a) & set(b)) / K for a, b in zip(hnsw.search_batch(queries, K)[1], truth)])
    rows.append((f"HNSW M=32", f"efSearch={ef}", build_s if ef == 16 else None, timed_queries(hnsw), r, mb(hnsw)))

nlist = int(np.sqrt(args.n))
ivf, build_s = build("ivf", "IVF", nlist=nlist)
for npb in (1, 8, 32):
    ivf.set_search_effort(npb)
    r = np.mean([len(set(a) & set(b)) / K for a, b in zip(ivf.search_batch(queries, K)[1], truth)])
    rows.append((f"IVF nlist={nlist}", f"nprobe={npb}", build_s if npb == 1 else None, timed_queries(ivf), r, mb(ivf)))

print(f"\n{'index':<18}{'setting':<15}{'build (s)':>10}{'ms/query':>10}{'recall@10':>11}{'size (MB)':>11}{'speedup':>9}")
base = rows[0][3]
for name, setting, b, ms, rec, size in rows:
    print(f"{name:<18}{setting:<15}{('%.1f' % b) if b is not None else '':>10}{ms:>10.2f}{rec:>11.3f}{size:>11.0f}{base / ms:>8.1f}x")

print("""
How to read this
  * Flat checks every vector: perfect recall, but query time grows linearly with the collection size.
  * HNSW and IVF skip most vectors. The 'setting' column is the accuracy/speed knob: raise it and recall goes up, speed goes down.
  * HNSW is typically the fastest at high recall but uses more memory (graph links); IVF is lighter but needs a training pass.
  * Pick the cheapest setting that reaches the recall your application needs; below ~100k vectors, Flat is usually fine.""")
