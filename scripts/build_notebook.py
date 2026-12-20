"""Regenerate notebook/Day14_Human_Approval_HITL.ipynb from the package sources (self-contained for Colab)."""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "day14_hitl")
OUT = os.path.join(ROOT, "notebook", "Day14_Human_Approval_HITL.ipynb")


def module_source(name: str) -> str:
    with open(os.path.join(PKG, f"{name}.py"), encoding="utf-8") as fh:
        text = fh.read()
    text = re.sub(r'^""".*?"""\n', "", text, count=1, flags=re.S)                    # module docstring
    text = re.sub(r"^from day14_hitl[^\n]*\((?:.|\n)*?\)\n", "", text, flags=re.M)   # multi-line intra-package imports
    lines = [l for l in text.splitlines() if not l.startswith("from day14_hitl")]    # single-line ones
    return f"# ---- {name}.py ----\n" + "\n".join(lines).strip() + "\n"


def md(t):
    return {"cell_type": "markdown", "metadata": {}, "source": t.strip("\n").splitlines(True)}


def code(t):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": t.strip("\n").splitlines(True)}


cells = [
    md("""
# 🚀 Day 14/30 – Human Approval: Human-in-the-Loop AI Agents

Builds on Day 13: the LangGraph workflow now **pauses for a human** before AI-generated implementation recommendations are accepted.

```
intake → generate → ⏸ approval (interrupt) → finalize
                ↑            │ reject / changes
             revise ←────────┘        errors → handle_error → retry or fail
```

| Concept | Where |
|---|---|
| **Interrupt** | `interrupt(payload)` inside the `approval` node |
| **Checkpointer** | `MemorySaver` + `thread_id` – stores the paused state |
| **Workflow resumption** | `app.stream(Command(resume=decision), config)` |
| **Approve / Reject / Request changes** | `parse_decision` + `route_after_approval` |
| **Retry & error handling** | `generate` catches failures → `handle_error` → retry or `fail`; rejected proposals → `revise` |

✅ Runs **offline** with a mock LLM. Add `OPENAI_API_KEY` (Colab Secrets) to use a real model.
"""),
    md("## 1. Install"),
    code("!pip -q install langgraph openai"),
    md("## 2. (Optional) real LLM"),
    code("""
import os
try:
    from google.colab import userdata
    os.environ["OPENAI_API_KEY"] = userdata.get("OPENAI_API_KEY")
    print("OPENAI_API_KEY loaded from Colab secrets")
except Exception:
    print("No Colab secret found -> using the offline MockLLM")
"""),
    md("## 3. Config, state and decision parsing\nThe human's reply is validated too – an unusable answer must never crash the workflow."),
    code(module_source("config")),
    code(module_source("state")),
    code(module_source("decisions")),
    md("## 4. Recommendation validation & reporting\nA malformed LLM answer counts as a **failed generation**, which triggers the retry path."),
    code(module_source("recommendations")),
    code(module_source("reporting")),
    md("## 5. LLM adapters\n`MockLLM` (offline), `FlakyLLM` (fails on purpose, to demo error handling) and `OpenAILLM`."),
    code(module_source("llm")),
    md("""
## 6. Nodes & routers – the heart of Day 14
The **`approval` node** calls `interrupt(payload)`:

1. The graph **stops** and the payload (the approval request) is returned to the caller; the state is saved by the checkpointer.
2. When we call `Command(resume=value)`, the node **re-runs from its first line** and `interrupt()` now returns `value`.

⚠️ Because the node re-runs, keep it free of side effects *before* `interrupt()`.
"""),
    code(module_source("nodes")),
    md("## 7. Build the graph\nA **checkpointer is required** – without it there is nothing to resume from."),
    code(module_source("graph")),
    code(module_source("reviewers")),
    code("print(get_mermaid(build_graph(MockLLM())))"),
    md("### Workflow diagram"),
    code("""
try:
    from IPython.display import Image, display
    display(Image(build_graph(MockLLM()).get_graph().draw_mermaid_png()))   # needs internet (mermaid.ink)
except Exception as exc:
    print("PNG rendering skipped:", exc)
"""),
    md("""
## 8. Pause → inspect → resume, step by step
First, *manually*: start the run, see that it is **paused**, then resume with a decision.
"""),
    code("""
REQ = ("Build an internal support assistant that answers employee questions from company documents "
       "and creates helpdesk tickets when it cannot answer.")

saver = MemorySaver()
app = build_graph(MockLLM(), saver)
config = new_config("demo-thread-1")

paused = start(app, REQ, config, on_event=lambda n, u: print(format_event(n, u)))
print("\\npaused? ", paused.paused, "| waiting at:", paused.next_nodes)
print("final_report released yet? ", "final_report" in paused.state)
print()
print(format_approval_request(paused.payload))
"""),
    md("Nothing has been released – the workflow is **frozen at the checkpoint**. Now the human decides (resuming even works from a *new* app object, as long as it shares the checkpointer):"),
    code("""
app_again = build_graph(MockLLM(), saver)          # a brand-new app instance, same checkpointer + thread_id
done = resume(app_again, "approve", config, on_event=lambda n, u: print(format_event(n, u)))
print("\\npaused? ", done.paused, "| status:", done.state["status"])
print()
print(done.state["final_report"])
"""),
    md("""
## 9. Human intervention scenarios
Seven scripted scenarios (a `ScriptedReviewer` plays the human) covering **every route**.
"""),
    code("""
def run_scenario(title, decisions, llm_failures=0, **opts):
    print("\\n" + "#" * 78 + f"\\n# {title}\\n" + "#" * 78)
    llm = FlakyLLM(MockLLM(), llm_failures) if llm_failures else MockLLM()
    app = build_graph(llm)
    reviewer = ScriptedReviewer(decisions)
    result = drive(app, REQ, reviewer, new_config(), on_event=lambda n, u: print(format_event(n, u)), **opts)
    print(f"\\nSTATUS: {result.state['status'].upper()}\\n")
    print(result.state["final_report"])
    return result.state
"""),
    md("### 9.1 Approve immediately"),
    code('s1 = run_scenario("Approve immediately", ["approve"])'),
    md("### 9.2 Request changes → regenerate → approve"),
    code('s2 = run_scenario("Request changes, then approve", [{"action": "changes", "feedback": "Add security hardening and monitoring."}, "approve"])'),
    md("### 9.3 Reject → a *different approach* is proposed → approve"),
    code('s3 = run_scenario("Reject, then approve alternative", [{"action": "reject", "feedback": "Too expensive for us, we prefer open-source."}, "approve"])'),
    md("### 9.4 Invalid human replies are handled and the question is re-asked"),
    code('s4 = run_scenario("Invalid replies", ["maybe", {"action": "changes", "feedback": ""}, "approve"])'),
    md("### 9.5 Rejected repeatedly → review limit → nothing is approved"),
    code('s5 = run_scenario("Rejected 3 times", [{"action": "reject", "feedback": "Not what we need."}] * 3)'),
    md("### 9.6 LLM fails twice → automatic retries recover → human approves"),
    code('s6 = run_scenario("Transient LLM failures", ["approve"], llm_failures=2)'),
    md("### 9.7 LLM keeps failing → graceful failure (the human is never bothered)"),
    code('s7 = run_scenario("Persistent LLM failure", [], llm_failures=99)'),
    md("## 10. Summary"),
    code("""
print(f"{'scenario':<34}{'status':<10}{'versions':<10}review rounds")
for name, s in [("approve immediately", s1), ("changes then approve", s2), ("reject then approve", s3),
                ("invalid replies", s4), ("rejected 3x", s5), ("LLM fails 2x", s6), ("LLM always fails", s7)]:
    print(f"{name:<34}{s['status']:<10}{str(s.get('version')):<10}{s.get('review_rounds')}")
"""),
    md("""
## 11. Be the reviewer (interactive)
Run the next cell and type `approve`, `reject` or `changes` when asked. (Skip it if you only want the automatic demos.)
"""),
    code("""
interactive_app = build_graph(get_llm())
result = drive(interactive_app, REQ, ConsoleReviewer(), new_config(), on_event=lambda n, u: print(format_event(n, u)))
print("\\nSTATUS:", result.state["status"].upper())
print(result.state["final_report"])
"""),
    md("""
## 12. Try it yourself
1. Set `max_review_rounds=1` and reject once – what status do you get?
2. Add a `"high-risk"` rule: auto-require approval only when any recommendation has `risk == "high"`.
3. Swap `MemorySaver` for a persistent checkpointer (SQLite/Postgres) so a pause survives a restart.
4. Let the human **edit** the recommendations directly (resume with a modified list instead of a verdict).

**Key takeaway:** a powerful agent isn't only autonomous – it is *accountable*. Interrupts + checkpoints keep critical decisions under human control.
"""),
]

nb = {"cells": cells,
      "metadata": {"colab": {"name": "Day14_Human_Approval_HITL.ipynb", "provenance": []},
                   "kernelspec": {"display_name": "Python 3", "name": "python3"}, "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 4}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(nb, fh, indent=1)
print("Wrote", OUT, f"({len(cells)} cells)")
