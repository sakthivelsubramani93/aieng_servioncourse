# FDE Day 19 – Tracing & Observability (Langfuse + LangGraph)

Adds production-style observability to the Day 18 multi-agent workflow
(**Requirement Analysis → Knowledge Retrieval → Solution Design → Quality Review**).
Every run becomes one Langfuse **trace**; every stage, LLM call and tool attempt is a **span**.

## Project layout
```
src/fde_obs/
  config.py      settings + LLM factory (OpenAI or Gemini)
  tracing.py     Step 1  Langfuse client, callback handler, safe helpers
  agents.py      Steps 2-3  stage nodes (spans), per-stage latency + token/cost capture
  tools.py       Step 6  retrieval tool with retries, timeout, simulated failures
  graph.py       LangGraph definition
  workflow.py    traced entry point, scores, scenario runner
  metrics.py / pricing.py / reporting.py   Steps 4-5 aggregation & reports
run_demo.py            CLI runner
scripts/analyze_traces.py   Step 7 pull traces back + optimisation signals
notebook/Day19_Tracing_Observability_Colab.ipynb   self-contained Colab notebook
docs/                  dashboard analysis guide + optimisation recommendations
tests/                 offline unit tests (no keys needed)
```

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # add Langfuse keys + OPENAI_API_KEY (or GOOGLE_API_KEY)
python run_demo.py                    # all 5 scenarios, one Langfuse session
python run_demo.py --scenarios happy  # single run
pytest -q                             # offline tests
python scripts/analyze_traces.py      # Step 7 helper
```
Langfuse keys: create a free project at https://cloud.langfuse.com → Settings → API Keys.
Without keys the workflow still runs (untraced) and local latency/token reports are still produced.

## Scenarios (Step 6)
| scenario | what happens | expected trace |
|---|---|---|
| `happy` | everything works | all green, 4 stage spans |
| `flaky` | first retrieval attempt fails (503) | 1 ERROR `kb_search_attempt`, then success |
| `tool_error` | retrieval always fails | 3 ERROR attempts, tool span WARNING, run `degraded`, design notes assumptions |
| `timeout` | retrieval exceeds time budget | `ToolTimeoutError` attempts, run `degraded` |
| `llm_error` | design stage uses an invalid model | ERROR on `solution_design`, run `failed` |

## What gets captured
| Requirement | Where |
|---|---|
| Traces / spans per stage | `@observe` root + LangChain `CallbackHandler` (nodes + LLM calls) |
| Latency | Langfuse span timings + local `timings` in state → `reports/run_summary.*` |
| Tokens & cost | `usage_metadata` per stage → Langfuse usage/cost + local estimate (`pricing.py`) |
| Failures | ERROR/WARNING span levels, `workflow_health` score, `errors` list |
| Filtering | session id per batch, tags `day19`, `scenario:<name>`, scores `total_latency_s`, `estimated_cost_usd`, `workflow_health` |

See `docs/DASHBOARD_ANALYSIS_GUIDE.md` (Step 7) and `docs/OPTIMIZATION_RECOMMENDATIONS.md`.

## Notes
* Pinned to Langfuse Python SDK **v3** (`langfuse>=3,<4`). v2/v4 APIs differ.
* `pricing.py` holds approximate prices for local estimates – verify before relying on them.
* The Day 18 code wasn't available when this was written, so the graph is rebuilt with the same stage layout.
