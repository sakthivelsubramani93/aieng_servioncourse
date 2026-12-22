# Day 20 – Evaluation & Regression Report
_Generated 2026-12-21 06:28_

## 1. Executive summary
* Golden dataset: **20 questions** (18 answerable, 2 unanswerable) over a 10-document knowledge base.
* Baseline (`baseline`): retrieval hit-rate **1.0**, MRR **1.0**, answer fact coverage **0.9444**, groundedness **1.0**, overall pass rate **0.95**.
* Schema validation: **14/14** cases behave as expected. Tool correctness: **10/10** cases pass (rule-based router).
* Regression checks: `tiny_chunks_top1` → **FAIL**; `terse_prompt` → **FAIL**; `wider_retrieval` → **PASS**.
* Ragas (LLM-judged): **not run in this report** – needs an API key (`python run_eval.py --ragas`).

## 2. Golden dataset
| category | questions |
|---|---|
| factual | 5 |
| multi_fact | 6 |
| numeric | 6 |
| reasoning | 1 |
| unanswerable | 2 |

The knowledge base is a fictional company so the model cannot answer from pre-training memory – any correct answer must come from retrieval. Each answerable question lists `reference_doc_ids` and `key_facts` (strings that must appear in a correct answer); two questions are deliberately unanswerable to test abstention.

## 3. Retrieval & groundedness (baseline, deterministic metrics)
| metric | value |
|---|---|
| retrieval_hit_rate | 1.0 |
| retrieval_recall | 1.0 |
| retrieval_precision | 0.4907 |
| retrieval_mrr | 1.0 |
| context_fact_recall | 1.0 |
| answer_fact_coverage | 0.9444 |
| groundedness | 1.0 |
| abstention_accuracy | 1.0 |
| overall_pass_rate | 0.95 |
| avg_context_words | 121.2 |

**Failures in baseline:** 
* `q15` – abstained: the extractive generator abstained: the question's wording overlaps too little with the document text (abstention threshold trades missed answers against hallucination).

Note: retrieval precision is ~0.49 by design – chunks from neighbouring documents are returned alongside the reference one because top-k=3; recall/MRR are what protect answer quality here.

## 4. Ragas evaluation
Not executed here (no LLM credentials available when this report was generated). Run:

```bash
python run_eval.py --ragas   # or the Colab notebook
```
This evaluates Faithfulness, LLMContextPrecisionWithReference, LLMContextRecall and ResponseRelevancy and writes `reports/ragas_results.json`; re-run `python build_report.py` to include them.

## 5. Schema validation
| case | expected valid | valid | passed |
|---|---|---|---|
| valid brief | True | True | ✅ |
| missing required field 'confidence' | False | False | ✅ |
| confidence wrong type (string) | False | False | ✅ |
| confidence out of range (1.5) | False | False | ✅ |
| empty components | False | False | ✅ |
| component missing 'purpose' | False | False | ✅ |
| bad source id format | False | False | ✅ |
| unexpected extra field | False | False | ✅ |
| summary too short | False | False | ✅ |
| risks wrong type | False | False | ✅ |
| not an object | False | False | ✅ |
| parse: markdown fenced JSON | True | True | ✅ |
| parse: JSON with leading/trailing prose | True | True | ✅ |
| parse: garbage raises | False | False | ✅ |

## 6. Tool correctness
| id | query | expected | got | args ok | result ok | passed |
|---|---|---|---|---|---|---|
| t01 | How many days do I have to ask for a refund on an annua | search_knowledge_base | search_knowledge_base | True | True | ✅ |
| t02 | Which region is the copilot deployed in? | search_knowledge_base | search_knowledge_base | True | True | ✅ |
| t03 | Estimate the cost of 120000 input tokens and 30000 outp | calculate_cost | calculate_cost | True | True | ✅ |
| t04 | What would 1M input and 1M output tokens cost on gpt-4o | calculate_cost | calculate_cost | True | True | ✅ |
| t05 | Estimate the cost of 5k input tokens and 2k output toke | calculate_cost | calculate_cost | True | True | ✅ |
| t06 | Show me document d05. | get_document | get_document | True | True | ✅ |
| t07 | Open document d99 please. | get_document | get_document | True | True | ✅ |
| t08 | Hello! | None | None | True | True | ✅ |
| t09 | What is the escalation confidence threshold? | search_knowledge_base | search_knowledge_base | True | True | ✅ |
| t10 | How much would 250k input tokens and 50k output tokens  | calculate_cost | calculate_cost | True | True | ✅ |

## 7. Regression testing (candidate vs stored baseline)
Rule: a metric drop of more than 5 percentage points (the company release gate) or any previously-passing question that now fails blocks the change.

