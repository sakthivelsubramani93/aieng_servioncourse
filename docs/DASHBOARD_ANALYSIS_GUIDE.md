# Step 7 – Dashboard analysis guide

After `python run_demo.py`, open Langfuse → **Tracing** and filter by tag `day19` (or by the session id printed in the console).

## Expected trace tree (structure, not measured data)
```
fde-day19:<scenario>                       <- trace (session, user, tags, scores)
└─ fde-day19-multi-agent-workflow          <- root span (@observe)
   └─ LangGraph
      ├─ requirement_analysis
      │   └─ requirement_analysis_llm      <- generation: model, prompt, tokens, cost
      ├─ knowledge_retrieval
      │   └─ knowledge_retrieval_tool
      │       ├─ kb_search_attempt         <- ERROR on failed attempts
      │       └─ kb_search_attempt
      ├─ solution_design
      │   └─ solution_design_llm
      └─ quality_review
          └─ quality_review_llm
```

## What to check
1. **Latency** – open the trace timeline; the widest bar is the bottleneck. Compare with the local `stage_time_share_pct` in `reports/run_summary.md`. In the `happy` run, LLM stages normally dominate; in `tool_error`/`timeout`, retrieval retries + backoff will.
2. **Tokens & cost** – click any `*_llm` generation: input/output tokens and cost. Tracing → Dashboards: cost by model, tokens by trace. Compare Langfuse cost vs `estimated_cost_usd` score.
3. **Failures** – Tracing → filter *Level = ERROR/WARNING*. Open `kb_search_attempt` spans to see the exception message; check `workflow_health` score (1 success / 0.5 degraded / 0 failed).
4. **Session comparison** – Sessions tab → open the batch; scenarios appear side by side.
5. **Scores** – filter traces by `total_latency_s > X` or `workflow_health < 1` to find outliers.

## Record your findings (fill in after your run)
| Question | Your observation |
|---|---|
| Slowest stage in `happy`? | |
| Avg tokens / cost per run? | |
| Which stage uses most tokens? | |
| Retry overhead in `tool_error`? | |
| What did `llm_error` look like in the trace? | |
