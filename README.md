# fde-day14-Human-Approval

**Day 14/30 - AI Engineer (FDE) journey: Human-in-the-Loop AI Agents**

Extends the Day 13 LangGraph workflow with a **human approval checkpoint**: the agent generates implementation recommendations, **pauses** with `interrupt()`, and only continues after a human **approves**, **rejects**, or **requests changes**. Failed or rejected recommendations are retried, and every failure path ends gracefully.

## Project layout

```
fde-day14-Human-Approval/
├── day14_hitl/
│   ├── state.py            # GraphState (+ reducers for trace and decision_history)
│   ├── nodes.py            # nodes (incl. the interrupt) + routing functions
│   ├── graph.py            # build_graph(checkpointer), start / resume / drive helpers
│   ├── decisions.py        # parse + validate the human's reply
│   ├── recommendations.py  # validation of generated recommendations
│   ├── llm.py              # MockLLM, FlakyLLM (simulated failures), OpenAILLM (optional)
│   ├── reviewers.py        # ScriptedReviewer (demo/tests), ConsoleReviewer (you)
│   ├── reporting.py        # formatting + final report
│   ├── config.py           # limits and approach names
│   └── main.py             # CLI
├── notebook/Day14_Human_Approval_HITL.ipynb   # self-contained Google Colab notebook
├── tests/test_hitl.py
├── docs/workflow.md        # diagram + implementation notes
├── sample_outputs/         # demo_run.md / demo_run.json
└── scripts/build_notebook.py
```

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m day14_hitl.main --demo --save      # 7 scenarios with a simulated human reviewer
python -m day14_hitl.main --interactive      # YOU are the reviewer (type approve / reject / changes)
python -m day14_hitl.main --interactive --fail-llm 2     # ...and watch the retry logic recover
python -m day14_hitl.main --mermaid          # print the workflow diagram
python -m unittest discover -s tests -v      # tests
```

No API key is required. With `OPENAI_API_KEY` set, recommendations come from OpenAI instead of the mock.

## Google Colab

Upload `notebook/Day14_Human_Approval_HITL.ipynb` to Colab and **Run all** (self-contained; section 11 is optional and interactive).

## Core idea in 10 lines

```python
def approval_node(state):
    decision = interrupt({"type": "approval_request", "recommendations": state["recommendations"], ...})
    ...                                   # <- runs only after resume; `decision` is the human's reply

app = graph.compile(checkpointer=MemorySaver())              # required for pause/resume
app.stream(initial_state, config)                            # runs until the interrupt
app.stream(Command(resume={"action": "changes", "feedback": "add monitoring"}), config)   # resume
```

## Scenarios demonstrated (`sample_outputs/demo_run.md`)

| # | Scenario | Result |
|---|---|---|
| 1 | Approve immediately | approved (v1) |
| 2 | Request changes -> regenerate -> approve | approved (v2, security + monitoring added) |
| 3 | Reject -> different approach -> approve | approved (open-source approach) |
| 4 | Invalid replies (`maybe`, *changes* without text) | re-asked, then approved |
| 5 | Rejected 3 times | review closed, nothing approved |
| 6 | LLM fails twice | auto-retry recovers, then approved |
| 7 | LLM keeps failing | workflow `failed` gracefully, human never bothered |

## Deliverables checklist

- [x] Human approval checkpoint demo (`--demo`, `--interactive`, notebook section 8)
- [x] LangGraph interrupt and resume implementation (`nodes.py: approval_node`, `graph.py: start/resume`)
- [x] Approval / rejection workflow (approve, reject, request changes)
- [x] Retry and error-handling logic (`generate` -> `handle_error` -> retry/fail; `revise`; invalid-input loop)
- [x] Sample execution demonstrating human intervention (`sample_outputs/`)
- [x] Google Colab notebook (`notebook/`)

## Ideas to extend

Persistent checkpointer (SQLite/Postgres) · let the human edit recommendations directly · approval only for high-risk items · timeouts / escalation when nobody answers · web UI (FastAPI + button) driving `resume()`.