### `tiny_chunks_top1` → **FAIL**
Change vs baseline: `{'chunk_words': 12, 'overlap_sentences': 0, 'top_k': 1}`
| metric | baseline | candidate | Δ | status |
|---|---|---|---|---|
| retrieval_hit_rate | 1.0 | 1.0 | 0.0 | ok |
| retrieval_recall | 1.0 | 1.0 | 0.0 | ok |
| retrieval_mrr | 1.0 | 1.0 | 0.0 | ok |
| context_fact_recall | 1.0 | 0.8611 | -0.1389 | REGRESSION |
| answer_fact_coverage | 0.9444 | 0.8056 | -0.1388 | REGRESSION |
| groundedness | 1.0 | 1.0 | 0.0 | ok |
| abstention_accuracy | 1.0 | 0.5 | -0.5 | REGRESSION |
| overall_pass_rate | 0.95 | 0.7 | -0.25 | REGRESSION |

Newly failing questions: ['q07', 'q16', 'q17', 'q18', 'q20'] · newly passing: none

* 4× missing_facts_in_context: retrieval found the right document but the chunk/top-k setting cut away the sentence holding the needed fact.
* 1× hallucinated_instead_of_abstaining: the question has no answer in the documents, but the system answered anyway.

### `terse_prompt` → **FAIL**
Change vs baseline: `{'max_sentences': 1, 'prompt_version': 'v2'}`
| metric | baseline | candidate | Δ | status |
|---|---|---|---|---|
| retrieval_hit_rate | 1.0 | 1.0 | 0.0 | ok |
| retrieval_recall | 1.0 | 1.0 | 0.0 | ok |
| retrieval_mrr | 1.0 | 1.0 | 0.0 | ok |
| context_fact_recall | 1.0 | 1.0 | 0.0 | ok |
| answer_fact_coverage | 0.9444 | 0.75 | -0.1944 | REGRESSION |
| groundedness | 1.0 | 1.0 | 0.0 | ok |
| abstention_accuracy | 1.0 | 1.0 | 0.0 | ok |
| overall_pass_rate | 0.95 | 0.7 | -0.25 | REGRESSION |

Newly failing questions: ['q02', 'q07', 'q16', 'q17', 'q18'] · newly passing: none

* 5× answer_missing_facts: the needed fact was retrieved, but the generator dropped it from the final answer.

### `wider_retrieval` → **PASS**
Change vs baseline: `{'top_k': 5}`
| metric | baseline | candidate | Δ | status |
|---|---|---|---|---|
| retrieval_hit_rate | 1.0 | 1.0 | 0.0 | ok |
| retrieval_recall | 1.0 | 1.0 | 0.0 | ok |
| retrieval_mrr | 1.0 | 1.0 | 0.0 | ok |
| context_fact_recall | 1.0 | 1.0 | 0.0 | ok |
| answer_fact_coverage | 0.9444 | 0.9444 | 0.0 | ok |
| groundedness | 1.0 | 1.0 | 0.0 | ok |
| abstention_accuracy | 1.0 | 1.0 | 0.0 | ok |
| overall_pass_rate | 0.95 | 0.95 | 0.0 | ok |

Newly failing questions: none · newly passing: none


## 8. Observations
* Retrieval was **not** the weak point of the baseline (hit-rate/MRR 1.0 on a small corpus); the one failure comes from the abstention threshold in the generator – a reminder to evaluate retrieval and generation **separately**.
* Aggressive chunking + `top_k=1` raised precision to 1.0 (it looks like an improvement on a single metric!) but lost facts living in neighbouring sentences and made the system answer an unanswerable question. Always gate on a *panel* of metrics.
* The terse-prompt/1-sentence variant kept retrieval and groundedness intact yet lost multi-fact answers: answers that are 100% grounded can still be incomplete.
* `wider_retrieval` (top_k=5) shows a neutral change passes the gate: precision fell but no quality metric regressed.
* The abstention threshold (0.28) was calibrated on this same golden set, so baseline numbers are optimistic – use a held-out split for tuning.

## 9. Evaluator limitations (why humans stay in the loop)
* **Lexical metrics** (key-fact match, term-overlap groundedness) are reproducible and free, but a correct paraphrase can be flagged as ungrounded and a wrong answer using document words can pass (see `tests/test_groundedness.py`).
* **LLM judges (Ragas)** are non-deterministic, depend on the judge model and can be lenient toward fluent text; they also score reference-based metrics poorly for questions with no answer.
* A 20-question golden set can detect large regressions only; differences of a few points are noise.
* Spot-check a sample of failures *and* passes by hand every release; have domain experts review golden answers quarterly.

## 10. Recommendations
1. Grow the golden set to 50–100 questions with a held-out split; add paraphrased, multi-hop and adversarial questions, and mine real production failures from Langfuse traces (Day 19).
2. Replace the lexical abstention rule with a calibrated relevance score (reranker or LLM check) and report the precision/recall trade-off between answering and abstaining.
3. Run this suite in CI on every prompt/model/retrieval change; block on the metric panel, not a single number; store each run's results as a versioned baseline.
4. Combine deterministic metrics (cheap, every commit) with Ragas/LLM-judge runs (nightly) and a monthly human review of 20 random cases.
5. Use hybrid or dense retrieval + reranking before raising corpus size; re-measure recall@k and MRR as documents are added.
6. Keep structured-output schemas strict (`additionalProperties: false`) and add a one-shot repair retry; track the repair rate as a quality signal.
7. Log tool-selection errors as traces and add each one to `tool_cases.json`; evaluate the LLM router against the rule-based baseline.
