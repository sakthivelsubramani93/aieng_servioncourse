# Source-grounded Q&A examples

> Generated with `EMBEDDER=hash` and `LLM=extractive`. This is OFFLINE mode: retrieval uses a word-matching stand-in embedder and answers are quoted sentences, not fluent LLM text. With the real model and Claude the answers read naturally and retrieval handles paraphrases.


## A simple fact from a Markdown file

**Question:** How many days of annual leave do full-time employees get?

**Answer:** Full-time employees receive 25 days of paid annual leave per calendar year, plus public holidays [1].

**Sources**

- **[1]** employee_handbook.md, section "Annual leave" (chunk `doc_821c13dbc6-002`, vector score 0.456)
  - evidence: "Full-time employees receive 25 days of paid annual leave per calendar year, plus public holidays."

**Grounding check:** passed | answerable: True | answered by: extractive | context chunks: 1 | total 0.4 ms

## A fact from a PDF: the citation includes the PAGE

**Question:** How long is customer data kept after a contract ends?

**Answer:** After a contract ends, customer data is retained for 90 days so that the customer can export it, and is then permanently deleted [1].

**Sources**

- **[1]** customer_data_handling.pdf, page 2, section "Retention and deletion" (chunk `doc_7b5e748704-002`, vector score 0.423)
  - evidence: "After a contract ends, customer data is retained for 90 days so that the customer can export it, and is then permanently deleted."

*Retrieved but not used in the answer:* [2] customer_data_handling.pdf > Breach notification

**Grounding check:** passed | answerable: True | answered by: extractive | context chunks: 2 | total 0.3 ms

## Two sources both mention data breaches: which one answers THIS question?

**Question:** Within how many hours must affected customers be told about a confirmed data breach?

**Answer:** Affected customers must be notified of a confirmed personal data breach without undue delay and no later than 72 hours after discovery [2].

**Sources**

- **[2]** customer_data_handling.pdf, page 3, section "Breach notification" (chunk `doc_7b5e748704-004`, vector score 0.448)
  - evidence: "Affected customers must be notified of a confirmed personal data breach without undue delay and no later than 72 hours after discovery."

*Retrieved but not used in the answer:* [1] customer_data_handling.pdf > Retention and deletion; [3] incident_runbook.md > Severity levels

**Grounding check:** passed | answerable: True | answered by: extractive | context chunks: 3 | total 0.4 ms

## A number the user can verify

**Question:** What is the API rate limit on the Pro plan?

**Answer:** The Pro plan allows 1,000 requests per minute [1]. The Starter plan allows 100 API requests per minute [1].

**Sources**

- **[1]** product_faq.md, section "API rate limits" (chunk `doc_1378d7ece3-001`, vector score 0.5)
  - evidence: "The Pro plan allows 1,000 requests per minute."

**Grounding check:** passed | answerable: True | answered by: extractive | context chunks: 1 | total 0.3 ms

## Nothing relevant in the documents: refuse, do not guess

**Question:** What is the capital of France?

**Answer:** I can't find this in the provided documents.


**Grounding check:** passed | answerable: False | answered by: gate | context chunks: 0 | total 0.1 ms

## Hard negative: the topic is in the documents, this fact is not

**Question:** Does the Enterprise plan include on-premise deployment?

**Answer:** I can't find this in the provided documents.


**Grounding check:** passed | answerable: False | answered by: gate | context chunks: 0 | total 0.1 ms
