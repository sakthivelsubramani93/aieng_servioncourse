# FDE Day 25 - CI Pipeline with GitHub Actions

FastAPI RAG/agent service with a CI workflow in `.github/workflows/ci.yml`.

```bash
pip install -r requirements-dev.txt
./scripts/ci_local.sh          # same checks as CI
./scripts/github_demo.sh       # create a private repo and produce red + green PR runs
```

See `docs/ci_notes.md`. LLM and retriever are simulated, so CI needs no secrets.
