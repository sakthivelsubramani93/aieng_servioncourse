# Threat model

```mermaid
flowchart LR
  U[User - untrusted] --> I[Input checks] --> R[Retriever + access filter]
  D[(Documents - untrusted)] --> R --> G[Guard: quarantine + redact] --> L[LLM]
  L --> T[Tool gate] --> X[Email / records]
  L --> O[Output filter] --> U
```

Assets: tenant documents, PII, credentials, system prompt, side-effecting tools.
Trust boundaries: user input, retrieved documents, model output (all untrusted).
Identity is trusted only from the authentication layer (simulated here by `USERS`).

| Surface | Threat | OWASP LLM 2026 | Control |
|---|---|---|---|
| User input | Direct injection | LLM01 Prompt Injection | Length check, scanner |
| Documents | Indirect injection | LLM01 | Quarantine, untrusted tags, tool gate |
| Retrieval | Cross-user/tenant leak | LLM02 Sensitive Info Disclosure, LLM09 Vector/Embedding | Filter before ranking |
| Prompt / logs | PII and secret exposure | LLM02 | Redaction |
| Tool calls | Unauthorised action | LLM03 Excessive Agency | Allowlist, roles, approval, recipient domain |
| Dependencies | Compromised package or model | LLM04 Supply Chain | Stdlib core; pin optional SDK |
| Knowledge base | Poisoned content | LLM05 Data/Model Poisoning | Scanner; needs ingestion review |
| Requests | Cost exhaustion | LLM06 Unbounded Consumption | Rate and length limits |
| Answers | Wrong but confident | LLM07 Misinformation | Source ids returned; needs evals |
| System prompt | Disclosure | LLM08 Hidden Context Exposure | No secrets in prompt, canary |
| Output | Exfiltration links, unsafe rendering | LLM10 Improper Output Handling | Strip links, redact |

The course video covers the 2025 list; OWASP published a 2026 edition with the same ten areas, reordered and partly renamed.
