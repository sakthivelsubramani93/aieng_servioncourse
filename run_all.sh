#!/usr/bin/env bash
# Runs the main demos in order (the first run downloads the ~90 MB embedding model).
# Offline? Use:  EMBEDDER=hash ./run_all.sh   (plumbing only: the stand-in embedder has no semantic understanding)
cd "$(dirname "$0")"
for s in 01_embeddings_basics 02_keyword_vs_semantic 03_faiss_search 05_chroma_demo 07_compare_stores 06_pinecone_demo; do
  echo; echo "################################ $s"; python3 "$s.py" || exit 1
done
echo; echo "Also try:  python3 04_faiss_benchmark.py   (about 1 minute)"
