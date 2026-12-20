# Workflow diagram & implementation notes

## Diagram

```mermaid
flowchart TD
    START([START]) --> intake
    intake -->|requirements ok| generate
    intake -->|empty| fail
    generate -->|ok| approval
    generate -->|error| handle_error
    handle_error -->|retries left| generate
    handle_error -->|exhausted| fail
    approval -->|approve| finalize
    approval -->|reject or changes| revise
    approval -->|invalid reply| approval
    approval -->|round limit or too many invalid| close
    revise --> generate
    finalize --> END([END])
    close --> END
    fail --> END
```

`approval` is the **human checkpoint**: execution stops there until someone resumes the thread.

## How interrupt + resume works

```python
# 1. compile WITH a checkpointer (required)
app = graph.compile(checkpointer=MemorySaver())
config = {"configurable": {"thread_id": "t1"}}     # identifies this run

# 2. run -> the graph pauses inside the approval node
app.stream(initial_state, config, stream_mode="updates")
app.get_state(config).next        # ('approval',)  -> we are paused

# 3. a human decides; resume the SAME thread
app.stream(Command(resume="approve"), config, stream_mode="updates")
```

Inside the node: `decision = interrupt(payload)`. The first time it **stops the graph** and surfaces `payload`
(the approval request). On resume the node **re-runs from its first line** and `interrupt()` returns the human's reply.
Rules that follow from that: **no side effects before `interrupt()`**, and a checkpointer + `thread_id` are mandatory.

## Nodes

| Node | Responsibility |
|---|---|
| `intake` | Validate requirements, initialise counters/limits |
| `generate` | Ask the LLM for recommendations; validate them; **catch any failure into `state["error"]`** |
| `handle_error` | Count the failure and decide (via router) retry vs give up |
| `approval` | `interrupt()` -> parse the human's reply (approve / reject / changes / invalid) |
| `revise` | Prepare regeneration: *changes* keeps the approach and passes feedback; *reject* switches to the next approach |
| `finalize` | Release the approved recommendations (`status="approved"`) |
| `close` | Review limit reached or too many invalid replies (`status="rejected"`) |
| `fail` | Empty input or generation kept failing (`status="failed"`) |

## Routing

| After | Condition -> next |
|---|---|
| `intake` | requirements present -> `generate`; empty -> `fail` |
| `generate` | no error -> `approval`; error -> `handle_error` |
| `handle_error` | `error_retries <= max_error_retries` -> `generate`; else `fail` |
| `approval` | approve -> `finalize`; invalid -> `approval` (re-ask) or `close` after 3 in a row; reject/changes -> `revise`, or `close` when `review_rounds >= max_review_rounds` |

## Retry & error handling

| Situation | Behaviour |
|---|---|
| LLM exception / timeout / malformed JSON / too few items | `generate` records the error -> up to `max_error_retries` automatic retries -> `fail` |
| Human **requests changes** | feedback is sent to the LLM; extras from earlier rounds are kept; counts as a review round |
| Human **rejects** | a different approach is proposed (managed cloud -> open source -> hybrid); counts as a review round |
| Too many rejections | `close` - nothing is approved, last proposal shown "for reference only" |
| Human reply is garbage (`"maybe"`, *changes* without feedback) | ignored, question re-asked; `close` after 3 invalid replies in a row |

Counters are reset where it matters: a successful generation resets `error_retries`, a valid reply resets `invalid_inputs`.

## Gotchas

- Node names must differ from state keys (`approval` node writes `human_decision`).
- `decision_history` and `trace` use an `operator.add` reducer - nodes append instead of overwrite.
- `MemorySaver` lives in RAM: a pause survives across calls in the same process, not across restarts. Use a SQLite/Postgres checkpointer for that.
- Paused state is per `thread_id`; different threads never interfere.
