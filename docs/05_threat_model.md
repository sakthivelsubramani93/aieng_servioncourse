# Security threat model

Trust boundaries: user input, ingested documents, model output, CXone responses. All are untrusted.

| Threat | OWASP LLM 2026 | Impact | Controls | Residual risk |
|---|---|---|---|---|
| Direct or indirect prompt injection | LLM01 | Manipulated design | Ingestion review, untrusted delimiters, tools enforced in code | Cannot be fully prevented |
| PII or secrets in requirements, documents, logs | LLM02 | Data exposure | Redact before model and trace, secret scan | Detector misses |
| Unauthorized tool execution | LLM03 | Tenant change | Allowlist, read-only default, approval bound to payload hash | Careless approval |
| Cross-customer retrieval | LLM02, LLM09 | Confidentiality breach | Tenant filter before ranking, row-level security | Mislabelled document |
| Poisoned knowledge | LLM05 | Wrong recommendation | Source allowlist, versioning, rollback | Trusted source is wrong |
| Cost or request flooding | LLM06 | Spend, outage | Per-user quotas, token budget, one revision | Shared quota |
| Hallucinated CXone feature | LLM07 | Failed implementation | Required citations, validator, human review | Plausible but wrong citation |
| Unsafe rendered output | LLM10 | XSS, exfiltration | Escape Markdown, block external links | Renderer bugs |
| Compromised dependency or third-party MCP server | LLM04 | Credential theft | Own MCP server, pinned versions, audit | Upstream compromise |

Also: confirm data residency and model-provider terms with each customer before sending their data.
