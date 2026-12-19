# RAG evaluation report

Config: mode=`hybrid` top_k=4 chunk_size=700 embedder=`hash` generator=`extractive` gate(cos>=0.25, coverage>=0.6) chunks=43
Questions: 15 answerable + 4 unanswerable.

## Scores

| Metric | Score |
|---|---|
| Retrieval precision@k | 0.28 |
| Context recall | 0.93 |
| Context precision (rank-aware) | 0.93 |
| Hit rate | 0.93 |
| MRR | 0.93 |
| Faithfulness (heuristic) | 1.00 |
| Answer relevancy (heuristic) | 0.43 |
| Answer correct (all key facts) | 0.80 |
| Citation precision | 0.96 |
| Citation recall | 0.90 |
| False refusals (lower is better) | 0.07 |
| Correct refusals on unanswerable | 1.00 |

## By question type

| Type | n | Recall | Precision | MRR | Answer correct / refused |
|---|---|---|---|---|---|
| distractor | 2 | 1.00 | 0.25 | 1.00 | 1.00 |
| factoid | 4 | 1.00 | 0.31 | 1.00 | 1.00 |
| hard-negative | 1 | n/a | n/a | n/a | 1.00 |
| multi-fact | 3 | 1.00 | 0.25 | 1.00 | 0.33 |
| multi-source | 2 | 1.00 | 0.50 | 1.00 | 1.00 |
| negative | 3 | n/a | n/a | n/a | 1.00 |
| paraphrase | 4 | 0.75 | 0.19 | 0.75 | 0.75 |

## Diagnosis counts

**GENERATION_MISS**: 2, **NOISY_CONTEXT**: 1, **PASS**: 15, **RETRIEVAL_MISS**: 1

## Per question

| id | type | diagnosis | recall | prec@k | first rel. rank | faithful | facts | why |
|---|---|---|---|---|---|---|---|---|
| g01 | factoid | PASS | 1.00 | 0.25 | 1 | 1.00 | 1.00 | ok |
| g02 | factoid | PASS | 1.00 | 0.25 | 1 | 1.00 | 1.00 | ok |
| g03 | multi-fact | GENERATION_MISS | 1.00 | 0.25 | 1 | 1.00 | 0.50 | evidence was in context but the answer lacks: 180 days |
| g04 | factoid | PASS | 1.00 | 0.50 | 1 | 1.00 | 1.00 | ok |
| g05 | factoid | PASS | 1.00 | 0.25 | 1 | 1.00 | 1.00 | ok |
| g06 | distractor | PASS | 1.00 | 0.25 | 1 | 1.00 | 1.00 | ok |
| g07 | distractor | NOISY_CONTEXT | 1.00 | 0.25 | 1 | 1.00 | 1.00 | answer is fine but only 33% of the context chunks were relevant |
| g08 | paraphrase | PASS | 1.00 | 0.25 | 1 | 1.00 | 1.00 | ok |
| g09 | paraphrase | PASS | 1.00 | 0.25 | 1 | 1.00 | 1.00 | ok |
| g10 | paraphrase | PASS | 1.00 | 0.25 | 1 | 1.00 | 1.00 | ok |
| g11 | paraphrase | RETRIEVAL_MISS | 0.00 | 0.00 | - | n/a | 0.00 | no relevant chunk in top-4 or in the deeper candidate list |
| g12 | multi-fact | PASS | 1.00 | 0.25 | 1 | 1.00 | 1.00 | ok |
| g13 | multi-source | PASS | 1.00 | 0.50 | 1 | 1.00 | 1.00 | ok |
| g14 | multi-source | PASS | 1.00 | 0.50 | 1 | 1.00 | 1.00 | ok |
| g15 | multi-fact | GENERATION_MISS | 1.00 | 0.25 | 1 | 1.00 | 0.50 | evidence was in context but the answer lacks: department head |
| g16 | negative | PASS | - | - | - | - | - | refused correctly |
| g17 | negative | PASS | - | - | - | - | - | refused correctly |
| g18 | hard-negative | PASS | - | - | - | - | - | refused correctly |
| g19 | negative | PASS | - | - | - | - | - | refused correctly |

## Failures and near-misses (4)

### g03 (multi-fact): GENERATION_MISS
- Question: How long must a password be, and how often does it expire?
- Answer: Passwords must be at least 14 characters long and must not be reused across systems [1].
- Expected: Passwords must be at least 14 characters long and expire every 180 days.
- Why: evidence was in context but the answer lacks: 180 days
- Retrieved: 1. it_security_policy.md > Passwords [relevant]; 2. support_playbook.txt > ; 3. support_playbook.txt > ; 4. incident_runbook.md > Postmortems

### g07 (distractor): NOISY_CONTEXT
- Question: Within how many hours must affected customers be notified of a confirmed personal data breach?
- Answer: Affected customers must be notified of a confirmed personal data breach without undue delay and no later than 72 hours after discovery [1].
- Expected: No later than 72 hours after discovery.
- Why: answer is fine but only 33% of the context chunks were relevant
- Retrieved: 1. customer_data_handling.pdf p.3 > Breach notification [relevant]; 2. it_security_policy.md > Reporting security incidents; 3. support_playbook.txt > ; 4. incident_runbook.md > Severity levels

### g11 (paraphrase): RETRIEVAL_MISS
- Question: What should I do if I lose my phone?
- Answer: I can't find this in the provided documents.
- Expected: Report the lost device to the IT helpdesk within 1 hour so sessions can be revoked.
- Why: no relevant chunk in top-4 or in the deeper candidate list
- Retrieved: 1. product_faq.md > Service level and support; 2. onboarding_guide.md > Before day one; 3. it_security_policy.md > Laptops and devices; 4. product_faq.md > Data retention

### g15 (multi-fact): GENERATION_MISS
- Question: Who has to approve a 6,000 USD expense?
- Answer: Expenses above 5,000 USD also require sign-off from the finance director [1].
- Expected: The department head, and also the finance director, because it is above 5,000 USD.
- Why: evidence was in context but the answer lacks: department head
- Retrieved: 1. expense_policy.md > Approvals [relevant]; 2. expense_policy.md > Meals and per diem; 3. expense_policy.md > Travel booking; 4. expense_policy.md > Submitting and reimbursement

