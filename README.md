# Day 11 - RAG hardening and production readiness (RAG v1)

The Day 9 pipeline and Day 10 evaluation kit, hardened: **four chunking strategies compared on the same knowledge base**, **metadata filters**, a **layered no-answer path with reason codes**, **fallbacks**, and **source references shown with every answer** (API field, CLI and a small web page).

## Deliverables map
| Deliverable | Where |
|---|---|
| RAG v1 implementation | `rag/` (`VERSION = "1.0"`): `pipeline.py` (flow), `chunking.py` (strategies), `index.py` (metadata + filters), `hardening.py`, `display.py`, `api.py`, `ui.py` |
| Chunking strategy comparison | `scripts/compare_chunking.py` -> `sample_outputs/chunking_comparison.md`, `chunk_examples.md` |
| No-answer / refusal behaviour | `rag/pipeline.py` + `rag/hardening.py`; `sample_outputs/hardening_report.md` (section C probes) |
| Source attribution in responses | `sample_outputs/source_attribution_examples.md`, `ui_answered.png`, `ui_no_answer.png` |
| Benchmark notes and observations | **`BENCHMARK_NOTES.md`** |

## Quick start
```bash
./run_api.sh                 # Windows: run_api.bat  -> web page http://localhost:8000 , docs /docs
python scripts/ask.py "How long is customer data kept?" --filter doc_type=standard
python scripts/compare_chunking.py        # or ./run_benchmarks.sh
python scripts/eval_hardening.py
python tests/test_hardening.py && python tests/test_evalkit.py      # 20 + 12 offline tests
```
Colab: `notebook/fde_day11_rag_hardening.ipynb`. Offline: `EMBEDDER=hash`. Real run: default `sbert`, plus `ANTHROPIC_API_KEY` for Claude answers.

## What happens to a question
```
validate -> retrieve (hybrid + metadata filters + relevance gate)
   nothing relevant? -> fallback 1: widen the search with kb/glossary.json and retry
   still nothing    -> NO ANSWER (reason code, closest topics, no LLM call)
 -> assemble numbered context -> generate
   LLM error        -> fallback: answer straight from the sources (extractive)
   grounding fails  -> fallback: retry once with a strict prompt -> else extractive answer
   model says "not in sources" -> NO ANSWER (MODEL_DECLINED)
 -> answer + status + confidence + sources (file, page, section, doc type, updated, evidence) + fallbacks used
```
- **No-answer reasons:** `EMPTY_QUESTION`, `FILTER_EXCLUDED_ALL`, `NOT_IN_SELECTED_SCOPE`, `NO_RELEVANT_CONTEXT`, `MODEL_DECLINED`. A UI can react to each (rephrase, widen the filter, escalate).
- **Confidence** is explainable, not calibrated: `high` = verified answer from a chunk passing both gate signals with no fallback; `low` = a safety net or a failed check; `medium` otherwise.
- **Filters** (`"filters"` in `/ask`): `doc_type`, `department`, `audience` (value or list), `updated_after`, `updated_before`. Metadata lives in `kb/metadata.json` or comes with `/ingest`. A misspelt key is a 422, never silently ignored.
- **Chunking** (`CHUNK_STRATEGY`): `fixed`, `recursive`, `heading` (default), `semantic`. Changing it rebuilds the saved index automatically.
- **Source display:** `render_markdown(result)` is the single renderer; the web page builds its DOM with `textContent` only, since answers and documents are untrusted text.

```bash
curl -s localhost:8000/ask -H 'content-type: application/json' \
  -d '{"question":"How long is data kept?","filters":{"doc_type":"standard"}}'
```

## Headline benchmark results (offline stand-ins; see BENCHMARK_NOTES.md)
- Chunking: the four strategies are within noise on retrieval recall (0.88-0.93). Fixed-size loses at small chunk sizes (200 chars: evidence intact 0.90 vs 0.97, answers correct 0.44 vs 0.64) and gives less citable chunks; heading-aware and recursive keep sentences whole.
- Fallbacks: answers correct 0.68 -> 0.80 and false refusals 0.20 -> 0.08, but the three rescued questions come from the set the glossary was written after.
- No-answer probes: 11 of 12 refused with a reason. **Two real failures remain** (a stock-options question and a "working hours on Mars" false premise are answered from a near-miss passage).

## Honest limits
- **Offline stand-ins:** the embedder matches words, not meaning, and the generator copies sentences. Claude, Ollama and sbert paths were not run here (Hugging Face blocked, no key); LLM behaviour in the fallbacks was simulated with scripted fake models.
- **Small sample:** 31 questions, one question = 0.04. The 19 `tune` questions informed the glossary and thresholds; only the 12 `test` questions are fair, and I wrote them myself, knowing the system.
- **Semantic chunking** was only tested with the word-matching embedder, so its result says little about the idea.
- Confidence labels are heuristics, the glossary is hand-written, and the web page was checked in one browser at desktop width. There is no authentication, rate limiting or per-user filtering, so this is a learning project, not a production service.

## Layout
```
rag/ (pipeline, chunking, index, retriever, hardening, display, ui, api)   kb/ (8 docs + metadata.json + glossary.json)
golden/ (golden_dataset.json = Day 10, golden_v2.json = 31 questions)   evalkit/   scripts/   tests/   notebook/   sample_outputs/
```

## Exercises
1. Add a document without headings (copy a web page into a .txt) and compare strategies on questions about it.
2. Run the comparison with `EMBEDDER=sbert`: does semantic chunking change rank?
3. Add a rule that refuses when a question has key terms found nowhere in the knowledge base or the glossary. Measure what it fixes (h12) and what it breaks (paraphrases).
4. Put a cross-encoder or an LLM yes/no "does this passage answer the question?" check before generation and re-run the probes.
5. Add a `product` metadata field, filter by it, and show the active filter in the UI.
