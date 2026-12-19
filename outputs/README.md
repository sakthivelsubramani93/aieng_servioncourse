# Outputs

| File | What it is |
|---|---|
| `example_scripted_trace.md` | Loop trace produced **offline** (`python -m examples.offline_demo`). The model's replies are **scripted**; the tools (parser, search, calculator, citation check) are real. Not real model behaviour. |
| `agent_samples.md` / `.json` | **Your real sample outputs.** Generate with `python -m examples.run_samples` (needs Ollama). Commit these as the "sample queries and responses" deliverable. |
| `workflow_vs_agent.csv` | Optional comparison from `python -m examples.compare_workflow_vs_agent`. |
