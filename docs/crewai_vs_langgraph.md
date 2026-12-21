# CrewAI vs LangGraph: same workflow, two implementations

Versions used to build and test: **crewai 1.15.x**, **langgraph 1.3.x**. Both frameworks change quickly; re-check the docs before relying on any detail.

Source files compared: `multiagent/crew/build.py` and `multiagent/graph/build.py`. Shared code (schemas, roles, tools, checks, report, retrieval) is identical.

## 1. Concept mapping

| Idea | CrewAI | LangGraph |
|---|---|---|
| Unit of work | `Agent` (role, goal, backstory, tools, llm) + `Task` (description, expected_output, agent) | A node: a plain function `state -> partial state` |
| Handoff | `Task(context=[...])`: previous outputs are put into the next prompt for you | You read and write a shared `State` (TypedDict) |
| Structured output | `Task(output_pydantic=Model)` | You call a helper that validates against `Model` (`structured()` here) |
| Validation gate | `Task(guardrail=fn, guardrail_max_retries=2)` | Validator callback in your helper, or a node/conditional edge |
| Tool use | Agent decides when to call tools (native function calling via the LLM) | You decide: here a node plans queries, runs the tools in code, then synthesises |
| Control flow | `Process.sequential` (or hierarchical). Loops are glue code | Edges; `add_conditional_edges` gives loops and branches |
| Shared mutable data | Only via task context, or a side object your tools write to (`RunContext`) | The state, with reducers (list concat, dict merge) |
| Visualise | Logs (`verbose=True`) | `get_graph().draw_mermaid()` renders the real graph |

## 2. The same step in each framework

Researcher with a guardrail (CrewAI):
```python
tasks["researcher"] = Task(
    description=TASKS["researcher"]["description"] + "{revision_block}",
    expected_output=TASKS["researcher"]["expected_output"],
    agent=researcher, context=[tasks["analyst"]],          # <- handoff
    output_pydantic=ResearchNotes,
    guardrail=researcher_guardrail, guardrail_max_retries=2,
    callback=emit("Technical Researcher", "Solution Reviewer", "ResearchNotes", summarize_notes))
```
Researcher node (LangGraph):
```python
def researcher(state: State) -> dict:
    spec = Specification.model_validate(state["spec"])               # <- handoff: read the state
    plan = structured(client, system_prompt("researcher"), ..., SearchPlan)
    passages = {c.cite: c for q in plan.queries for c in search_passages(retriever, q)}
    notes = structured(client, system_prompt("researcher"), user, ResearchNotes, validator=check)
    return {"notes": notes.model_dump(), "retrieved": list(passages), "events": [...]}
```
The revision loop:
```python
# CrewAI: plain Python around kickoff (a sequential crew has no loop)
while True:
    crew, tasks = build_crew(llm, ctx, events, spec=spec)
    crew.kickoff(inputs={..., "revision_block": revision_block(feedback, notes)})
    ...
    if review.verdict == "approve" or revision >= max_revisions: break

# LangGraph: declared in the graph
g.add_conditional_edges("reviewer", route, {"researcher": "researcher", "finalize": "finalize"})
```

## 3. What was measured here

All numbers below come from the **scripted** scenario (`python -m examples.offline_demo`, `tests/test_parity.py`), where the model replies are fixed. They describe structure and wiring, **not** model quality, speed or cost with a real model.

| Metric | CrewAI | LangGraph |
|---|---|---|
| Implementation size (`build.py`, non-blank non-comment lines) | 133 | 124 |
| AST statements | 94 | 91 |
| LLM calls for the scenario (1 analyst, researcher + reviewer, 1 revision round) | 11 | 7 |
| Handoff sequence | identical | identical |
| Final structured outputs (spec, notes, review) | identical | identical |

Why 11 vs 7: CrewAI's researcher is an agent loop, so each tool call is another LLM request (4 tool-call requests plus a final answer in round 1, 2 plus a final in round 2). The LangGraph researcher node makes one planning call and one synthesis call, and runs the searches in code. The graph version is cheaper here because the tool plan is explicit. The CrewAI version lets the model decide to search again, call tools in a different order, or skip them, which is also what makes it less predictable. Size is similar; neither framework removes the need to write the schemas, prompts and checks.

## 4. Things found while building (verified against the installed versions)

CrewAI
- `Task(context=[...])` handoffs work as advertised: the analyst's specification text appeared in the researcher's and reviewer's prompts (asserted in `tests/test_crewai.py`).
- Native tool calling works with `LLM(model="ollama/...")` against Ollama's OpenAI-compatible endpoint (tested against a scripted server, not a real model).
- A guardrail receives the **raw text**; the parsed Pydantic object is not available yet, so the guardrail has to parse the text itself.
- A sequential crew has no loop: we rebuild a shorter crew for the revision round (glue code).
- `crew.kickoff().token_usage` over-counted when several agents shared one LLM object (43 requests reported for 11 real ones). We read the LLM-level usage counter instead.
- Closures as callbacks/guardrails trigger a harmless "cannot be saved in a checkpoint" warning; CrewAI cannot know a local model's context window (set it explicitly); anonymous telemetry is on by default (we set `CREWAI_DISABLE_TELEMETRY`).

LangGraph
- Reducers matter: without `Annotated[list, operator.add]` a node would overwrite the event log.
- `get_graph().draw_mermaid()` produced the real diagram with the conditional edges (`docs/langgraph_graph.mmd`), which doubles as documentation.
- Nodes are plain functions over a state dict, so a step is ordinary code; here they are tested through the compiled graph against a scripted model.
- You own the plumbing: retries, validation, prompt assembly and tool-calling decisions are code you write. A ReAct-style tool loop inside a node would be extra work (not implemented here).

## 5. Trade-offs

Ratings are the author's judgement from building this one workflow, not benchmarks.

| Dimension | CrewAI | LangGraph |
|---|---|---|
| Time to a first working prototype | Faster: roles and tasks read like a job description | Slightly slower: you define state, nodes and edges |
| Flexibility of control flow | Limited in a sequential crew; loops and branches need glue code (the docs describe Flows and a hierarchical process for more, not exercised here) | High: branches, loops and fan-out are first-class |
| Control and predictability | Lower: the agent decides how to use tools, and prompts are assembled for you | Higher: every step and every prompt is your code |
| Debuggability | Agent logs and callbacks; less visibility into the exact prompts unless you inspect requests | State you can inspect after each node; steps are ordinary code |
| Implementation complexity | Low for linear flows, grows with custom flow | Moderate up front, stays flat as flows grow |
| Cost per run (this scenario) | More LLM calls (agent loops) | Fewer calls (explicit plan) |
| Scalability to larger or branching systems | Fine for role-based pipelines; complex orchestration gets awkward | Designed for stateful, branching graphs. The docs also cover persistence and human-in-the-loop interrupts (not exercised here) |
| Readability for non-engineers | High (role, goal, backstory) | Medium (graph and state) |

## 6. Not covered

AutoGen, the OpenAI Agents SDK and other frameworks were not implemented here. Persistence/checkpointing, streaming, CrewAI Flows, memory and delegation were not exercised; check the current official documentation before relying on them.
