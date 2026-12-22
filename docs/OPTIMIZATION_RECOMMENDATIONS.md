# Performance optimisation recommendations

Use your own traces to confirm which apply; these are the usual levers for this pipeline.

## Latency
* **Run independent stages in parallel.** Retrieval depends on the analysis only for query enrichment – retrieve on the raw requirement in parallel with analysis (LangGraph fan-out) and merge.
* **Right-size models per stage.** Analysis and review are short, structured tasks → small/fast model; reserve the larger model for solution design.
* **Cap output.** Set `max_tokens` per stage; prompts already request word limits.
* **Stream** the final design to the user to cut perceived latency.
* **Tune retry policy.** Timeout × (retries+1) + backoff is the worst-case retrieval stall (default ≈ 2s×3 + 1.5s). Use a circuit breaker so a known-down vector store fails fast instead of retrying every request.

## Cost
* **Trim context**: pass the top-k snippets only (already 3) and truncate long analysis text.
* **Cache** repeated requirements/retrieval results (semantic or exact-match).
* **Prompt versioning** in Langfuse Prompt Management → compare cost/quality per version.
* Alert on `estimated_cost_usd` per trace and daily spend.

## Reliability
* Keep graceful degradation (design continues with an explicit "assumptions" note) – track `workflow_health < 1` rate as an SLO.
* Add LLM fallbacks (secondary model/provider) for `llm_error` style failures instead of failing the run.
* Add alerts: error-rate, p95 latency, retrieval degraded-rate.

## Quality (next step)
* Attach LLM-as-judge scores (groundedness/relevance) to traces and build a Langfuse dataset from good/bad traces for regression tests.
