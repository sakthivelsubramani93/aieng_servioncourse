# fde-day13-LangGraph-Basics

**Day 13/30 – AI Engineer (FDE) journey: LangGraph Basics – State, Nodes, Edges & Conditional Routing**

A small, fully working LangGraph workflow: **Intake → Retrieve → Draft → Validate**, with conditional routing that retries and refines the answer when validation fails (and falls back safely when it keeps failing).

## Project layout

```
fde-day13-LangGraph-Basics/
├── day13_workflow/
│   ├── state.py          # GraphState (TypedDict + reducer)
│   ├── nodes.py          # node functions + routing functions
│   ├── graph.py          # StateGraph assembly, run/stream helpers, Mermaid
│   ├── validation.py     # relevance / completeness / grounding / length checks
│   ├── retriever.py      # keyword retriever (swap for a vector store)
│   ├── knowledge_base.py # sample documents
│   ├── llm.py            # MockLLM (offline) + OpenAILLM (optional)
│   ├── text_utils.py     # tokenizer, stemmer, topic extraction
│   ├── config.py         # retry limit, thresholds
│   ├── reporting.py      # pretty printing
│   └── main.py           # CLI
├── notebook/Day13_LangGraph_Basics.ipynb   # self-contained Google Colab notebook
├── tests/test_workflow.py
├── docs/workflow.md      # diagram + implementation notes
├── sample_outputs/       # demo_run.md / demo_run.json
└── scripts/build_notebook.py
```

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m day13_workflow.main --demo                 # runs 4 scenarios covering every route
python -m day13_workflow.main --query "What is a StateGraph?" --stream
python -m day13_workflow.main --mermaid              # print the workflow diagram
python -m unittest discover -s tests -v              # run the tests
```

No API key is needed. To use a real model, copy `.env.example`, set `OPENAI_API_KEY`, and export it; the draft step switches to OpenAI automatically.

## Google Colab

Open `notebook/Day13_LangGraph_Basics.ipynb` in Colab (File → Upload notebook) and **Run all**. It is self-contained: nothing else needs uploading.

## What the demo shows

| # | Scenario | Route taken |
|---|---|---|
| 1 | Question on state, nodes, edges and routing | intake → retrieve → draft → validate ✗ → **refine** → retrieve → draft → validate ✓ → finalize |
| 2 | "What is a StateGraph?" | intake → retrieve → draft → validate ✓ → finalize |
| 3 | Topic missing from the knowledge base | … 3 failed attempts → **fallback** |
| 4 | "hi there" | intake → **clarify** |

See `sample_outputs/demo_run.md` for the full traces and `docs/workflow.md` for the diagram and design notes.

## Deliverables checklist

- [x] Functional LangGraph workflow (`day13_workflow/graph.py`)
- [x] StateGraph with nodes and edges (`graph.py`, `nodes.py`, `state.py`)
- [x] Conditional routing logic (`route_after_intake`, `route_after_validation`)
- [x] Sample execution results (`sample_outputs/`)
- [x] Workflow diagram and notes (`docs/workflow.md`)
- [x] Google Colab notebook (`notebook/`)

## Ideas to extend

Vector-store retriever (FAISS/Chroma) · LLM-as-judge validator · `MemorySaver` checkpointer · human-in-the-loop approval before `finalize`.
