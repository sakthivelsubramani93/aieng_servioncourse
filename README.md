# FDE Day 23 - Reliable LangGraph Agents

```bash
pip install -r requirements.txt
python -m unittest -v    # fast: waits are recorded, not slept
python simulate.py       # real 1/2/4 s backoff, writes reports/
```

No API key needed: the retriever and LLMs are simulated (`reliable_agent/services.py`). Replace them with your own services. See `docs/observations.md`, `reports/`, `notebook/`.
