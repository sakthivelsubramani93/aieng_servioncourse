# Business value and metrics

| Metric | Value | Basis |
|---|---|---|
| Tests | 18 methods pass, 9 acceptance scenarios | `reports/validation_report.md` |
| Latency | see table | `reports/preflight.md`, in-process, no network or LLM |
| Model cost of this demo | $0 | no LLM call by default |
| Cost of the full Day 26 design | about $1,311/month for 11,000 requests | estimate for a design not yet built |
| Time saved | **not measured** | |

**Hypothesis:** hours saved = drafts × (manual hours − review hours). Example with assumed values: 40 × (3 − 1) = 80 hours a month.

**Pilot to test it:** take 10 past requirements; time a manual draft and an assisted, reviewed draft for each; have a solution lead score both for missing or wrong items without knowing which is which. Use different people or alternate the order, so learning does not bias the times.
