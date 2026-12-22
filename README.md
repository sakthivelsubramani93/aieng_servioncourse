# FDE Day 20 – Evaluation & Regression Testing (RAG + agent workflows)

A repeatable evaluation framework: golden dataset → metrics (deterministic + Ragas) → pytest suite →
baseline regression gate → evaluation report. The core suite is **stdlib-only and deterministic**, so it runs
offline in CI; LLM-judged parts (Ragas, live generation, LLM router) activate when an API key is present.

## Layout
```
data/            kb.json (10 docs) · golden_dataset.json (20 Qs) · tool_cases.json · thresholds.json
src/fde_eval/    kb, retriever (BM25), generator (extractive | LLM, prompt v1/v2), pipeline (configs)
                 metrics (retrieval/groundedness/fact coverage) · evaluation · regression · ragas_eval
                 structured + schema_utils (JSON schema) · tools + agent · suites · report
tests/           golden dataset, retrieval, groundedness, schema, tools, agent workflow, regression, ragas, live LLM
baselines/       baseline.json (committed reference results)
reports/         evaluation_report.md · eval_results.json (+ ragas_results.json after a Ragas run)
notebook/        Day20_Evaluation_Regression_Colab.ipynb (self-contained)
run_eval.py · run_regression.py · build_report.py
```

## Quick start
```bash
pip install -r requirements.txt
pytest                         # offline; LLM/Ragas tests auto-skip without a key
python run_regression.py --candidate all     # compare candidate configs with the baseline (exit 1 on regression)
python build_report.py         # -> reports/evaluation_report.md

cp .env.example .env           # add OPENAI_API_KEY (or GOOGLE_API_KEY + LLM_PROVIDER=google)
python run_eval.py --ragas     # Step 2: Faithfulness, ContextPrecision, ContextRecall, ResponseRelevancy
python run_eval.py --generator llm --prompt v1 --ragas
pytest -m "llm or ragas"       # live tests only
```

## Step → file map
| Step | Where |
|---|---|
| 1 Golden dataset | `data/golden_dataset.json` (+ `tests/test_golden_dataset.py` validates the dataset itself) |
| 2 Ragas | `src/fde_eval/ragas_eval.py`, `run_eval.py --ragas`, `tests/test_ragas_eval.py` |
| 3 Pytest | `tests/` (≈120 test cases) |
| 4 Groundedness | `metrics.groundedness`, `tests/test_groundedness.py` (negative controls + documented limits) |
| 5 Schema validation | `structured.py`, `schemas/solution_brief.schema.json`, `tests/test_schema.py` |
| 6 Tool correctness | `tools.py`, `agent.py`, `data/tool_cases.json`, `tests/test_tools.py`, `tests/test_agent_workflow.py` |
| 7 Regression | `pipeline.CONFIGS`, `regression.py`, `run_regression.py`, `tests/test_regression.py` |
| 8 Report | `build_report.py` → `reports/evaluation_report.md` |

## How regression testing works
`baselines/baseline.json` stores aggregate metrics and per-question pass/fail for the baseline config.
A candidate (changed chunking, top-k, prompt, model) is evaluated the same way and **fails** if any tracked metric drops
more than 5 points (the release rule in the KB's own policy doc) or any previously-passing question now fails.
After an *intentional* improvement: `python run_regression.py --save-baseline` and commit the new baseline.

Candidate configs: `tiny_chunks_top1` (retrieval change), `terse_prompt` (shorter answers / prompt v2 with an LLM),
`wider_retrieval` (neutral change). Add your own in `pipeline.CONFIGS`.

## Honest caveats
* The Day 10 golden questions weren't available, so this ships a fresh 20-question set over a fictional-company KB
  (so models can't answer from memory). Swap in your own `kb.json` + `golden_dataset.json` – same schema.
* The offline generator is extractive (deterministic) so baselines are reproducible; real LLM behaviour is covered by
  the `llm`/`ragas` tests. Ragas results are **not** included in the shipped report because no API key was available when it was generated.
* The abstention threshold (0.28) was calibrated on the same golden set – use a held-out split in real projects.
* Lexical metrics are proxies; LLM judges are noisy. Keep human review in the loop.
