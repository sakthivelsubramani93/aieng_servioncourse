# Workflow diagram & implementation notes

## Diagram

```mermaid
flowchart TD
    START([START]) --> intake
    intake -->|topics found| retrieve
    intake -->|no topics| clarify
    retrieve --> draft
    draft --> validate
    validate -->|passed| finalize
    validate -->|failed and attempts left| refine
    validate -->|failed and no attempts left| fallback
    refine --> retrieve
    finalize --> END([END])
    fallback --> END
    clarify --> END
```

Print it any time with `python -m day13_workflow.main --mermaid`.

## Stages

| Node | Responsibility | State keys written |
|---|---|---|
| `intake` | Normalise the request, extract required **topics**, initialise counters | `query`, `topics`, `attempts`, `max_attempts`, `top_k`, `boost_topics`, `feedback` |
| `retrieve` | Keyword search over the knowledge base (`top_k`, boosted topics weigh 3x) | `documents` |
| `draft` | LLM writes cited bullet points from the retrieved documents | `draft_text`, `attempts` |
| `validate` | Rule-based checks: relevance, completeness, grounding, length | `validation` |
| `refine` | Prepare the retry: `top_k += 2`, boost the missing topics, store feedback | `top_k`, `boost_topics`, `feedback` |
| `finalize` | Return the validated answer | `final_answer`, `status="success"` |
| `fallback` | Retry limit reached: return the best draft with caveats | `final_answer`, `status="fallback"` |
| `clarify` | Request had no usable content: ask for more detail | `final_answer`, `status="needs_clarification"` |

## Conditional routing

| After | Routing function | Condition -> next node |
|---|---|---|
| `intake` | `route_after_intake` | topics found -> `retrieve`; otherwise -> `clarify` |
| `validate` | `route_after_validation` | passed -> `finalize`; failed and `attempts < max_attempts` -> `refine`; failed and limit reached -> `fallback` |

The unconditional edge `refine -> retrieve` closes the **retry loop**. The `attempts` counter is what guarantees the loop terminates.

## Validation rules

1. **Relevance** - at least one retrieved document scores above the threshold.
2. **Completeness** - every required topic (stemmed) appears in the draft (`MIN_COVERAGE = 1.0`).
3. **Grounding** - the draft has citations, every cited id was actually retrieved, and every bullet is cited.
4. **Length** - at least `MIN_WORDS` words.

## Design decisions / gotchas

- **Node names must differ from state keys** in LangGraph, so node `draft` writes `draft_text`.
- **Reducer on `trace`** (`Annotated[List[str], operator.add]`): nodes append to the audit trail instead of overwriting it.
- Nodes return **partial updates** - only the keys they change.
- Routing functions are **pure** (state in, label out), which makes them trivial to unit-test.
- `top_k` starts small (2) on purpose so the demo visibly exercises the retry path; the refine step widens it.
- The drafter is pluggable: `MockLLM` (offline, deterministic) or `OpenAILLM` (auto-selected when `OPENAI_API_KEY` is set).
