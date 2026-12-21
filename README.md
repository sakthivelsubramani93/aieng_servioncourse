# Multi-Agent Collaboration: CrewAI vs LangGraph

A 3-role multi-agent prototype, implemented **twice** (CrewAI and LangGraph) so the frameworks can be compared on the same workflow, with the same schemas, prompts, tools, retrieval and checks. Runs on a free local model with Ollama.

> **Safety:** use only approved tools and never send confidential or personal data to an LLM. The knowledge base is a fictional product ("Zentrix Cloud"). CrewAI telemetry is disabled by this repo. Check with IT before installing software on a company laptop.

## The workflow

```
User request ─► Agent 1 Requirement Analyst ─► Specification
             ─► Agent 2 Technical Researcher (search_documents, calculate) ─► ResearchNotes (cited)
             ─► Agent 3 Solution Reviewer ─► ReviewReport
                   │  automatic checks: every must-have covered? every citation retrieved?
                   ├─ revise (bounded) ─► back to the Researcher with the issues
                   └─ approve / out of rounds ─► consolidated implementation recommendations
```

| Deliverable | Where |
|---|---|
| Functional 3-role prototype | `multiagent/crew/build.py` (CrewAI), `multiagent/graph/build.py` (LangGraph) |
| Agent roles and task definitions | `multiagent/common/roles.py`, `docs/roles_and_tasks.md` |
| Communication and handoff implementation | `Task(context=...)` + callbacks (CrewAI); shared state + reducers (LangGraph); both log a `HandoffEvent` trace |
| CrewAI vs LangGraph comparison | `docs/crewai_vs_langgraph.md` |
| Sample execution results | run `python -m examples.run_both` (real model). `outputs/example_scripted_*.md` are scripted demos |
| Trade-offs and recommendation | `docs/recommendation.md` |

## Quick start

```bash
# 1. Ollama (free, local). Install from https://ollama.com, then:
OLLAMA_CONTEXT_LENGTH=8192 ollama serve &     # long agent prompts need a bigger context than the default
ollama pull llama3.1:8b                       # default model (~5 GB). 3B-class models often fail at tool use
ollama pull nomic-embed-text                  # only needed for --retrieval hybrid

# 2. Python 3.10+
python -m venv .venv && source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Run
python -m examples.offline_demo                 # no LLM needed: both frameworks with a scripted model
python -m examples.run_langgraph --sample order_sync
python -m examples.run_crewai --sample order_sync -v        # -v shows the agents working
python -m examples.run_both                     # all sample requests x both frameworks -> outputs/
python -m examples.run_langgraph "We need EU data residency and webhooks on a $100 budget"
```

Environment variables: `LLM_MODEL` (default `llama3.1:8b`), `OLLAMA_HOST`, `EMBED_MODEL`, `NUM_CTX` (default 8192).

## Layout

```
fde-day17-multi-agent/
├── multiagent/
│   ├── common/      # schemas, roles/tasks, tools, retrieval, checks, report, Ollama client, scripted mock server
│   ├── crew/        # CrewAI implementation
│   ├── graph/       # LangGraph implementation
│   └── scenario.py  # scripted replies for the offline demo and tests
├── data/            # fictional knowledge base (10 docs) + sample requests
├── docs/            # roles_and_tasks.md, crewai_vs_langgraph.md, recommendation.md, langgraph_graph.mmd
├── examples/        # offline_demo, run_crewai, run_langgraph, run_both
├── tests/           # 33 offline tests that run the REAL frameworks against a scripted server
├── notebooks/Day17_Multi_Agent_Colab.ipynb
└── outputs/
```

## Design decisions

- **Same contract, two frameworks.** One set of Pydantic schemas and one role/task text means differences in the output come from the framework, not the prompt. `tests/test_parity.py` asserts identical handoffs, outputs and report structure.
- **The scripted server.** `multiagent/common/mock_server.py` speaks both wire formats (Ollama `/api/chat` for LangGraph, OpenAI-compatible `/v1/chat/completions` with tool calls for CrewAI), so tests run the real CrewAI and LangGraph code paths without a model. Its replies are authored by hand: it proves the wiring, not model quality.
- **Deterministic reviewer checks.** An LLM reviewer can miss a requirement. Coverage and citation checks override an approval and force a revision.
- **Researcher tool use differs on purpose.** In CrewAI the agent chooses its tool calls (ReAct-style with native function calling). In LangGraph a node plans queries, runs the tools in code and then synthesises. That is a genuine framework difference and is discussed in the comparison doc.

## Tests

```bash
pip install -r requirements-dev.txt && pytest -q
```

## Known limits

- Real-model behaviour was not tested. Small models may produce invalid JSON, skip tool calls or ignore citation rules; `run_both.py` records failures instead of crashing.
- Both frameworks change fast (verified with crewai 1.15.x and langgraph 1.3.x).
- Retrieval is TF-IDF by default (`--retrieval hybrid` adds embeddings). The citation check proves a source was retrieved, not that it supports the claim.
- The review loop is bounded (`--max-revisions`, default 1). No persistence, streaming or concurrency.
