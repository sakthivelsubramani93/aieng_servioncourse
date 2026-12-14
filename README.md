# FDE Training Series | Day 5: LLM Connector, Structured Outputs

A small, provider-independent LLM wrapper that returns **validated JSON**.

> Don't just ask an LLM for JSON. **Validate it, and retry when it fails.**

> **Safety:** use only approved tools and never send confidential or personal data to any LLM.
> All sample inputs are fictional. Keep API keys in environment variables, never in code.

## How it works

```
 your app code
      │   connector.generate(prompt, SupportTicket)          <- Pydantic schema = the contract
      ▼
 ┌─────────────────────────────── LLMConnector ───────────────────────────────┐
 │ 1. build prompt: instructions + JSON Schema                                 │
 │ 2. provider.complete(messages)  ──►  Ollama | OpenAI-compatible | Anthropic │
 │ 3. extract JSON (handles ```fences``` and chatter)                          │
 │ 4. validate with Pydantic (types, enums, ranges, lengths)                   │
 │ 5. invalid? send the validation errors back to the model and retry          │
 │    transport error (429/5xx/timeout)? exponential backoff and retry         │
 │ 6. out of attempts -> StructuredOutputError (with full attempt log)         │
 └─────────────────────────────────────────────────────────────────────────────┘
```

| Concept | Where |
|---|---|
| Model abstraction | `llm_connector/base.py` (`LLMProvider`), `providers/`, `factory.py` |
| Prompts | `DEFAULT_SYSTEM` + schema injection in `connector.py` |
| Structured output | Pydantic models in `schemas.py`; native schema constraint on Ollama |
| Validation | `schema.model_validate(...)` in `connector.py` |
| Retries | validation retries with error feedback + backoff for transient errors |

## Layout

```
fde-day5-llm-connector/
├── llm_connector/
│   ├── connector.py        # LLMConnector: prompt, parse, validate, retry
│   ├── base.py             # LLMProvider interface + LLMResponse
│   ├── providers/          # ollama.py, openai_compat.py, anthropic.py, mock.py
│   ├── factory.py          # get_provider / get_connector (by name or LLM_PROVIDER env)
│   ├── schemas.py          # SupportTicket, SentimentResult, MeetingNotes
│   ├── json_utils.py       # extract_json
│   ├── http.py, errors.py
├── examples/               # run_samples.py, provider_switch.py, instructor_demo.py
├── tests/                  # 18 offline tests (no network, no API keys)
├── notebooks/Day5_LLM_Connector_Colab.ipynb
├── outputs/                # sample outputs (see outputs/README.md)
└── requirements*.txt
```

## Quick start (local, free: Ollama)

```bash
ollama serve &                       # skip if the app is running
ollama pull llama3.2:3b
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m examples.run_samples --provider ollama      # writes outputs/sample_outputs_ollama.json
```

```python
from llm_connector import get_connector
from llm_connector.schemas import SupportTicket

conn = get_connector("ollama")                       # or "openai" / "anthropic"
ticket = conn.generate("Priya from Acme: payment gateway down 3 hours, fix ASAP!", SupportTicket)
print(ticket.priority, ticket.needs_human)           # a real, typed SupportTicket object
```

### Switching providers (no app changes)
| Provider | Setup |
|---|---|
| `ollama` | local server, `OLLAMA_MODEL` (default `llama3.2:3b`) |
| `openai` | `OPENAI_API_KEY`; set `OPENAI_BASE_URL` for Groq, Together, vLLM, LM Studio or Ollama's `/v1` |
| `anthropic` | `ANTHROPIC_API_KEY`; set `ANTHROPIC_MODEL` (model names change, check the docs) |
| `mock` | scripted responses for tests and offline demos |

`LLM_PROVIDER=anthropic python -m examples.provider_switch` runs the same code on a different provider.

### Add your own schema
```python
class Invoice(BaseModel):
    vendor: str
    total: float = Field(gt=0)
    currency: Literal["INR", "USD", "EUR"]
```
`conn.generate(text, Invoice)`. The constraints are your validation rules.

### Add a provider
Subclass `LLMProvider`, implement `complete(messages, *, schema, temperature, max_tokens) -> LLMResponse`,
raise `ProviderError(retryable=True/False)` on failures, and register it in `factory.py`.

## Tests
```bash
pip install -r requirements-dev.txt
pytest -q
```
Tests cover: valid first try, retry with error feedback, invalid JSON, fenced JSON, exhausted retries,
retryable vs non-retryable provider errors, and each provider's request/response shape.

## Using the `instructor` library (from the video)
`examples/instructor_demo.py` does the same job with `instructor` + Ollama's OpenAI-compatible endpoint
(`pip install -r requirements-instructor.txt`). Compare it with this connector: Instructor gives you
`response_model=` and `max_retries=` in one call; this project shows what is happening underneath.

## Known limits
- Validation guarantees the *shape* and constraints, not the *truth*. A model can return valid JSON with a wrong value.
- Small local models may need more than one retry for complex schemas; raise `max_attempts` or simplify the schema.
- Retries cost tokens and latency; check `result.retries_used` and token counts via `generate_with_meta`.
