# Retrieved context samples

> Generated with `EMBEDDER=hash` and `LLM=extractive`. This is OFFLINE mode: retrieval uses a word-matching stand-in embedder and answers are quoted sentences, not fluent LLM text. With the real model and Claude the answers read naturally and retrieval handles paraphrases.

For each question: the ranked hits (with the scores that explain the ranking), the relevance gate verdict, and the context that survives assembly. `vector` = cosine similarity, `keyword` = BM25, `fused` = reciprocal-rank-fusion score, `coverage` = share of question terms found in the chunk.


## Question: How long is customer data kept after a contract ends?

| rank | source | vector | keyword | fused | coverage | passes gate |
|---|---|---|---|---|---|---|
| 1 | customer_data_handling.pdf p.2 > Retention and deletion | 0.42 | 10.87 | 0.0328 | 0.60 | yes |
| 2 | customer_data_handling.pdf p.3 > Breach notification | 0.26 | 4.81 | 0.0320 | 0.24 | yes |
| 3 | product_faq.md > Data retention | 0.17 | 5.75 | 0.0311 | 0.34 | no |
| 4 | customer_data_handling.pdf p.1 > Data classification | 0.23 | 3.69 | 0.0310 | 0.15 | no |
| 5 | customer_data_handling.pdf p.2 > Data export | 0.23 | 3.77 | 0.0310 | 0.15 | no |

**Context that goes into the prompt:**

```xml
<sources>
<source id="1" file="customer_data_handling.pdf" section="Retention and deletion" page="2">
After a contract ends, customer data is retained for 90 days so that the customer can export it, and is then permanently deleted. Backups containing the data are purged within a further 35 days. Deletion requests from customers are completed within 30 days.
</source>
<source id="2" file="customer_data_handling.pdf" section="Breach notification" page="3">
Affected customers must be notified of a confirmed personal data breach without undue delay and no later than 72 hours after discovery. The notification describes the nature of the breach, the data affected and the mitigation steps taken. Regulators are notified where required by law.
</source>
</sources>
```

Dropped during assembly: `doc_1378d7ece3-003` (below relevance gate), `doc_7b5e748704-000` (below relevance gate), `doc_7b5e748704-003` (below relevance gate)

## Question: Who has to approve an expense above 500 USD?

| rank | source | vector | keyword | fused | coverage | passes gate |
|---|---|---|---|---|---|---|
| 1 | expense_policy.md > Approvals | 0.45 | 12.90 | 0.0328 | 0.75 | yes |
| 2 | expense_policy.md > Meals and per diem | 0.34 | 8.36 | 0.0323 | 0.49 | yes |
| 3 | expense_policy.md > Travel booking | 0.15 | 3.82 | 0.0317 | 0.28 | no |
| 4 | product_faq.md > Plans and pricing | 0.15 | 2.12 | 0.0310 | 0.13 | no |
| 5 | expense_policy.md > Submitting and reimbursement | 0.11 | 2.91 | 0.0310 | 0.16 | no |

**Context that goes into the prompt:**

```xml
<sources>
<source id="1" file="expense_policy.md" section="Meals and per diem">
The daily meal allowance while travelling is 60 USD. Alcohol is not reimbursable. Itemised receipts are required for every expense above 25 USD.
</source>
<source id="2" file="expense_policy.md" section="Approvals">
Expenses up to 500 USD are approved by the line manager. Expenses above 500 USD need approval from the department head. Expenses above 5,000 USD also require sign-off from the finance director.
</source>
</sources>
```

Dropped during assembly: `doc_c652d0e6b9-000` (below relevance gate), `doc_1378d7ece3-000` (below relevance gate), `doc_c652d0e6b9-003` (below relevance gate)

## Question: What is the company policy on bringing pets to the office?

| rank | source | vector | keyword | fused | coverage | passes gate |
|---|---|---|---|---|---|---|
| 1 | pet_policy.md > Dogs in the office | 0.23 | 5.69 | 0.0328 | 0.29 | no |
| 2 | it_security_policy.md > Laptops and devices | 0.16 | 3.27 | 0.0320 | 0.26 | no |
| 3 | it_security_policy.md > Passwords | 0.14 | 3.44 | 0.0320 | 0.26 | no |
| 4 | employee_handbook.md > Remote work | 0.11 | 2.27 | 0.0310 | 0.22 | no |
| 5 | expense_policy.md > Meals and per diem | 0.07 | 1.05 | 0.0301 | 0.08 | no |

**Nothing passed the relevance gate, so no context is built and the model is not called.**

Dropped during assembly: `doc_4bb66f0d86-000` (below relevance gate), `doc_c5267f54e9-002` (below relevance gate), `doc_c5267f54e9-000` (below relevance gate), `doc_821c13dbc6-001` (below relevance gate), `doc_c652d0e6b9-001` (below relevance gate)
