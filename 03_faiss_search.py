"""
03 - Build a semantic search engine with FAISS: embed -> index -> query -> save/load -> add new documents.

    python 03_faiss_search.py "my puppy keeps itching"          # one query
    python 03_faiss_search.py --interactive                     # type queries until you press Enter on an empty line
    python 03_faiss_search.py "docker" --index hnsw --min-score 0.3
"""
import argparse
import time
from pathlib import Path

from vecsearch.data import load_corpus
from vecsearch.embedder import encode_cached, get_embedder
from vecsearch.faiss_store import FaissIndex

ap = argparse.ArgumentParser()
ap.add_argument("query", nargs="?", default="my puppy is constantly itching and biting its skin")
ap.add_argument("--index", choices=["flat", "hnsw", "ivf"], default="flat")
ap.add_argument("-k", type=int, default=5)
ap.add_argument("--min-score", type=float, default=None, help="hide results below this cosine similarity")
ap.add_argument("--interactive", action="store_true")
ap.add_argument("--save", default="outputs/faiss_index", help="folder to save the index into")
args = ap.parse_args()

# STEP 1: embed the documents -------------------------------------------------------------------------------
docs = load_corpus()
emb = get_embedder()
t = time.perf_counter()
vectors = encode_cached(emb, [d["text"] for d in docs])
print(f"[1] embedded {len(docs)} documents with {emb.name} -> matrix {vectors.shape} in {time.perf_counter() - t:.2f}s")

# STEP 2: build the index ----------------------------------------------------------------------------------
n = len(docs)
index = FaissIndex(emb.dim, args.index, nlist=max(1, n // 10), nprobe=4, m=16)
index.add(vectors, docs)
print(f"[2] built a FAISS '{args.index}' index with {len(index)} vectors")

# STEP 3: search -------------------------------------------------------------------------------------------
def show(query: str) -> None:
    t0 = time.perf_counter()
    hits = index.search(emb.encode([query]), args.k, args.min_score)
    ms = (time.perf_counter() - t0) * 1000
    print(f"\nQuery: {query!r}   ({ms:.1f} ms incl. embedding the query)")
    if not hits:
        print("  (nothing above the minimum score)")
    for rank, (score, d) in enumerate(hits, 1):
        print(f"  {rank}. {score:.3f}  [{d['topic']:<11}] {d['text']}")

print("[3] searching")
show(args.query)

# STEP 4: persistence: FAISS saves vectors only, our wrapper saves the documents next to them -------------------
index.save(args.save)
reloaded = FaissIndex.load(args.save)
same = reloaded.search(emb.encode([args.query]), args.k) == index.search(emb.encode([args.query]), args.k)
print(f"\n[4] saved to {Path(args.save).resolve()} and reloaded: identical results = {same}")

# STEP 5: adding documents later (flat/hnsw can grow; an IVF index would need retraining for new data shapes) -----
if args.index != "ivf":
    new = {"id": "new1", "topic": "pets", "text": "Flea collars and monthly spot-on treatments stop dogs from itching."}
    index.add(emb.encode([new["text"]]), [new])
    print(f"[5] added 1 document -> index now has {len(index)} vectors; the same query now returns:")
    show(args.query)

if args.interactive:
    print("\nInteractive mode. Press Enter on an empty line to quit.")
    while True:
        q = input("\nsearch> ").strip()
        if not q:
            break
        show(q)
