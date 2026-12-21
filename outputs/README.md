# Outputs

| File | What it is |
|---|---|
| `example_scripted_crewai.md`, `example_scripted_langgraph.md` | Reports from the **offline scripted demo** (`python -m examples.offline_demo`). The model replies are pre-written by the repo author; the frameworks, tools, retrieval, validation, guardrail, automatic checks and handoffs are real. **Not real model output.** |
| `<request>_crewai.md`, `<request>_langgraph.md`, `comparison_run.md/csv` | **Your real sample execution results.** Generate with `python -m examples.run_both` (needs Ollama) and commit them. |
