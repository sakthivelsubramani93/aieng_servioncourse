# Day 18 - Integrated multi-agent workflow v1 (LangGraph supervisor)

**Requirement analysis -> Knowledge retrieval -> Solution design**, orchestrated by a supervisor with intelligent routing, shared state, bounded loops, timeouts, retries, fallbacks and one consolidated output. Offline and deterministic: no API key, no network.

![workflow](docs/workflow.png)

## Run it
```bash
pip install -r requirements.txt        # langgraph (tested 1.3.5, Python 3.13), pytest
python run_demo.py                     # 7 scenarios -> outputs/sample_executions.txt, outputs/final_example.json
python -m pytest -q tests              # 14 tests
```
Or open `notebook/day18_orchestration_colab.ipynb` in Colab and Run all (it writes the files itself).

## How it works
| Piece | Where | What |
|---|---|---|
| Shared state | `graph.py: State` | one `TypedDict`: request, spec, evidence, design, review, attempts, step, deadline, status; `trace` and `errors` are append-only (reducer `operator.add`) so every stage can see what happened |
| Stage 1 analyze | `agents.analyze_requirements` | request -> objectives (O1..), constraints, business domains, open questions |
| Stage 2 retrieve | `agents.retrieve_knowledge` | BM25 per objective over `kb/` (reused from Day 16), min-score filter, evidence items carry `doc#section` ids |
| Stage 3 design | `agents.design_solution` | one recommendation per objective, each with steps and references; objectives without evidence are flagged `grounded: false` |
| Reviewer | `agents.review_design` | checks every objective is grounded and every reference exists in the evidence |
| Supervisor | `graph.supervisor` | pure routing function over state (no domain work); every decision is logged with its reason |
| Final output | `graph.finalize` | status + reason, recommendations, deduplicated references, gaps, steps used, errors |

**Routing** (supervisor): no spec -> analyze; no known business domain -> `clarify` (asks the user, skips retrieval); no evidence -> retrieve; no design -> design; unchecked -> review; review fails with ungrounded objectives -> retrieve again *for those objectives only* (synonym + domain widening); otherwise finalize.

**Controls**
- *Bounded loops:* `max_steps=14` supervisor decisions; `max_retrieval_rounds=2` refinements (so at most 3 retrievals); then it finalizes with gaps flagged. Tested.
- *Timeouts:* each worker runs with a `5s` limit and the run has a `30s` deadline (`config.py`).
- *Errors:* each worker gets 2 retries with exponential backoff. Retrieval has a fallback (keep prior evidence, mark `degraded`); analyze/design/review have none, so a hard failure terminates cleanly with `status=terminated` and a reason.
- *Statuses:* `complete`, `complete_with_gaps`, `complete_degraded`, `needs_clarification`, `terminated`. The output never claims more than was achieved.

## Results (real runs, see `outputs/sample_executions.txt`)
Scenarios: happy path (5 steps) · ambiguous request routed to clarification · refinement that succeeds (`misplacing hardware` -> finds the lost-device policy on round 2) · unanswerable objective stops after 2 refinements with the gap flagged · retriever failing twice then recovering by retry · retriever hanging, cut at 0.3 s and degraded (0.67 s total vs a 3 s hang) · step budget cut-off. 14/14 tests pass, also from a fresh unzip.

## Honest limits
- **No LLM.** The agents are rule-based stand-ins (keyword/regex analysis, template design text). The orchestration is real; the "intelligence" is not. Each worker is replaceable through `build_graph(workers={...})` as long as it returns the same partial-state shape. I have not tested LLM-backed workers.
- **Retrieval quality is only BM25.** In the happy-path run the "lost laptop" objective's top hit is the onboarding guide (it mentions laptops); the correct security-policy passage is second. Recommendations quote passages; they don't reason about them.
- **Timeouts cannot kill threads.** A timed-out call is abandoned and its result discarded, but the thread may keep running until it finishes.
- **Refinement is modest.** Widening uses a small hand-written synonym table plus domain words, and a relevance guard stops domain words alone from grounding an objective. It helps on the cases I tested, not in general.
- Not tested: concurrency (parallel branches), persistence/checkpointing, human-in-the-loop interrupts, a LangGraph prebuilt `langgraph-supervisor` agent. I wrote the supervisor as an explicit router so the logic is visible.
- I did not watch the course video.
