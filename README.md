# Day 6 - Context Engineering for AI Agents

A small customer-support agent that decides **what goes into the model's context** on every turn:
the right knowledge, the right memory, the right tool result, and nothing else.

## 1. Agent workflow design

```
                     user query
                         |
                         v
              +----------------------+
              |  ROUTER              |  order ID + "where/status/track"?
              +----------+-----------+
                 yes |         | no
                     v         v
        +----------------+  +---------------------------+
        | TOOL           |  | MEMORY                    |
        | order_status() |  | resolve follow-ups        |
        | (mock API/DB)  |  | ("what about X?" borrows  |
        +-------+--------+  |  last KB question)        |
                |           +-------------+-------------+
                |                         v
                |           +---------------------------+
                |           | RETRIEVAL (BM25)          |
                |           | section-level chunks,     |
                |           | stemming, query synonyms  |
                |           +-------------+-------------+
                |                         v
                |           +---------------------------+
                |           | CONTEXT OPTIMIZATION      |
                |           | - min score threshold     |
                |           | - drop chunks << best one |
                |           | - ~350-word budget        |
                |           | - coverage gate (grounding)|
                |           +------+------------+-------+
                |              ok  |            | not covered
                |                  v            v
                |        +----------------+  +---------------------+
                |        | GENERATE       |  | "I don't know" +    |
                |        | Claude (if API |  | hand off to human   |
                |        | key) or        |  +---------------------+
                |        | extractive     |
                |        +--------+-------+
                v                 v
              answer + sources, saved to short-term memory (last 3 turns)
```

| Concept from today | Where it lives in `agent.py` |
|---|---|
| Context engineering | `SupportAgent.ask()` decides what enters the prompt each turn |
| Context window | `TOKEN_BUDGET` caps retrieved context |
| Memory management | `memory` (last 3 turns) + `last_kb_query` for follow-ups |
| RAG | `load_chunks()` -> `BM25.search()` -> `_generate()` with cited sources |
| Tool usage | `order_status_tool()` behind a simple router |
| Context optimization | `_build_context()` thresholds + budget, and `coverage()` grounding gate |

## 2. Context retrieval implementation

- **Chunking:** one chunk per `##` section of each markdown file in `kb/` (small, self-contained, citable).
- **Ranking:** BM25 over title + section + text, with a light stemmer (`locked` ~ `lock`) and query-only synonyms (`return` -> `refund`).
- **Noise control:** drop chunks below a score floor or far below the best hit, then enforce the word budget.
- **Grounding gate:** if the best chunk covers less than 60% of the question's key terms (unknown terms count heavily), the agent says it doesn't know rather than answering from an unrelated chunk.
- **Generation:** with `ANTHROPIC_API_KEY` set (and `pip install anthropic`), Claude answers strictly from the retrieved context and cites sources. Without a key it falls back to an extractive answer so the demo runs offline. The model name can be overridden with `CLAUDE_MODEL`.

## 3. Run it

```bash
python3 agent.py                       # interactive
python3 agent.py "How do I reset my password?"
cat queries.txt | python3 agent.py     # batch
```

Sample queries and responses (with the retrieval trace) are in `sample_outputs.txt`.

## 4. What I learned while building it

- The first version looked fine on easy questions but failed on follow-ups and out-of-scope ones. Memory that expands *every* short query pollutes retrieval ("capital of France" got matched to gift cards), so expansion now fires only on follow-up cues, and only from the last question answered from the knowledge base.
- Generic words ("item") dominated scoring, so they became domain stopwords.
- Letting synonyms rewrite the documents as well as the query boosted the wrong section; applying them to the query only fixed it.
- Refusing is part of context quality: the coverage gate turned two confidently wrong answers into honest "I don't know" answers.

## 5. Known limits and next steps

- BM25 is lexical. Question 1 ("how long to return an item") ties between *Eligibility* and *How to request a refund*. Dense embeddings or a hybrid (BM25 + vector) with a reranker would resolve this class of problem.
- Memory is a sliding window. Next steps: summarize older turns, and store durable user facts separately.
- The tool router is rule-based. With an LLM, switch to native tool calling and let the model choose.
