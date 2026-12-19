# AI Agent Foundations: Single-Agent Prototype

A from-scratch agent (no framework) that **parses requirements**, **searches a document repository**, **decides which tool to use next**, and **returns a consolidated, cited answer**. Runs on a free local model with Ollama.

> **Safety:** use only approved tools and never send confidential or personal data to an LLM. The knowledge base is a fictional product ("Zentrix Cloud"). Check with IT before installing software on a company laptop.

## What it does

```
User: "~50,000 API calls/day, data must stay in the EU, need webhooks, budget $150/month, 1 developer. Which plan?"

 plan ─► parse_requirements ─► search_documents (pricing) ─► search_documents (regions)
      ─► search_documents (webhooks) ─► calculate (cost) ─► final_answer with [file#section] citations
```
For "How do I authenticate API requests?" the agent should skip parsing and do a single search. That choice is the point.

## Concept map

| Concept | Where |
|---|---|
| Agent loop (observe, reason, act, evaluate) | `agent_foundations/agent.py` (`Agent.run`) |
| Tools | `agent_foundations/tools.py`: `parse_requirements`, `search_documents`, `read_document`, `calculate` |
| State management | `AgentState` (per run) + `Agent.history` (across turns) |
| Planning | `Agent._make_plan` (validated `Plan`, injected into the system prompt) |
| Workflow vs agent | `agent_foundations/workflow.py` (fixed pipeline baseline) and `docs/agent_workflow.md` |
| Autonomous decisions | The model picks one action per turn; code only validates and guards |

## Layout

```
fde-day12-agent-foundations/
├── agent_foundations/        # agent.py, tools.py, retriever.py, knowledge.py, workflow.py, llm.py, schemas.py ...
├── data/
│   ├── knowledge_base/       # 9 fictional markdown docs (includes conflicting old/new facts + a distractor)
│   └── sample_queries.json   # 7 queries with expected tools/keywords
├── docs/agent_workflow.md    # workflow diagram (Mermaid) + design notes   <- deliverable
├── examples/                 # run_agent.py, run_samples.py, compare_workflow_vs_agent.py, offline_demo.py
├── tests/                    # 35 offline tests (scripted LLM, no network)
├── notebooks/Day12_Agent_Foundations_Colab.ipynb
└── outputs/                  # sample outputs (see outputs/README.md)
```

## Quick start

```bash
# 1. Ollama (free, local). Install from https://ollama.com, then:
ollama serve &                      # skip if the app is already running
ollama pull llama3.2:3b             # chat model (~2 GB). Use llama3.2:1b on weak machines
ollama pull nomic-embed-text        # embeddings (optional: --retrieval lexical needs no embedding model)

# 2. Python
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Run
python -m examples.run_agent "How do I authenticate API requests?" --trace
python -m examples.run_agent                              # interactive chat with memory
python -m examples.run_samples                            # all sample queries -> outputs/agent_samples.md
python -m examples.compare_workflow_vs_agent              # workflow vs agent table
python -m examples.offline_demo                           # no LLM needed: loop mechanics with real tools
```

Python API:
```python
from agent_foundations import build_agent, OllamaClient
agent, retriever, parser = build_agent(OllamaClient(), retrieval="hybrid")
state = agent.run("We need EU data residency and webhooks. Which plan?")
print(state.pretty())          # plan, every step, answer, sources, stats
agent.run("What support do we get on that plan?")        # remembers the previous turn
```

## Design decisions

- **JSON action protocol instead of native tool calling.** Each turn the model returns `{"thought", "action", "args"}`, constrained by a JSON schema (Ollama `format`) and validated with Pydantic. It works with any model, shows exactly how tool use works under the hood, and reuses the Day 5 validate-and-retry pattern. Native tool calling is a drop-in alternative.
- **Retrieval needs no model.** `lexical` (TF-IDF) works offline; `hybrid` fuses TF-IDF and embeddings with Reciprocal Rank Fusion and falls back to lexical if embeddings fail.
- **The knowledge base contains traps on purpose:** the older rate-limit and webhook docs conflict with the newer changelog; an unrelated "internal events" doc is a distractor; HIPAA and on-prem are not documented at all.
- **Tool errors are observations, not exceptions,** so the model can recover.

## Tests

```bash
pip install -r requirements-dev.txt && pytest -q
```
Covers tools (parser, search, calculator safety, path traversal), the loop (repair, unknown action, repeated call, tool error, forced final answer, hallucinated citations), planning, memory across turns, and the workflow baseline.

## Deliverables checklist

- [x] Single-agent prototype: `agent_foundations/agent.py`
- [x] Requirement parsing tool: `parse_requirements` (`LLMRequirementParser` + rule-based fallback)
- [x] Document search tool: `search_documents`, `read_document`
- [ ] Sample queries and responses: run `python -m examples.run_samples` and commit `outputs/agent_samples.md`
- [x] Agent workflow diagram and notes: `docs/agent_workflow.md`

## Known limits

- A 3B model can pick the wrong tool, skip parsing, or ignore the "cite sources" rule. The checks in `run_samples.py` are heuristics, so read the answers.
- The citation check proves a source was *retrieved*, not that it supports the claim.
- The step loop is sequential and has no re-planning; tools have no side effects. Add approval gates before giving an agent tools that change things.
- Token counts are estimates unless `tiktoken` is installed.
