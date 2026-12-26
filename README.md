# FDE Day 24 - Docker Packaging

FastAPI service around the Day 23 LangGraph agent. Start with `docs/docker_guide.md`.

```bash
pip install -r requirements-dev.txt && python -m unittest -v
./scripts/verify.sh
```

See `reports/docker_evidence.txt`: that run used a stand-in base image, so rerun `./scripts/verify.sh` with the default base. The compose files and GitHub workflow have not been run.
