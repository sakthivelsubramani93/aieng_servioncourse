# FDE Training Series: Day 4, Large Language Models

Hands-on code for Day 4 (LLM fundamentals) using a **free, open-weight model run locally with Ollama**.
Covers: tokens, embeddings, prompting and sampling controls, RAG, tool calling, risks, and basic evaluation.

> **Safety:** use only approved tools. Do not put confidential or personal data into any AI tool.
> All sample data here is fictional. Check with IT before installing software on a company laptop.

## Repository layout

```
fde-day4-llm/
├── notebooks/
│   └── FDE_Day4_LLM_Colab.ipynb   # all 8 modules, runs in Google Colab
├── fde_llm/                       # tiny reusable helpers (Ollama client, redaction)
├── scripts/                       # one script per exercise + run_all
│   ├── first_call.py              # connection check + first API call
│   ├── token_counting.py          # Task 1
│   ├── temperature_comparison.py  # Task 2
│   ├── prompt_refinement.py       # Task 3
│   ├── hallucination_test.py      # Task 4
│   ├── rag_demo.py                # RAG + mini evaluation
│   ├── tool_agent.py              # tool calling / agent loop
│   └── run_all.py
├── tests/test_basic.py            # offline unit tests
├── results/                       # CSV outputs are written here
├── docs/screenshots/              # put your playground screenshots here
├── requirements.txt
└── requirements-dev.txt
```

## Option A: Google Colab
1. Open `notebooks/FDE_Day4_LLM_Colab.ipynb` in Colab (File > Upload notebook).
2. Runtime > Change runtime type > T4 GPU (recommended).
3. Run all cells top to bottom.

## Option B: Run locally with Ollama
```bash
# 1. Install Ollama from https://ollama.com (check with IT first on company laptops)
ollama serve &                      # skip if the Ollama app is already running
ollama pull llama3.2:3b             # chat model (~2 GB); use llama3.2:1b on weak machines
ollama pull nomic-embed-text        # embedding model (~270 MB)

# 2. Python environment
python -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Run (from the repo root)
python -m scripts.first_call        # connection check
python -m scripts.run_all           # everything, in order
```
Run a single exercise, e.g. `python -m scripts.temperature_comparison`.

### Configuration (environment variables)
| Variable | Default | Purpose |
|---|---|---|
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server address |
| `LLM_MODEL` | `llama3.2:3b` | Chat model |
| `EMBED_MODEL` | `nomic-embed-text` | Embedding model |

## Tests (no server needed)
```bash
pip install -r requirements-dev.txt
pytest -q
```

## Results checklist
- [ ] `results/token_counting.csv` + screenshot
- [ ] `results/temperature_comparison.csv` + screenshot
- [ ] `results/prompt_refinement.csv` + screenshot
- [ ] `results/hallucination_test.csv` + screenshot
- [ ] `results/rag_eval.csv`
- [ ] Screenshots saved in `docs/screenshots/`

## Notes
- LLM outputs are non-deterministic; your results will differ from anyone else's. That is expected.
- Small local models are weaker at tool calling and resisting prompt injection than large hosted models.
- Regex redaction (`fde_llm/safety.py`) is illustrative, not a complete privacy solution.
