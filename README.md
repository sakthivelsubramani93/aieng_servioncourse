# Day 8 - Vector Embeddings, Semantic Search, FAISS / Chroma / Pinecone

Hands-on project: turn text into vectors with **Sentence Transformers**, search by meaning instead of keywords, and
compare three ways to store and query vectors: **FAISS** (library), **Chroma** (embedded database), **Pinecone** (managed cloud).

```
fde-day8-vector-embeddings-search/
├── notebook/fde_day8_vector_search.ipynb   <- upload to Google Colab (easiest way to run everything)
├── 01_embeddings_basics.py                 what an embedding is, "Apple" fruit vs company, 2D meaning map
├── 02_keyword_vs_semantic.py               BM25 vs embeddings on 12 labelled queries (precision@3)
├── 03_faiss_search.py                      semantic search engine: embed, index, query, save/load, add docs
├── 04_faiss_benchmark.py                   Flat vs HNSW vs IVF on 100k vectors: speed vs recall vs memory
├── 05_chroma_demo.py                       Chroma: metadata filters, update, delete, persistence
├── 06_pinecone_demo.py                     Pinecone (needs a free API key; skips itself without one)
├── 07_compare_stores.py                    same vectors, different stores: agreement, latency, trade-offs
├── vecsearch/                              the small library the scripts share (embedder, FAISS/Chroma/Pinecone wrappers)
├── data/                                   48 documents (8 topics) and 12 labelled queries
├── tests/test_plumbing.py                  10 tests for the store wrappers and search maths (run offline)
├── sample_outputs/                         real output of the benchmark and the tests
└── requirements.txt, run_all.sh / run_all.bat
```

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python 01_embeddings_basics.py       # first run downloads the ~90 MB model all-MiniLM-L6-v2 from Hugging Face
./run_all.sh                         # or run the scripts one by one in order
python tests/test_plumbing.py
```
Or skip all setup: upload the notebook to https://colab.research.google.com and choose Runtime > Run all.

Offline / no Hugging Face access? `EMBEDDER=hash python 03_faiss_search.py` uses a no-download stand-in that matches
shared **words**, not meaning. It lets every script run, but it cannot show semantic behaviour, so do not judge results with it.

## Deliverables

| Deliverable | Where |
|---|---|
| Vector embeddings and search | `01`, `02`, `03` + `vecsearch/embedder.py`, `vecsearch/faiss_store.py` |
| FAISS | `03`, `04`, `vecsearch/faiss_store.py` |
| Chroma | `05`, `vecsearch/chroma_store.py` |
| Pinecone | `06`, `vecsearch/pinecone_store.py` |
| Comparison of the three | `07` and the table below |

## The ideas in one page

**Lexical vs semantic vs vector search** (the three terms in your reference PDFs):

| | Lexical (keyword) | Semantic | Vector |
|---|---|---|---|
| What it is | matches the words you typed (BM25, TF-IDF) | the *goal*: match what you *mean* | the *mechanism*: nearest neighbours among embeddings |
| "puppy itching" finds "dog scratching"? | no, no shared words | yes | yes, this is how semantic search is usually built |
| Strengths | exact terms, names, IDs, codes; explainable | paraphrases, synonyms, other languages | scales to millions of items with ANN indexes |
| Weakness | vocabulary mismatch | can miss exact identifiers ("error 0x80070005") | needs an embedding model and an index |

In practice, production systems often combine both (**hybrid search**): keyword for exact terms, vectors for meaning.

**Embeddings.** A model maps text to a fixed-length list of numbers (384 for MiniLM) so that similar meaning gives nearby points.
Context decides meaning: "I ate an apple" and "Apple released an iPhone" land in different neighbourhoods even though they share a word.
Images and audio work the same way with models trained for them; the search machinery is identical.

**Similarity.** We L2-normalise vectors to length 1, so the dot product *is* cosine similarity (1 = same direction, ~0 = unrelated),
and ranking by cosine, inner product or Euclidean distance gives the same order. Forgetting to normalise is the classic bug (see exercise 5 in the notebook).

**Index types (FAISS).**

| Index | How it works | Use when | Knob |
|---|---|---|---|
| Flat | compares the query with every vector | under ~100k-1M vectors, or you need exact results | none |
| HNSW | walks a layered neighbour graph | you want the fastest high-recall search and have spare RAM | `efSearch` |
| IVF | clusters vectors, searches only the nearest clusters | big collections, memory matters; needs a training step | `nprobe` |

Approximate indexes trade a little accuracy for large speedups, and the knob lets you choose. `04_faiss_benchmark.py` measures it:

```
index             setting         build (s)  ms/query  recall@10  size (MB)  speedup
Flat (exact)      -                     0.2     12.02      1.000        154     1.0x
HNSW M=32         efSearch=16          23.5      0.17      0.807        181    69.0x
HNSW M=32         efSearch=64                    0.29      0.991        181    41.5x
IVF nlist=316     nprobe=1              3.9      0.10      0.563        155   125.4x
IVF nlist=316     nprobe=8                       0.33      1.000        155    35.9x
```
(Real run on 100,000 synthetic vectors, 384 dims, in a small cloud sandbox; your timings will differ. The full table is in `sample_outputs/`.)
Synthetic vectors test the *index*, not a language model, and how hard the data is changes the numbers, so tune on your own embeddings.

**FAISS vs Chroma vs Pinecone.**

| | FAISS | Chroma | Pinecone |
|---|---|---|---|
| What it is | similarity-search library | embedded vector database | managed cloud vector database |
| Metadata filters, update, delete | no (you build it) | yes | yes |
| Persistence | save/load files yourself | built in (folder on disk) | managed |
| Setup | `pip install` | `pip install` | account + API key + internet |
| Scale | one machine's RAM | one machine (or a server) | scales out, pay as you go |
| Best for | experiments, batch jobs, custom index tuning | prototypes, small-to-medium apps | production without running infrastructure |

Day 7's Qdrant sits between Chroma and Pinecone: a self-hosted server with strong filtering, also available as a cloud service.

## What was tested, and what was not

Be aware of this when you read the outputs.

- **Tested for real:** the FAISS wrapper (Flat equals brute force, HNSW/IVF recall, accuracy-vs-effort knob, save/load round trip),
  the Chroma wrapper (cosine scores match FAISS, filters, update, delete, persistence), the shared search maths, the benchmark numbers above,
  and every script and notebook cell executing without errors (`python tests/test_plumbing.py`).
- **Tested with a mock only:** the Pinecone wrapper. A fake client verifies it sends the right index settings, batches upserts and parses
  query results. It has **not** been run against the real Pinecone service, so expect to adjust small details if the SDK has changed.
- **Not verified by me:** the semantic results of `01`, `02`, `03`, `05` and `07` with the real `all-MiniLM-L6-v2` model. The environment where
  this was built could not download it from Hugging Face. The queries were designed so keyword search should struggle (different words, same meaning)
  and a sentence-embedding model should do better, but check the precision@3 numbers `02_keyword_vs_semantic.py` prints on your machine rather than trusting that claim.
  Some queries are meant to be easy for keyword search too, and `apple` alone is genuinely ambiguous.

## Exercises

1. Run `02_keyword_vs_semantic.py` with the real model and then with `EMBEDDER=hash`. Which queries does each get right? Why?
2. Try `SBERT_MODEL=all-mpnet-base-v2` (768 dims). What changes in quality, speed and index size?
3. Add your own documents to `data/corpus.json` and queries to `data/queries.json`.
4. Run `04_faiss_benchmark.py --n 500000`. At what size does Flat become too slow for a web API (say 50 ms)?
5. Force the fruit meaning of "apple" using Chroma's `where={"topic": "food"}`. How could a RAG app choose that filter automatically?
6. Create a Pinecone free account, run `06_pinecone_demo.py`, then `07_compare_stores.py --pinecone`. How does latency compare?

## Common pitfalls

- **Query and documents must use the same embedding model.** A different model gives different dimensions and meaningless similarities.
- **Normalise** vectors if you use inner product as cosine (the wrappers do this for you).
- **IVF must be trained** on representative data before adding vectors, and training needs far more points than clusters.
- **FAISS stores only vectors.** Keep your documents/metadata alongside and map positions back (`FaissIndex.payloads` does this).
- **Chroma's default distance is squared L2**, not cosine; `ChromaStore` sets cosine explicitly so that similarity = 1 - distance.
- **Pinecone is eventually consistent:** wait a few seconds after upserting before querying (the demo polls for it).
