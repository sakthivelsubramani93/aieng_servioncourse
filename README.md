# Day 10 - RAG Quality & Evaluation

Measure whether a RAG system retrieves the right evidence and answers faithfully, using a **golden dataset**, the standard metrics (precision, recall, faithfulness, relevancy), a per-question **failure diagnosis**, **experiments** that change one setting at a time, and a **manual review sheet**. It evaluates the Day 9 pipeline (`rag/`, copied unchanged).

## Deliverables map
| Deliverable | Where |
|---|---|
| Golden question dataset (15-20) | `golden/golden_dataset.json`: **19 questions** (15 answerable, 4 unanswerable) in 7 types |
| Expected answers / source references | same file: `expected_answer`, `key_facts`, and `gold_evidence` (file, page, verbatim quote). `scripts/validate_golden.py` checks every quote exists |
| Evaluation results and observations | `sample_outputs/eval_report.md` (+ `.json`, `.csv` review sheet), `sample_outputs/experiments.md`, `sample_outputs/metric_sanity_check.md`, **`FINDINGS.md`** |
| Recommendations for improving retrieval | `FINDINGS.md` (ordered, each tied to evidence) |

## Quick start
```bash
./run_eval.sh              # Windows: run_eval.bat   (creates a venv, installs, runs everything into ./results)
# or by hand:
python scripts/validate_golden.py
python scripts/run_eval.py                       # add --mode vector|keyword|hybrid  --top-k 3  --judge
python scripts/run_experiments.py                # sweeps: mode, top_k, chunk size, gate thresholds
python scripts/metric_sanity_check.py            # checks that the metrics notice bad answers
python tests/test_evalkit.py                     # 12 offline tests
```
Or open `notebook/fde_day10_rag_evaluation.ipynb` in Google Colab and Run all. Offline mode: `EMBEDDER=hash` (no downloads). Real run: default `sbert`, plus `ANTHROPIC_API_KEY` for Claude answers and `--judge`.

## The metrics (all defined in `evalkit/metrics.py`)
| Metric | Definition | Question it answers |
|---|---|---|
| Precision@k | relevant chunks / chunks retrieved | is the retrieved context clean? |
| Context recall | gold quotes covered by retrieved chunks / all gold quotes | did we find *all* the needed evidence? |
| Context precision | mean precision@i at each relevant rank | are relevant chunks ranked first? |
| Hit rate, MRR | any relevant / 1 over first relevant rank | is the best evidence near the top? |
| Faithfulness | answer sentences supported by the context given / all sentences | is it grounded or invented? |
| Answer relevancy | cosine(question, answer) | does it address the question? (weak) |
| Fact recall / correct | golden `key_facts` found in the answer | is it right? |
| Citation precision / recall | cited chunks that are relevant; gold covered by citations | are the references trustworthy? |
| Refusal rates | unanswerable refused; answerable wrongly refused | does it know what it does not know? |

A chunk counts as *relevant* if it is in the right file (and page) and holds >= 50% of a gold quote's content words; a quote counts as *recalled* if the retrieved chunks together hold >= 80% of its words. The LLM judge (`--judge`) adds model-scored faithfulness, relevancy and correctness next to the heuristics.

**Failure diagnosis** labels each question with the first stage that failed: `RETRIEVAL_MISS`, `GATE_DROP`, `WRONG_REFUSAL`, `INCOMPLETE_CONTEXT`, `GENERATION_MISS`, `UNFAITHFUL`, `NOISY_CONTEXT`, `FALSE_ANSWER`, or `PASS`. This turns "accuracy is 0.6" into "fix retrieval for paraphrases".

## Headline results (offline: hash embedder + extractive generator)
Recall 0.87, rank-aware context precision 0.83, correct answers 0.60 (9/15), false refusals 0.27, correct refusals 1.00. 12 of 19 pass; the failures are four paraphrase questions plus two multi-fact answers the extractive generator cut short, and one noisy context. Details and recommendations: **`FINDINGS.md`**.

## Honest limits
- **These numbers do not describe a real deployment.** They come from a stand-in embedder that matches words, not meaning, and from a generator that copies sentences. Faithfulness is ~1.0 by construction in that setup. Run with `EMBEDDER=sbert` and Claude and compare; the sbert, Claude and Ollama paths could not be run in the sandbox (Hugging Face blocked, no key). The LLM judge is tested only with mocked HTTP.
- **19 questions is small**: one question moves a score ~7 points; no confidence intervals. Gate thresholds were tuned on this same set, so refusal scores are optimistic. Split tuning and test questions.
- **The heuristic metrics are blunt**: faithfulness needs word overlap (a correct paraphrase can score 0, see `metric_sanity_check.md`); answer relevancy is embedding similarity and a poor judge of "answers the question". Use the LLM judge and the manual sheet to cross-check.
- Gold evidence and key facts are hand-written for the fictional "Northwind" documents; maintain them whenever documents change.

## Layout
```
golden/golden_dataset.json   evalkit/{metrics,runner,report,judge}.py   scripts/{run_eval,run_experiments,metric_sanity_check,validate_golden}.py
rag/ (Day 9 pipeline)   kb/ (6 Markdown files + PDF made by scripts/make_sample_pdf.py)   tests/   notebook/   sample_outputs/   FINDINGS.md
```
To score answers from elsewhere: `python scripts/run_eval.py --answers my_answers.json` with `{"g01": "answer text [1]", ...}` for every question id.

## Exercises
1. Add 5 questions phrased unlike the documents; re-run, watch the paraphrase row.
2. Split the set into tune/test halves and re-choose the gate thresholds on the tune half only.
3. Implement query rewriting and measure the paraphrase category.
4. Fill 10 rows of the review sheet by hand; where do you disagree with the automatic scores?
5. Add a CI step that fails when recall or correct-refusal falls below a baseline.
