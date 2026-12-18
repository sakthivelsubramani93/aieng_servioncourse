# Experiments: one change at a time

embedder=`hash`, generator=`extractive`, golden set of 19 questions. Defaults: hybrid, top_k=4, chunk_size=700, min_vector_score=0.25, min_coverage=0.6.

`prec@k` is capped at 1/k when a question has one relevant chunk, so compare it across rows, not against 1.0.

### A. Retrieval mode (top_k=4)

| mode | chunks | recall | prec@k | ctx prec | MRR | correct | false refusal | correct refusal | diagnosis |
|---|---|---|---|---|---|---|---|---|---|
| keyword | 36 | 0.87 | 0.35 | 0.78 | 0.78 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, RETRIEVAL_MISS 2 |
| vector | 36 | 0.87 | 0.28 | 0.82 | 0.82 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, NOISY_CONTEXT 1, RETRIEVAL_MISS 2 |
| hybrid | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, NOISY_CONTEXT 1, RETRIEVAL_MISS 2 |

### B. How many chunks (top_k)

| top_k | chunks | recall | prec@k | ctx prec | MRR | correct | false refusal | correct refusal | diagnosis |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 36 | 0.73 | 0.80 | 0.80 | 0.80 | 0.47 | 0.33 | 1.00 | GATE_DROP 1, GENERATION_MISS 2, INCOMPLETE_CONTEXT 1, RETRIEVAL_MISS 3, WRONG_REFUSAL 1 |
| 2 | 36 | 0.87 | 0.53 | 0.83 | 0.83 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, RETRIEVAL_MISS 2 |
| 3 | 36 | 0.87 | 0.38 | 0.83 | 0.83 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, RETRIEVAL_MISS 2 |
| 4 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, NOISY_CONTEXT 1, RETRIEVAL_MISS 2 |
| 6 | 36 | 0.87 | 0.19 | 0.83 | 0.83 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, NOISY_CONTEXT 1, RETRIEVAL_MISS 2 |

### C. Chunk size (characters)

| chunk_size | chunks | recall | prec@k | ctx prec | MRR | correct | false refusal | correct refusal | diagnosis |
|---|---|---|---|---|---|---|---|---|---|
| 200 | 50 | 0.87 | 0.35 | 0.78 | 0.79 | 0.53 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 3, NOISY_CONTEXT 1, RETRIEVAL_MISS 2 |
| 400 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, NOISY_CONTEXT 1, RETRIEVAL_MISS 2 |
| 700 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, NOISY_CONTEXT 1, RETRIEVAL_MISS 2 |
| 1200 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, NOISY_CONTEXT 1, RETRIEVAL_MISS 2 |

### D. Gate: minimum cosine similarity (coverage fixed)

| min_vector_score | chunks | recall | prec@k | ctx prec | MRR | correct | false refusal | correct refusal | diagnosis |
|---|---|---|---|---|---|---|---|---|---|
| 0.05 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.20 | 0.75 | FALSE_ANSWER 1, GENERATION_MISS 2, INCOMPLETE_CONTEXT 1, NOISY_CONTEXT 5, RETRIEVAL_MISS 1, WRONG_REFUSAL 2 |
| 0.1 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.27 | 0.75 | FALSE_ANSWER 1, GENERATION_MISS 2, NOISY_CONTEXT 5, RETRIEVAL_MISS 2, WRONG_REFUSAL 2 |
| 0.15 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.27 | 0.75 | FALSE_ANSWER 1, GATE_DROP 2, GENERATION_MISS 2, NOISY_CONTEXT 4, RETRIEVAL_MISS 2 |
| 0.2 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.27 | 0.75 | FALSE_ANSWER 1, GATE_DROP 2, GENERATION_MISS 2, NOISY_CONTEXT 3, RETRIEVAL_MISS 2 |
| 0.25 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, NOISY_CONTEXT 1, RETRIEVAL_MISS 2 |
| 0.3 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.53 | 0.40 | 1.00 | GATE_DROP 3, GENERATION_MISS 1, RETRIEVAL_MISS 2, WRONG_REFUSAL 1 |
| 0.4 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.47 | 0.47 | 1.00 | GATE_DROP 5, GENERATION_MISS 1, RETRIEVAL_MISS 2 |

### E. Gate: minimum query-term coverage (cosine fixed)

| min_coverage | chunks | recall | prec@k | ctx prec | MRR | correct | false refusal | correct refusal | diagnosis |
|---|---|---|---|---|---|---|---|---|---|
| 0.3 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.20 | 0.75 | FALSE_ANSWER 1, GATE_DROP 2, GENERATION_MISS 2, INCOMPLETE_CONTEXT 1, NOISY_CONTEXT 2, RETRIEVAL_MISS 1 |
| 0.4 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.20 | 0.75 | FALSE_ANSWER 1, GATE_DROP 2, GENERATION_MISS 2, INCOMPLETE_CONTEXT 1, NOISY_CONTEXT 1, RETRIEVAL_MISS 1 |
| 0.5 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.20 | 0.75 | FALSE_ANSWER 1, GATE_DROP 2, GENERATION_MISS 2, INCOMPLETE_CONTEXT 1, NOISY_CONTEXT 1, RETRIEVAL_MISS 1 |
| 0.6 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, NOISY_CONTEXT 1, RETRIEVAL_MISS 2 |
| 0.7 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, NOISY_CONTEXT 1, RETRIEVAL_MISS 2 |
| 0.8 | 36 | 0.87 | 0.28 | 0.83 | 0.83 | 0.60 | 0.27 | 1.00 | GATE_DROP 2, GENERATION_MISS 2, NOISY_CONTEXT 1, RETRIEVAL_MISS 2 |
