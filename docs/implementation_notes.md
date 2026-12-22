# Guardrail implementation notes

`input rules + NeMo input rail -> planner -> ToolRequest schema -> allowlist -> role and config permissions -> argument schema -> read-only tool -> redaction -> output rules + NeMo output rail`

| Control | Where |
|---|---|
| Input validation | `guardrails/rules.py`, `rails_config/` |
| Allowlist, read-only, least privilege | `guardrails/tools.py` |
| Schema validation | `guardrails/schema.py`, `schemas/` |
| Output validation and errors | `guardrails/rules.py`, `guardrails/middleware.py` |

Design choices:
- Permissions are enforced in code, not in prompts. The planner is treated as untrusted.
- The NeMo rails call the same deterministic rules, so they demonstrate integration, not a second independent detector. For that, add NeMo's LLM self-check rails (needs a model and key).
- NeMo runs on its LLMRails (Colang 1.0) engine here; NeMo 0.25 deprecates the `LLMRails` class, so the adapter uses `Guardrails` and may need migration later.

Limits: regex injection detection can be bypassed; users are simulated (use real authentication); read-only is enforced by the application, so real databases also need read-only credentials; audit log is in memory.
