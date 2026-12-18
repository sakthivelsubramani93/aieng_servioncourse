# RAG evaluation report

Config: mode=`hybrid` top_k=4 chunk_size=700 embedder=`hash` generator=`extractive` gate(cos>=0.25, coverage>=0.6) chunks=36
Questions: 15 answerable + 4 unanswerable.

## Scores

| Metric | Score |
|---|---|
| Retrieval precision@k | 0.28 |
| Context recall | 0.87 |
| Context precision (rank-aware) | 0.83 |
| Hit rate | 0.87 |
| MRR | 0.83 |
| Faithfulness (heuristic) | 1.00 |
| Answer relevancy (heuristic) | 0.52 |
| Answer correct (all key facts) | 0.60 |
| Citation precision | 1.00 |
| Citation recall | 0.70 |
| False refusals (lower is better) | 0.27 |
| Correct refusals on unanswerable | 1.00 |

## By question type

| Type | n | Recall | Precision | MRR | Answer correct / refused |
|---|---|---|---|---|---|
| distractor | 2 | 1.00 | 0.25 | 1.00 | 1.00 |
| factoid | 4 | 1.00 | 0.38 | 1.00 | 1.00 |
| hard-negative | 1 | n/a | n/a | n/a | 1.00 |
| multi-fact | 3 | 1.00 | 0.25 | 1.00 | 0.33 |
| multi-source | 2 | 1.00 | 0.50 | 1.00 | 1.00 |
| negative | 3 | n/a | n/a | n/a | 1.00 |
| paraphrase | 4 | 0.50 | 0.12 | 0.38 | 0.00 |

## Diagnosis counts

**GATE_DROP**: 2, **GENERATION_MISS**: 2, **NOISY_CONTEXT**: 1, **PASS**: 12, **RETRIEVAL_MISS**: 2

## Per question

| id | type | diagnosis | recall | prec@k | first rel. rank | faithful | facts | why |
|---|---|---|---|---|---|---|---|---|
| g01 | factoid | PASS | 1.00 | 0.25 | 1 | 1.00 | 1.00 | ok |
| g02 | factoid | PASS | 1.00 | 0.25 | 1 | 1.00 | 1.00 | ok |
| g03 | multi-fact | GENERATION_MISS | 1.00 | 0.25 | 1 | 1.00 | 0.50 | evidence was in context but the answer lacks: 180 days |
| g04 | factoid | PASS | 1.00 | 0.75 | 1 | 1.00 | 1.00 | ok |
| g05 | factoid | PASS | 1.00 | 0.25 | 1 | 1.00 | 1.00 | ok |
| g06 | distractor | PASS | 1.00 | 0.25 | 1 | 1.00 | 1.00 | ok |
| g07 | distractor | NOISY_CONTEXT | 1.00 | 0.25 | 1 | 1.00 | 1.00 | answer is fine but only 33% of the context chunks were relevant |
| g08 | paraphrase | RETRIEVAL_MISS | 0.00 | 0.00 | - | n/a | 0.00 | no relevant chunk in top-4 or in the deeper candidate list |
| g09 | paraphrase | GATE_DROP | 1.00 | 0.25 | 1 | n/a | 0.00 | relevant chunk retrieved (rank 1) but the gate/dedupe/budget kept it out of the context |
| g10 | paraphrase | GATE_DROP | 1.00 | 0.25 | 2 | n/a | 0.00 | relevant chunk retrieved (rank 2) but the gate/dedupe/budget kept it out of the context |
| g11 | paraphrase | RETRIEVAL_MISS | 0.00 | 0.00 | - | n/a | 0.00 | no relevant chunk in top-4 or in the deeper candidate list |
| g12 | multi-fact | PASS | 1.00 | 0.25 | 1 | 1.00 | 1.00 | ok |
| g13 | multi-source | PASS | 1.00 | 0.50 | 1 | 1.00 | 1.00 | ok |
| g14 | multi-source | PASS | 1.00 | 0.50 | 1 | 1.00 | 1.00 | ok |
| g15 | multi-fact | GENERATION_MISS | 1.00 | 0.25 | 1 | 1.00 | 0.50 | evidence was in context but the answer lacks: department head |
| g16 | negative | PASS | - | - | - | - | - | refused correctly |
| g17 | negative | PASS | - | - | - | - | - | refused correctly |
| g18 | hard-negative | PASS | - | - | - | - | - | refused correctly |
| g19 | negative | PASS | - | - | - | - | - | refused correctly |

## Failures and near-misses (7)

### g03 (multi-fact): GENERATION_MISS
- Question: How long must a password be, and how often does it expire?
- Answer: Passwords must be at least 14 characters long and must not be reused across systems [1].
- Expected: Passwords must be at least 14 characters long and expire every 180 days.
- Why: evidence was in context but the answer lacks: 180 days
- Retrieved: 1. it_security_policy.md > Passwords [relevant]; 2. incident_runbook.md > Postmortems; 3. it_security_policy.md > Reporting security incidents; 4. customer_data_handling.pdf p.3 > Breach notification

### g07 (distractor): NOISY_CONTEXT
- Question: Within how many hours must affected customers be notified of a confirmed personal data breach?
- Answer: Affected customers must be notified of a confirmed personal data breach without undue delay and no later than 72 hours after discovery [2].
- Expected: No later than 72 hours after discovery.
- Why: answer is fine but only 33% of the context chunks were relevant
- Retrieved: 1. customer_data_handling.pdf p.3 > Breach notification [relevant]; 2. it_security_policy.md > Reporting security incidents; 3. incident_runbook.md > Severity levels; 4. customer_data_handling.pdf p.2 > Retention and deletion

### g08 (paraphrase): RETRIEVAL_MISS
- Question: How much time off do new parents get?
- Answer: I can't find this in the provided documents.
- Expected: Primary caregivers get 18 weeks of fully paid parental leave; secondary caregivers get 6 weeks.
- Why: no relevant chunk in top-4 or in the deeper candidate list
- Retrieved: 1. onboarding_guide.md > Mentoring; 2. customer_data_handling.pdf p.2 > Data export; 3. onboarding_guide.md > Equipment; 4. onboarding_guide.md > 30-60-90 day plan

### g09 (paraphrase): GATE_DROP
- Question: What gear does a newcomer receive when they join?
- Answer: I can't find this in the provided documents.
- Expected: A laptop, a security key, a headset and a monitor stipend of 250 USD.
- Why: relevant chunk retrieved (rank 1) but the gate/dedupe/budget kept it out of the context
- Retrieved: 1. onboarding_guide.md > Equipment [relevant]; 2. employee_handbook.md > Parental leave; 3. employee_handbook.md > Remote work; 4. incident_runbook.md > On-call rotation

### g10 (paraphrase): GATE_DROP
- Question: Can I work from home, and how often?
- Answer: I can't find this in the provided documents.
- Expected: Yes, up to 3 days per week with manager approval.
- Why: relevant chunk retrieved (rank 2) but the gate/dedupe/budget kept it out of the context
- Retrieved: 1. employee_handbook.md > Working hours; 2. employee_handbook.md > Remote work [relevant]; 3. expense_policy.md > Travel booking; 4. product_faq.md > API rate limits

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

