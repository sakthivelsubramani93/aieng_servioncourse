# Chunking strategy comparison

embedder=`hash`, generator=`extractive`, hybrid retrieval, top_k=4, fallbacks off, 31 questions (25 answerable; ids h01-h12 are the held-out test split). One question moves a rate by about 0.04, so differences smaller than that are noise.

| size | strategy | chunks | avg chars | evidence intact | recall | prec@k | ctx prec | MRR | correct | recall (test) | false answers |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 200 | fixed | 68 | 193 | 0.90 | 0.86 | 0.36 | 0.84 | 0.86 | 0.44 | 1.00 | 2 |
| 200 | recursive | 83 | 160 | 0.97 | 0.88 | 0.37 | 0.84 | 0.86 | 0.64 | 1.00 | 1 |
| 200 | heading | 72 | 154 | 0.97 | 0.92 | 0.38 | 0.85 | 0.87 | 0.64 | 1.00 | 1 |
| 200 | semantic | 73 | 147 | 0.93 | 0.80 | 0.29 | 0.83 | 0.84 | 0.60 | 0.95 | 1 |
| 350 | fixed | 41 | 317 | 1.00 | 0.96 | 0.39 | 0.92 | 0.93 | 0.60 | 1.00 | 0 |
| 350 | recursive | 49 | 275 | 1.00 | 0.92 | 0.36 | 0.90 | 0.91 | 0.64 | 1.00 | 1 |
| 350 | heading | 49 | 217 | 1.00 | 0.92 | 0.31 | 0.90 | 0.90 | 0.68 | 1.00 | 1 |
| 350 | semantic | 46 | 234 | 1.00 | 0.92 | 0.31 | 0.87 | 0.87 | 0.64 | 1.00 | 0 |
| 700 | fixed | 21 | 558 | 1.00 | 0.92 | 0.34 | 0.90 | 0.92 | 0.60 | 1.00 | 1 |
| 700 | recursive | 24 | 496 | 1.00 | 0.92 | 0.29 | 0.90 | 0.90 | 0.64 | 1.00 | 0 |
| 700 | heading | 43 | 240 | 1.00 | 0.92 | 0.27 | 0.90 | 0.90 | 0.68 | 1.00 | 1 |
| 700 | semantic | 39 | 276 | 1.00 | 0.90 | 0.29 | 0.88 | 0.89 | 0.60 | 0.95 | 0 |
| 1200 | fixed | 13 | 853 | 1.00 | 0.96 | 0.30 | 0.90 | 0.92 | 0.60 | 1.00 | 0 |
| 1200 | recursive | 14 | 797 | 1.00 | 0.96 | 0.28 | 0.90 | 0.90 | 0.60 | 1.00 | 0 |
| 1200 | heading | 40 | 252 | 1.00 | 0.92 | 0.29 | 0.89 | 0.90 | 0.68 | 1.00 | 1 |
| 1200 | semantic | 39 | 276 | 1.00 | 0.90 | 0.29 | 0.88 | 0.89 | 0.60 | 0.95 | 0 |

## Average over the sizes above

| strategy | evidence intact | recall | prec@k | ctx prec | MRR | correct |
|---|---|---|---|---|---|---|
| fixed | 0.97 | 0.93 | 0.35 | 0.89 | 0.91 | 0.56 |
| recursive | 0.99 | 0.92 | 0.33 | 0.89 | 0.89 | 0.63 |
| heading | 0.99 | 0.92 | 0.31 | 0.89 | 0.89 | 0.67 |
| semantic | 0.98 | 0.88 | 0.29 | 0.87 | 0.87 | 0.61 |

## By type of source document (average over sizes)

`.md` = headed Markdown, `.txt` = the unstructured playbook (no headings), `.pdf` = 3-page PDF. Gold evidence decides the type.

| strategy | .md recall | .md correct | .txt recall | .txt correct | .pdf recall | .pdf correct |
|---|---|---|---|---|---|---|
| fixed | 0.88 | 0.41 | 1.00 | 0.79 | 1.00 | 1.00 |
| recursive | 0.88 | 0.48 | 1.00 | 0.86 | 1.00 | 1.00 |
| heading | 0.88 | 0.55 | 1.00 | 0.86 | 1.00 | 1.00 |
| semantic | 0.84 | 0.45 | 0.95 | 0.86 | 1.00 | 1.00 |
