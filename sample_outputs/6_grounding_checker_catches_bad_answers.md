# The grounding checker catches bad answers

Simulated model outputs (not from a real LLM) run through `check_answer`. Sources available: [1] employee_handbook.md > Annual leave


## Wrong number

> Full-time employees receive 30 days of paid annual leave per calendar year [1].

```json
{
  "refused": false,
  "citations_used": [
    1
  ],
  "invalid_citations": [],
  "uncited_sentences": [],
  "unsupported_sentences": [
    {
      "sentence": "Full-time employees receive 30 days of paid annual leave per calendar year [1].",
      "cites": [
        1
      ],
      "support": 0.92,
      "numbers_not_in_source": [
        "30"
      ]
    }
  ],
  "supported_ratio": 1.0,
  "passed": false
}
```

## Invented citation

> Full-time employees receive 25 days of paid annual leave per calendar year [4].

```json
{
  "refused": false,
  "citations_used": [],
  "invalid_citations": [
    4
  ],
  "uncited_sentences": [
    "Full-time employees receive 25 days of paid annual leave per calendar year [4]."
  ],
  "unsupported_sentences": [],
  "supported_ratio": null,
  "passed": false
}
```

## Missing citation

> Full-time employees receive 25 days of paid annual leave per calendar year.

```json
{
  "refused": false,
  "citations_used": [],
  "invalid_citations": [],
  "uncited_sentences": [
    "Full-time employees receive 25 days of paid annual leave per calendar year."
  ],
  "unsupported_sentences": [],
  "supported_ratio": null,
  "passed": false
}
```

## Correct

> Full-time employees receive 25 days of paid annual leave per calendar year [1].

```json
{
  "refused": false,
  "citations_used": [
    1
  ],
  "invalid_citations": [],
  "uncited_sentences": [],
  "unsupported_sentences": [],
  "supported_ratio": 1.0,
  "passed": true
}
```
