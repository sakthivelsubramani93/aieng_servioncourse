"""Regenerate notebook/Day13_LangGraph_Basics.ipynb from the package sources.

The notebook is self-contained (so it runs in Google Colab without uploading anything):
each module's code is placed in a cell with its intra-package imports removed.
Usage:  python scripts/build_notebook.py
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "day13_workflow")
OUT = os.path.join(ROOT, "notebook", "Day13_LangGraph_Basics.ipynb")


def module_source(name: str) -> str:
    with open(os.path.join(PKG, f"{name}.py"), encoding="utf-8") as fh:
        text = fh.read()
    text = re.sub(r'^""".*?"""\n', "", text, count=1, flags=re.S)       # drop module docstring
    lines = [l for l in text.splitlines() if not l.startswith("from day13_workflow")]
    return f"# ---- {name}.py ----\n" + "\n".join(lines).strip() + "\n"


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(True)}


def code(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": text.strip("\n").splitlines(True)}


cells = [
    md("""
# 🚀 Day 13/30 – LangGraph Basics: State, Nodes, Edges & Conditional Routing

**Workflow:** `Intake → Retrieve → Draft → Validate`, with conditional routing that **retries / refines** when validation fails.

| Concept | Where you will see it |
|---|---|
| **StateGraph** | `build_graph()` |
| **State** | `GraphState` (a `TypedDict` with a reducer on `trace`) |
| **Nodes** | `intake`, `retrieve`, `draft`, `validate`, `refine`, `finalize`, `fallback`, `clarify` |
| **Edges** | `add_edge(...)` – fixed transitions, incl. the `refine → retrieve` loop |
| **Conditional routing** | `route_after_intake`, `route_after_validation` |

> ✅ Runs **fully offline** with a deterministic mock LLM. If you add an `OPENAI_API_KEY` (Colab *Secrets*), the draft step uses a real model automatically.
"""),
    md("## 1. Install"),
    code("!pip -q install langgraph openai"),
    md("## 2. (Optional) Use a real LLM\nAdd `OPENAI_API_KEY` in Colab → 🔑 *Secrets*. Skip this cell to stay on the offline mock."),
    code("""
import os
try:
    from google.colab import userdata
    os.environ["OPENAI_API_KEY"] = userdata.get("OPENAI_API_KEY")
    print("OPENAI_API_KEY loaded from Colab secrets")
except Exception:
    print("No Colab secret found -> using the offline MockLLM")
"""),
    md("## 3. Configuration & text helpers\nSmall knobs (retry limit, thresholds) and a tiny stemmer/topic extractor – no external NLP libraries."),
    code(module_source("config")),
    code(module_source("text_utils")),
    md("""
## 4. State
The state is the **shared memory** every node reads from and writes to. `trace` uses the reducer `operator.add`, so nodes *append* to it instead of overwriting it.

⚠️ **LangGraph gotcha:** a node name can't equal a state key – that's why node `draft` writes to `draft_text`.
"""),
    code(module_source("state")),
    md("## 5. Knowledge base & retriever\nA tiny in-memory corpus and a transparent keyword retriever (swap for a vector store later)."),
    code(module_source("knowledge_base")),
    code(module_source("retriever")),
    md("## 6. LLM adapters\n`MockLLM` (offline) and `OpenAILLM` (used automatically when a key exists)."),
    code(module_source("llm")),
    md("""
## 7. Validator
Four checks – **relevance, completeness, grounding (citations), length**. Any failed check produces an issue that the router uses to decide whether to retry.
"""),
    code(module_source("validation")),
    md("""
## 8. Nodes & routing functions
* **Nodes** do the work and return *only* the keys they change.
* **Routing functions** only *decide*: they read the state and return a label, which maps to the next node.
"""),
    code(module_source("nodes")),
    md("""
## 9. Build the StateGraph
`add_node` → `add_edge` → `add_conditional_edges` → `compile()`.
"""),
    code(module_source("graph")),
    code(module_source("reporting")),
    code("app = build_graph()\nprint('Graph compiled ✅')"),
    md("## 10. Workflow diagram"),
    code("""
print(get_mermaid(app))
try:
    from IPython.display import Image, display
    display(Image(app.get_graph().draw_mermaid_png()))   # needs internet (mermaid.ink)
except Exception as exc:
    print("PNG rendering skipped:", exc)
"""),
    md("""
## 11. Run it
### Scenario 1 – retry → refine → success
The first retrieval is deliberately small (`top_k=2`), so the draft misses the topic **state**. Validation fails → `refine` widens retrieval and boosts the missing topic → second attempt passes.
"""),
    code("""
q1 = "Explain how state, nodes, edges and conditional routing work together in a LangGraph workflow."
for update in stream_workflow(q1, app):
    for node, payload in update.items():
        print(format_update(node, payload))
"""),
    code("result1 = run_workflow(q1, app)\nprint(format_run(q1, result1))"),
    md("### Scenario 2 – passes on the first attempt"),
    code("q2 = 'What is a StateGraph?'\nprint(format_run(q2, run_workflow(q2, app)))"),
    md("### Scenario 3 – retries exhausted → fallback\nNothing relevant exists in the knowledge base, so the loop stops after `max_attempts` and returns a partial answer with caveats instead of looping forever."),
    code("q3 = 'Explain vector database sharding strategies and quantum encryption.'\nprint(format_run(q3, run_workflow(q3, app)))"),
    md("### Scenario 4 – unclear request → clarification\nThe *first* conditional edge (after `intake`) sends this straight to `clarify`."),
    code("q4 = 'hi there'\nprint(format_run(q4, run_workflow(q4, app)))"),
    md("## 12. Summary of all routes"),
    code("""
rows = []
for q in (q1, q2, q3, q4):
    s = run_workflow(q, app)
    rows.append((s["status"], s["attempts"], q[:60]))
print(f"{'status':<22}{'attempts':<10}query")
for status, attempts, q in rows:
    print(f"{status:<22}{attempts:<10}{q}")
"""),
    md("""
## 13. Try it yourself
1. Lower `max_attempts` to `1` and re-run Scenario 1 – what status do you get?
2. Add a new document to `KNOWLEDGE_BASE` and ask about it.
3. Replace `KeywordRetriever` with a vector store (FAISS/Chroma).
4. Add an LLM-as-judge check to `validate_draft`.
5. Add a `MemorySaver` checkpointer: `graph.compile(checkpointer=MemorySaver())`.

**Key takeaway:** reliable agents come from *structured workflows* – explicit state, focused nodes, and routing logic that handles failure.
"""),
]

nb = {
    "cells": cells,
    "metadata": {
        "colab": {"name": "Day13_LangGraph_Basics.ipynb", "provenance": []},
        "kernelspec": {"display_name": "Python 3", "name": "python3"},
        "language_info": {"name": "python"},
    },
    "nbformat": 4,
    "nbformat_minor": 4,
}

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(nb, fh, indent=1)
print("Wrote", OUT, f"({len(cells)} cells)")
