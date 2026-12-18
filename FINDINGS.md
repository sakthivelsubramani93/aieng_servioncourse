# Day 10 findings: evaluation results, observations, recommendations

**Setup behind every number here:** the Day 9 pipeline, hybrid retrieval, top_k=4, chunk_size=700, **offline stand-in embedder (`hash`) and the offline extractive generator**, 19 golden questions (15 answerable, 4 unanswerable). This sandbox cannot download the real embedding model and had no LLM key, so **nothing below says how `all-MiniLM-L6-v2` or Claude would score**. Re-run `python scripts/run_eval.py` with `EMBEDDER=sbert` (and an API key) and compare: the pipeline and golden set are the same.
Full tables: `sample_outputs/eval_report.md`, `sample_outputs/experiments.md`, `sample_outputs/metric_sanity_check.md`.

## Results (default settings)

| Metric | Score | Reading |
|---|---|---|
| Context recall | 0.87 | the gold evidence was retrieved for 13 of 15 answerable questions |
| Hit rate / MRR | 0.87 / 0.83 | when found, usually ranked 1st; a few at rank 2 |
| Precision@4 | 0.28 | **capped at 0.25 for single-fact questions** (4 chunks, 1 relevant). Compare across runs, not against 1.0 |
| Context precision (rank-aware) | 0.83 | the relevant chunk is mostly ranked first |
| Answer correct (all key facts) | 0.60 | 9 of 15 |
| Faithfulness (heuristic) | 1.00 | **trivial here**: the extractive generator only copies source sentences. Meaningful only with an LLM |
| Answer relevancy (heuristic) | 0.52 | weak metric (embedding similarity of question and answer); do not over-read |
| Citation precision / recall | 1.00 / 0.70 | recall drops because refused answers cite nothing |
| False refusals | 0.27 | 4 of 15 answerable questions were refused |
| Correct refusals (unanswerable) | 1.00 | 4 of 4, including the hard negative |

Diagnosis of the 19 questions: **12 PASS, 2 RETRIEVAL_MISS, 2 GATE_DROP, 2 GENERATION_MISS, 1 NOISY_CONTEXT.**

## Observations

1. **Paraphrases are the whole problem.** Recall is 1.00 for factoid, distractor, multi-fact and multi-source questions and **0.50 for paraphrases** ("new parents" vs "parental leave", "lose my phone" vs "lost device"). Both retrievers fail the same questions, so hybrid cannot help: fusion only helps when at least one list finds the chunk. With the hash embedder the vector side is just word matching, so this is partly an artefact of the stand-in. It is also exactly the failure a golden set must contain, because a set of questions that reuse the document's wording would have scored ~1.00.
2. **Each failure has a different cause, and the fix differs.** A single "answer accuracy" number hides that: 2 questions were never retrieved (retrieval), 2 were retrieved but removed by the gate (calibration), 2 had the evidence in context but the answer lacked a fact (generation), 1 was fine but noisy (context). The per-question diagnosis is the most useful output of the kit.
3. **Fixing one stage exposes the next.** Lowering the gate (sweep D) did let the paraphrase chunks through, but the correct-answer rate did not improve (0.60 stays 0.60) because the extractive generator then refused them (`WRONG_REFUSAL`), and at cosine <= 0.20 the hard negative ("Enterprise on-premise") started being answered (correct refusals 1.00 -> 0.75). The sweet spot here is narrow.
4. **The gate trades false refusals against hallucinations.** Cosine 0.25 / coverage 0.6 refuse all 4 unanswerable questions; stricter values (cosine 0.30 or 0.40) raise false refusals to 0.40 and 0.47. **These thresholds were chosen with this same golden set, so treat 1.00 correct refusals as optimistic.**
5. **top_k=2 gets the same recall as top_k=4** (0.87) with much better precision (0.53 vs 0.28). top_k=1 drops recall to 0.73: it loses the second source of both multi-source questions (g13, g14) and one paraphrase whose gold chunk was ranked 2nd (g10). For this small KB, more context only adds noise.
6. **Retrieval mode barely matters here** (recall 0.87 in all three; MRR 0.78 keyword, 0.82 vector, 0.83 hybrid). Do not conclude hybrid is not worth it: a KB of 36 chunks and 19 questions cannot discriminate.
7. **Chunk size has no effect above ~400 characters** because the documents are short and already split by heading; at 200 characters answers got worse (correct 0.53, a third GENERATION_MISS) as facts split across chunks.
8. **Multi-fact questions expose the extractive generator**, which returns 1 or 2 sentences: g03 gave the password length but not the expiry, g15 gave the finance director but not the department head. A real LLM prompted to "answer every part of the question" should not have this problem (not verified).
9. **The two distractor questions passed** (the "90 days" in the FAQ vs the PDF, 24h vs 72h): the gold chunk ranked first, and the multi-source question g14 returned both deadlines separately.
10. **The metrics themselves have blind spots** (`sample_outputs/metric_sanity_check.md`): the heuristic faithfulness correctly scores a wrong number 0.0 and an invented extra claim 0.5, but also scores a correct paraphrase 0.0 (it needs word overlap). Faithfulness measures support by the context given, not truth in the world: a true statement missing from the context scores 0.

## Recommendations (ordered by expected payoff on THIS evidence)

1. **Run with a real embedding model first** (`EMBEDDER=sbert`) and re-run both scripts. This is the cheapest experiment and decides whether recommendations 2 and 3 are needed. Hypothesis, not a result: paraphrase recall rises substantially.
2. **Add query rewriting for paraphrases**: expand the question with synonyms/terms from the KB ("parents" -> "parental leave", "lose phone" -> "lost device"), or have an LLM rewrite it into the documents' vocabulary. Measure on the paraphrase category only.
3. **Recalibrate the gate per embedder using the golden set**, from the score distribution of relevant versus irrelevant top hits, not a round number. Consider a relative rule (best score vs runner-up) instead of an absolute cosine; report false refusals and false answers together.
4. **Use an LLM generator for answers** and keep the grounding rules: tell it to answer every part of the question (multi-fact failures) and score faithfulness with the LLM judge (`--judge`), because the heuristic needs word overlap.
5. **Cut context noise**: top_k 2-3 for this KB, or a reranker / relative score cutoff that drops chunks far below the best one (precision 0.28 -> 0.53 at no recall cost).
6. **Strengthen the evaluation itself**: grow to 50+ questions with several phrasings per fact, add multi-hop and conflicting-document cases, split into a tuning set and a held-out test set so thresholds are not tuned on what you grade, and hand-review a sample with `eval_manual_review_sheet.csv` to check that the automatic scores agree with a person.
7. **Make it continuous**: run `run_eval.py` in CI on every change to documents, chunking, prompt or model, and fail the build when recall, faithfulness or correct-refusal drop below a baseline you set.

## Limits of this evidence
- 19 questions: one question moves an aggregate by about 7 points (1/15), and no confidence intervals are computed.
- Offline embedder and extractive generator only. Claude, Ollama and sbert paths are untested end to end here; the LLM judge is tested only against mocked HTTP.
- Relevance is judged by word overlap with gold quotes (>= 50% for a chunk to count, >= 80% for a quote to count as recalled); both thresholds are judgement calls.
