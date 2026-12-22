# FDE Day 21 - AI Security for LLM and Agent Applications

A small, self-contained RAG + multi-agent pipeline with security controls. No API key or third-party package is needed (Python 3.9+).

```bash
python -m unittest -v              # security tests
python run_assessment.py           # unprotected vs protected report
python -m secure_agent.repo_scan   # hard-coded secret check
```

- `secure_agent/` detectors, agents, tool gate, dataset redaction
- `data/` synthetic documents (including poisoned ones) and PII
- `tests/`, `reports/`, `docs/` (threat model, risk register)
- `notebook/` Google Colab notebook

Optional real model: `pip install anthropic`, set `ANTHROPIC_API_KEY`, then use `SecureAgent(llm=ClaudeLLM())`.

To plug in your own RAG, replace `SecureAgent.retrieve`, keeping the access filter ahead of ranking.

This is a learning project, not production-ready: see `docs/risk_register.md`.
