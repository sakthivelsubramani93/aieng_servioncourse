# Sample execution results

Generated with `python -m day13_workflow.main --demo --save`.

## 1. Retry then success (validation fails once, refine widens retrieval)

```text
==============================================================================
QUERY : Explain how state, nodes, edges and conditional routing work together in a LangGraph workflow.
==============================================================================

Execution trace:
   1. intake: topics=['state', 'nodes', 'edges', 'conditional', 'routing']
   2. retrieve: k=2 boost=[] -> ['kb-conditional', 'kb-nodes']
   3. draft: attempt 1/3 written (53 words)
   4. validate: FAIL score=0.6 issues=['Completeness: draft does not cover: state.']
   5. refine: boost=['state'], top_k 2 -> 4
   6. retrieve: k=4 boost=['state'] -> ['kb-state', 'kb-conditional', 'kb-nodes', 'kb-edges']
   7. draft: attempt 2/3 written (94 words)
   8. validate: PASS score=1.0
   9. finalize: validated answer returned

Status   : success
Attempts : 2
Topics   : ['state', 'nodes', 'edges', 'conditional', 'routing']

Final answer:
Based on the retrieved sources:
- State is a shared typed schema, usually a TypedDict, that every step reads from and writes partial updates to. [kb-state]
- Conditional edges call a routing function after a step runs and use its returned label to choose the next step dynamically. [kb-conditional]
- Nodes are plain Python functions that take the shared data as input and return a dictionary with the keys they want to update. [kb-nodes]
- Edges connect steps and decide which one runs next; a normal edge always leads to a fixed target. [kb-edges]

```

## 2. First-pass success (validation passes immediately)

```text
==============================================================================
QUERY : What is a StateGraph?
==============================================================================

Execution trace:
   1. intake: topics=['stategraph']
   2. retrieve: k=2 boost=[] -> ['kb-stategraph']
   3. draft: attempt 1/3 written (29 words)
   4. validate: PASS score=1.0
   5. finalize: validated answer returned

Status   : success
Attempts : 1
Topics   : ['stategraph']

Final answer:
Based on the retrieved sources:
- A StateGraph is the core LangGraph class that defines a workflow as a graph whose nodes read and update a shared object. [kb-stategraph]

```

## 3. Fallback (nothing relevant exists, retry limit reached)

```text
==============================================================================
QUERY : Explain vector database sharding strategies and quantum encryption.
==============================================================================

Execution trace:
   1. intake: topics=['vector', 'database', 'sharding', 'strategies', 'quantum', 'encryption']
   2. retrieve: k=2 boost=[] -> []
   3. draft: attempt 1/3 written (13 words)
   4. validate: FAIL score=0 issues=['Relevance: no relevant documents were retrieved.', 'Completeness: draft does not cover: vector, database, sharding, strategies, quantum, encryption.', 'Grounding: draft contains no source citations.', 'Length: draft is shorter than 15 words.']
   5. refine: boost=['vector', 'database', 'sharding', 'strategies', 'quantum', 'encryption'], top_k 2 -> 4
   6. retrieve: k=4 boost=['vector', 'database', 'sharding', 'strategies', 'quantum', 'encryption'] -> []
   7. draft: attempt 2/3 written (13 words)
   8. validate: FAIL score=0 issues=['Relevance: no relevant documents were retrieved.', 'Completeness: draft does not cover: vector, database, sharding, strategies, quantum, encryption.', 'Grounding: draft contains no source citations.', 'Length: draft is shorter than 15 words.']
   9. refine: boost=['vector', 'database', 'sharding', 'strategies', 'quantum', 'encryption'], top_k 4 -> 6
  10. retrieve: k=6 boost=['vector', 'database', 'sharding', 'strategies', 'quantum', 'encryption'] -> []
  11. draft: attempt 3/3 written (13 words)
  12. validate: FAIL score=0 issues=['Relevance: no relevant documents were retrieved.', 'Completeness: draft does not cover: vector, database, sharding, strategies, quantum, encryption.', 'Grounding: draft contains no source citations.', 'Length: draft is shorter than 15 words.']
  13. fallback: retry limit reached, returning partial answer with caveats

Status   : fallback
Attempts : 3
Topics   : ['vector', 'database', 'sharding', 'strategies', 'quantum', 'encryption']

Final answer:
I could not produce a fully verified answer after 3 attempt(s).

Best partial draft:
I could not find supporting information in the knowledge base for this request.

Unresolved issues: Relevance: no relevant documents were retrieved. Completeness: draft does not cover: vector, database, sharding, strategies, quantum, encryption. Grounding: draft contains no source citations. Length: draft is shorter than 15 words.

```

## 4. Clarification (request has no usable content)

```text
==============================================================================
QUERY : hi there
==============================================================================

Execution trace:
   1. intake: no usable topics found -> ask for clarification
   2. clarify: asked the user for more detail

Status   : needs_clarification
Attempts : 0
Topics   : []

Final answer:
I could not understand what you need. Please describe your question with a bit more detail.

```
