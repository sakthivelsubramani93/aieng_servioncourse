# Day 11 benchmark notes

**Setup:** 8 documents (6 headed Markdown, 1 three-page PDF, 1 unstructured plain-text playbook), 31 golden questions (25 answerable, 6 unanswerable) in `golden/golden_v2.json`: 19 from Day 10 (`tune`) plus 12 new ones (`test`, ids h01-h12). Hybrid retrieval, top_k=4. **Offline stand-ins only**: a word-matching embedder (`hash`) and a generator that copies sentences, because Hugging Face is blocked in the sandbox and there is no LLM key. Nothing here says how `all-MiniLM-L6-v2` or Claude would score. Full tables: `sample_outputs/chunking_comparison.md`, `hardening_report.md`. One question moves a rate by about 0.04.

## 1. Chunking: two strategies compared (fixed-size vs heading-aware), plus recursive and semantic

| strategy (avg over sizes 200/350/700/1200) | evidence intact | recall | prec@k | MRR | answer correct |
|---|---|---|---|---|---|
| fixed | 0.97 | 0.93 | 0.35 | 0.91 | 0.56 |
| recursive | 0.99 | 0.92 | 0.33 | 0.89 | 0.63 |
| heading-aware | 0.99 | 0.92 | 0.31 | 0.89 | 0.67 |
| semantic | 0.98 | 0.88 | 0.29 | 0.87 | 0.61 |

*Evidence intact* = share of gold quotes that survive whole inside one chunk.

Observations
1. **Retrieval barely separates them.** Recall is 0.88-0.93 for all four, within noise. The documents are short, so almost any cut keeps the right words together. Fixed-size even has the best average recall and precision@k, because its chunks are the densest.
2. **The visible damage is at small sizes.** At 200 characters fixed-size cuts through the answer in 10% of gold quotes (evidence intact 0.90 vs 0.97 for recursive/heading) and answers drop to 0.44 correct vs 0.64. From 350 characters up the strategies are equal on evidence.
3. **Answer quality favours chunks that end on sentence boundaries.** Heading-aware and recursive give 0.63-0.67 correct vs 0.56 for fixed-size. Part of this is the offline generator, which works sentence by sentence and so punishes half-sentences more than an LLM would. Fixed-size chunks also cite worse: `chunk_examples.md` shows one ending mid-word ("in the f").
4. **Unstructured text is where heading-aware stops being special.** On the headless playbook it has no headings to use and degrades to paragraph packing, which is what recursive does (both 0.86 correct there). Its advantage showed on the Markdown questions (0.55 vs 0.41 for fixed).
5. **Semantic chunking did not pay off here.** It is the lowest on recall (0.88) and costs an embedding call per sentence at index time. With a word-matching embedder it can only find lexical topic shifts, so this is a weak test of the idea; re-run with `EMBEDDER=sbert` before judging it.
6. **Size interacts with strategy.** Heading-aware chunks stay about 240 characters at sizes 700 and 1200 because sections are short, so its results barely move with size, while fixed-size chunks grow with it.
7. **Default kept: `heading`**, on the weight of observations 2-4 (cleaner citations and answers, no recall cost). It was chosen after seeing these results on the same questions, and the gap to recursive is small, so treat it as a reasonable default rather than a proven winner.

## 2. Hardening features

| Check | Result |
|---|---|
| Fallbacks off -> on (31 q) | recall 0.92 -> 0.96, answers correct 0.68 -> 0.80, false refusals 0.20 -> 0.08; three paraphrase questions rescued by query expansion; correct refusals unchanged at 0.83 |
| Metadata filters (14 scoped questions) | aggregate precision@k 0.28 -> 0.30, recall unchanged. The gain is local: the distractor questions lose their wrong-file chunks (g06 drops the FAQ, g07 drops three unrelated files). Too small a knowledge base for a bigger aggregate effect |
| Unsatisfiable filters | reported: `FILTER_EXCLUDED_ALL`, `NOT_IN_SELECTED_SCOPE` (with related files named); a misspelt key is an error |
| No-answer probes | 11 of 12 refused, each with a reason code |
| Failure injection | LLM outage -> sourced extractive answer (confidence low); invented number -> strict retry -> extractive answer. Without fallbacks the same wrong number is delivered but flagged `grounding.passed = false` |

**Honest caveats on the hardening numbers**
- The glossary behind query expansion was written after the Day 10 failures. The three rescued questions are all from the tune split, so their improvement is partly fitted. On the held-out paraphrases (h05-h09) expansion changed nothing: four were already retrieved without it, and h09 ("change my login password") stays a gate drop.
- **Two real failures remain** and are left in the report: (a) h12 "How many stock options do new hires receive?" is answered with the new-hire equipment sentence, because "new hires receive" overlaps and clears the gate; (b) the false-premise probe "core working hours on Mars" is answered with the real working hours. Both are plausible-looking near misses that lexical gating cannot catch. A real LLM following the grounding prompt may refuse them (untested), and a cross-encoder or an "does this passage answer the question?" check is the proper fix.
- One paraphrase ("lose my phone") is still missed: the glossary expansion fires but the right chunk stays under the relevance gate with this embedder.

## 3. Recommendations
1. Run both benchmarks with `EMBEDDER=sbert` and an LLM generator, then re-decide the chunking default. Expect the semantic strategy and the gate thresholds to change most.
2. Add an answerability check after retrieval for near-miss questions (cross-encoder score, or an LLM yes/no on "does this passage answer the question?"). It targets the two remaining failures.
3. Use metadata filters wherever the product has a natural scope (a product, a document type, a date window) and show the active scope in the UI; they remove distractors cheaply and make "not in this scope" explainable.
4. Keep the glossary under review: log queries that end in `NO_RELEVANT_CONTEXT`, add the missing vocabulary, and measure on questions the glossary was not built from.
5. Grow the golden set (long documents, conflicting documents, several phrasings per fact) and keep a locked test split. With 31 questions most differences above are one question.
6. Monitor in production: share of no-answers by reason, fallbacks fired per day, grounding failures, and low-confidence answers.
