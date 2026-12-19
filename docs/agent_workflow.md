# Agent workflow design

## 1. The agent loop

```mermaid
flowchart TD
    U["User request"] --> P["Plan: 2-5 short steps (non-fatal if it fails)"]
    P --> T["Think, then choose ONE action as JSON: thought, action, args"]
    T -->|"invalid JSON or unknown action"| R["Repair: send the error back to the model"]
    R --> T
    T -->|"tool call"| X{"Same call already made?"}
    X -->|"yes"| W["Do not run it. Tell the model to reuse the earlier result"]
    W --> T
    X -->|"no"| E["Execute tool"]
    E --> O["Observation text, truncated to a token budget"]
    O --> S[("State: steps, citations seen, tool counts, tokens")]
    S --> T
    T -->|"final_answer"| C{"Evaluate: non-empty? every cited source was actually retrieved?"}
    C -->|"no, first time"| T
    C -->|"yes, or second failure with bad cites stripped"| A["Answer + sources + trace"]
    T -.->|"step limit reached"| F["Force final_answer using what was gathered"]
    F --> C
```

One pass through the loop = **observe** (the latest observation) → **reason** (`thought`) → **act** (`action` + `args`) → **evaluate** (citation check, repeat check, step limit).

## 2. Tools and when the agent uses them

| Tool | Purpose | The agent should use it when | The agent should skip it when |
|---|---|---|---|
| `parse_requirements` | Free text → structured requirements (`ParsedRequirements`) | The user describes needs: volume, budget, region, SLA, features, team size | A simple factual question ("How do I authenticate?") |
| `search_documents` | Retrieve passages with `[file#section]` citations (hybrid: TF-IDF + embeddings) | Any product fact is needed. One topic per query | The question is pure arithmetic or small talk |
| `read_document` | Read a whole file | A snippet is cut off or two snippets conflict | A search already answered it |
| `calculate` | Safe arithmetic (AST-parsed, no `eval`) | Any cost, quota or total | No numbers involved |
| `final_answer` | End the loop | Every requirement is addressed or known to be undocumented | Evidence is still missing |

The decision is made by the model each turn, guided by the system-prompt rules and the plan. The code never hard-wires the order.

## 3. State

`AgentState` is created per request and returned to the caller:

| Field | Why |
|---|---|
| `goal`, `plan` | What we are doing and how we intended to do it |
| `steps` (thought, action, args, observation, ok, latency) | Full trace for debugging and the sample outputs |
| `seen_cites`, `read_files` | Evidence set used to verify the final citations |
| `tools_used`, `llm_calls`, tokens, latency | Cost and behaviour metrics |
| `status`, `warnings` | `finished` / `max_steps` / `error` plus anything the evaluator noticed |

Across requests, `Agent.history` keeps the last few (question, answer) pairs and injects them into the system prompt, so a follow-up such as "that plan" resolves correctly. `agent.reset()` clears it.

## 4. Requirement parsing

`LLMRequirementParser` asks the model for JSON matching `ParsedRequirements`, validates it with Pydantic, feeds validation errors back and retries (up to 3 attempts), then falls back to `RuleBasedParser`, a deterministic regex extractor, so the tool never fails the loop.

## 5. Workflow vs agent (same tools, different control)

| | Workflow (`workflow.py`) | Agent (`agent.py`) |
|---|---|---|
| Path | Fixed: parse → search per requirement → one answer | Chosen at run time by the model |
| Simple question | Still parses and searches for every "requirement" | Goes straight to one search |
| Needs arithmetic | Cannot calculate | Calls `calculate` |
| Conflicting or truncated evidence | One shot, no second look | Can search again or `read_document` |
| LLM calls | Always 1 | 1 plan + 1 per step (cost grows with steps) |
| Predictability | High | Lower; guardrails needed |

Use a workflow when the steps are known and stable. Use an agent when the next step depends on what was just learned.

## 6. Guardrails

- Hard step limit; the last step only allows `final_answer`.
- Invalid or unknown actions are repaired (max 2 repairs per step), then the run ends with `status="error"`.
- Repeated identical tool calls are not executed.
- Tool failures become `ERROR: ...` observations instead of exceptions.
- Observations are truncated to a token budget to protect the context window.
- Final citations must have been retrieved in this run; fabricated ones are rejected once, then stripped with a warning.
- `read_document` strips path components, so `../` traversal is blocked. The calculator never calls `eval`.

## 7. Extension ideas

LLM critic before the final answer, re-planning when a step fails, native tool calling instead of the JSON protocol, persistent long-term memory, human approval for tools with side effects.
