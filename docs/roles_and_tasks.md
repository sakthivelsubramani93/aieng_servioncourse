# Agent roles, task definitions and handoffs

One definition (`multiagent/common/roles.py`, `multiagent/common/schemas.py`) drives both implementations.

## Roles

| # | Role | Goal | Input | Output (Pydantic) | Tools |
|---|---|---|---|---|---|
| 1 | **Requirement Analyst** | Turn a messy request into a precise specification without inventing anything | User request | `Specification`: requirements (R1..Rn, category, priority), constraints, assumptions, open questions | none |
| 2 | **Technical Researcher** | Find what the docs say per requirement and propose a cited implementation approach | `Specification` (+ reviewer feedback on revision) | `ResearchNotes`: findings, recommendations (with the requirement ids they address), gaps | `search_documents`, `calculate` |
| 3 | **Solution Reviewer** | Judge completeness, accuracy, alignment and say what must change | `Specification` + `ResearchNotes` (+ cited passages) | `ReviewReport`: verdict approve/revise, score 0-10, issues with severity | `lookup_source` (CrewAI) / evidence attached by the node (LangGraph) |

## Task definitions (summary)

1. **Analyse** the request: one requirement per stated need; priority from wording; derived limits as constraints; missing information as open questions; never invent.
2. **Research** the documentation: one search per topic; every finding and recommendation must cite `file.md#section` copied from tool results; prefer the newer document when sources conflict; use exact numbers and do arithmetic with the calculator; undocumented requirements go in `gaps`.
3. **Review** against three checks: completeness (every must-have addressed or listed as a gap), accuracy (claims match their cited source, numbers correct), alignment (budget, region, SLA, volume constraints). Approve only if no blocker or major issue remains.

Full wording: `TASKS` in `multiagent/common/roles.py`.

## Workflow

```mermaid
flowchart TD
    U["User request"] --> A["Agent 1: Requirement Analyst"]
    A -->|"Specification"| R["Agent 2: Technical Researcher<br/>search_documents, calculate"]
    R -->|"ResearchNotes"| V["Agent 3: Solution Reviewer"]
    V --> C{"Automatic checks:<br/>every must-have covered?<br/>every citation retrieved?"}
    C -->|"verdict revise and rounds left<br/>feedback: issues"| R
    C -->|"approved, or no rounds left"| F["Consolidated report<br/>status: approved or needs_human_review"]
```

The real compiled LangGraph version is in `docs/langgraph_graph.mmd`.

## Handoffs and shared context

| What moves | CrewAI | LangGraph |
|---|---|---|
| Analyst to Researcher: `Specification` | `Task(context=[analyst_task])`: CrewAI injects the previous task's output into the prompt | Node writes `state["spec"]`; the next node reads it |
| Researcher to Reviewer: `ResearchNotes` | `Task(context=[analyst_task, researcher_task])` | `state["notes"]` plus `state["evidence"]` (cited passages) |
| Reviewer to Researcher: feedback | Python loop in `run_crewai` re-builds a shorter crew with `revision_block(...)` | Conditional edge `reviewer -> researcher`; feedback in `state["feedback"]` |
| What sources were retrieved | `RunContext` object that the tools write to (tools cannot return state) | `state["retrieved"]` with a list-concatenation reducer |
| Handoff log | `Task(callback=...)` appends a `HandoffEvent` | Each node returns an event; the `events` reducer concatenates them |

Every handoff is a validated Pydantic object. A malformed artifact never reaches the next agent: LangGraph nodes use validate-and-retry (`structured`), CrewAI uses `output_pydantic` plus a guardrail on the Researcher task.

## Quality gates that do not depend on the model

- **Coverage check:** a must-have requirement that appears in no finding, recommendation or gap forces `revise`, even if the LLM reviewer approved.
- **Citation check:** any cited source that was never retrieved in this run forces `revise` (and is rejected earlier by the CrewAI guardrail / LangGraph validator).
- Bounded revisions (`max_revisions`, default 1). If the reviewer is still unhappy the result is `needs_human_review`, not a silent approval.
