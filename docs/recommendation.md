# Framework recommendation

## Short version

- **Start with CrewAI** when the work is a linear hand-off between named specialists, you want a prototype quickly, and the people reading it are not all engineers.
- **Choose LangGraph** when the flow has loops, branches, human approval points or long-running state, or when you need to control and test exactly what each step does.
- **For this exact workflow** (analyst, researcher, reviewer, one bounded revision loop) either works. We would ship the LangGraph version: the loop is declared rather than hand-written, calls are fewer because the tool plan is explicit, and each step is ordinary code that is easy to test. We would keep CrewAI for a demo or a fast spike.

## Decision guide

| If your requirement is... | Lean towards |
|---|---|
| Role-based pipeline, mostly sequential | CrewAI |
| Agents should decide for themselves which tools to use and in what order | CrewAI (agent loop), or a ReAct sub-agent inside a LangGraph node |
| Review/approve/revise cycles, retries, branches by result | LangGraph |
| Strict cost and latency control | LangGraph |
| Pause for a human decision, resume later | LangGraph (per its documentation on interrupts and persistence; not exercised here) |
| Auditable, testable steps for a regulated process | LangGraph |
| Stakeholders must read the design | CrewAI roles and tasks, or the LangGraph diagram |

## Regardless of framework (lessons from this build)

1. **Define the contract once.** Shared Pydantic schemas and one role/task definition kept both implementations honest and made parity testable.
2. **Validate every handoff.** A malformed artifact should be rejected before the next agent sees it.
3. **Do not rely on an LLM reviewer alone.** The coverage and citation checks are deterministic and override an approval when they find a problem.
4. **Bound every loop** and end with an explicit `needs_human_review` state, never a silent pass.
5. **Test with a scripted model.** The scripted server exercises the real framework code, tools and checks without GPUs or flakiness, then run real models to judge quality.
6. **Account for tokens at the LLM level** and log the handoff trace.
7. **Size the model and the context window.** Multi-step agent prompts are long; set Ollama's context length (`OLLAMA_CONTEXT_LENGTH=8192` or more), and expect 3B-class models to struggle with tool calling and long structured output. This project defaults to `llama3.1:8b`.
8. **Turn off what you do not need** (CrewAI telemetry is disabled in this repo).

## What this project did not verify

- Behaviour with a real model: answer quality, tool-selection reliability and latency. Generate outputs with `python -m examples.run_both` and judge them yourself.
- Whether Ollama's OpenAI-compatible endpoint honours CrewAI's structured-output request with your model. The tests use a scripted server that mimics the wire format.
- Production concerns such as persistence, tracing and concurrency.
