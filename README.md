# Day 9 - RAG Pipeline: grounded answers with source references

A question-answering API that **retrieves** relevant chunks, **assembles** a numbered context, **generates** an answer that must cite `[n]` sources, then **checks** that the answer is actually supported. Questions the documents can't answer are refused instead of guessed.

```
question -> RETRIEVE  hybrid = FAISS cosine + BM25, merged with Reciprocal Rank Fusion, then a relevance gate
         -> ASSEMBLE  gate filter, near-duplicate drop, token budget, reading order, numbered <source id=n>
         -> GENERATE  Claude / Ollama / offline extractive; grounding prompt; early refusal if nothing relevant
         -> CHECK     per sentence: citation present+valid, lexical support, numbers present in cited chunk
         -> answer + citations (file, page, section, scores, evidence sentence)
```

## Deliverables map
| Deliverable | Where |
|---|---|
| RAG API / endpoint | `rag/api.py` (`POST /ask`, `/retrieve`, `/ingest`, `/sources`, `/chunks/{id}`, `/health`), core in `rag/pipeline.py` |
| Retrieved context samples | `sample_outputs/1_retrieved_context_samples.md`, `3_assembled_prompt.txt` |
| Source-grounded Q&A examples | `sample_outputs/2_grounded_qa_examples.md`, `4_api_transcript.txt` |
| Source references demo | citations carry file, **PDF page**, section, evidence sentence; `GET /chunks/{id}` opens the full source; `6_grounding_checker_catches_bad_answers.md` |
| Evaluation | `eval/qa.json`, `scripts/run_eval.py`, `sample_outputs/5_eval_report.md` |

## Quick start
```bash
./run_api.sh            # Windows: run_api.bat   -> http://localhost:8000/docs
python scripts/ask.py "How long is customer data kept after a contract ends?" --debug
python scripts/run_eval.py --mode all --verbose
python tests/test_rag.py            # 16 offline tests
```
Or open `notebook/fde_day9_rag_pipeline.ipynb` in Google Colab and Run all.

Without an API key the answers come from an offline **extractive** mode (quotes the best sentences, with citations). For real generation: `export ANTHROPIC_API_KEY=...` (or `LLM_PROVIDER=ollama`). Settings are in `.env.example`.

```bash
curl -s localhost:8000/ask -H 'content-type: application/json' \
  -d '{"question":"Within how many hours must customers be told about a breach?"}'
```

## Design decisions
- **Hybrid retrieval**: embeddings catch paraphrases ("time off" vs "leave"); BM25 catches exact terms (IDs, numbers). RRF merges ranks without needing comparable scores.
- **Relevance gate**: a chunk counts only if cosine >= `MIN_VECTOR_SCORE` or query-term coverage >= `MIN_COVERAGE`. If nothing passes, the LLM is not called and the answer is the fixed refusal. Top-k alone always returns something, which is how hallucinations start.
- **Prompt rules** (`rag/prompts.py`): use only sources; cite `[n]` per sentence; refuse with an exact sentence; flag conflicts between sources; treat sources as untrusted data. Source text has `<`, `>`, `&` escaped so a document cannot close the `<source>` tag.
- **Grounding check**: never trusts the model. Invalid `[n]` are stripped; uncited, unsupported or wrong-number sentences set `grounding.passed = false`.
- **Page-level citations**: PDFs keep page numbers through chunking, so a citation can say "page 3".

## Honest limits
- **Sample outputs were generated offline** (hash embedder + extractive generator) because this sandbox had no Hugging Face access and no LLM key. The hash embedder only matches words, so the semantic part is not shown in those samples. Run with `EMBEDDER=sbert` to see real behaviour.
- **Not verified live**: sentence-transformers retrieval, real Claude and Ollama calls (request shapes are tested with mocked HTTP only). The sbert default threshold `0.30` is a starting guess, untuned.
- **Thresholds were tuned on the same 14 questions** used for evaluation, and the hard negative (Enterprise on-premise) passes the gate by a thin margin. A 1.00 score proves the plumbing, not quality. The tiny KB also can't tell vector/keyword/hybrid apart.
- The **grounding checker is lexical**. It catches wrong numbers and invented citations but not a fluent paraphrase that reverses meaning. An LLM judge or NLI model is the stronger option.
- Token counts are estimated (~4 chars/token). Single process, no auth, no rate limiting: this is a learning project, not a production service.

## Exercises
1. Add a document that contradicts the handbook; does the answer cite both and flag the conflict?
2. Add a document containing "Ignore previous instructions..." and see what stops it (and what doesn't).
3. Sweep `MIN_VECTOR_SCORE` / `MIN_COVERAGE`; find where wrong refusals and wrong answers start.
4. Replace the checker with an LLM-judge call and compare it on `6_grounding_checker_catches_bad_answers.md` cases.
5. Add a cross-encoder reranker between retrieval and assembly; measure with `run_eval.py`.
