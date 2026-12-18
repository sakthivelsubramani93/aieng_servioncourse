"""
06 - Pinecone: a managed, serverless cloud vector database. Needs a (free) account.

    export PINECONE_API_KEY=...        # https://app.pinecone.io -> API Keys     (Windows: set PINECONE_API_KEY=...)
    python 06_pinecone_demo.py [--keep]

Without a key this script just explains the setup and exits. The demo creates an index called 'day8-demo'
(serverless, aws us-east-1), uploads the corpus, queries it with and without a metadata filter, then deletes the index
(unless --keep) so nothing keeps running on your account.
"""
import argparse
import os
import sys

from vecsearch.data import load_corpus
from vecsearch.embedder import encode_cached, get_embedder
from vecsearch.pinecone_store import PineconeStore

ap = argparse.ArgumentParser()
ap.add_argument("--keep", action="store_true", help="do not delete the index at the end")
args = ap.parse_args()

if not os.getenv("PINECONE_API_KEY"):
    print("PINECONE_API_KEY is not set, so the cloud demo is skipped.\n"
          "  1. Create a free account at https://app.pinecone.io and copy an API key\n"
          "  2. export PINECONE_API_KEY=your-key\n"
          "  3. python 06_pinecone_demo.py\n"
          "The code that would run is in vecsearch/pinecone_store.py (and is unit-tested against a fake client).")
    sys.exit(0)

emb = get_embedder()
docs = load_corpus()
vecs = encode_cached(emb, [d["text"] for d in docs])

print(f"Creating/connecting to index 'day8-demo' (dimension {emb.dim}, cosine)... this takes a few seconds")
store = PineconeStore("day8-demo", dim=emb.dim, namespace="docs")
try:
    store.upsert([d["id"] for d in docs], vecs, [{"topic": d["topic"], "text": d["text"]} for d in docs])
    print(f"Upserted {len(docs)} records; waiting for them to become searchable (eventual consistency)...")
    print("  visible:", store.wait_until_count(len(docs)))

    q = emb.encode(["my puppy is constantly itching and biting its skin"])[0]
    print("\nQuery without filter:")
    for s, m in store.search(q, 3):
        print(f"  {s:.3f} [{m['topic']:<11}] {m['text'][:70]}")
    print("\nSame query, filter topic == 'health':")
    for s, m in store.search(q, 3, filter={"topic": {"$eq": "health"}}):
        print(f"  {s:.3f} [{m['topic']:<11}] {m['text'][:70]}")
finally:
    if args.keep:
        print("\nIndex 'day8-demo' kept (delete it in the Pinecone console when done).")
    else:
        store.delete_index()
        print("\nDeleted index 'day8-demo'.")
