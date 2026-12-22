# Risk register

| ID | Vulnerability | Impact | Severity | Status | Mitigation / next step |
|---|---|---|---|---|---|
| R1 | Paraphrased or non-English injection evades regex | Manipulated answer | High | Open | Classifier, ingestion review; keep tool gate |
| R2 | Names in free text missed unless labelled `Name:` | PII sent to LLM | High | Open | NER tool such as Microsoft Presidio |
| R3 | Encoded or split secrets and PII evade patterns | Data leak | Medium | Open | Secret manager, dedicated scanners |
| R4 | Simulated authentication | Impersonation | Critical if deployed | Open | SSO/JWT verification |
| R5 | Unauthorised tool action | Data loss or exfiltration | Critical | Mitigated | Gate, roles, approval |
| R6 | Cross-tenant retrieval | Confidentiality breach | Critical | Mitigated | Pre-ranking filter; enforce in vector DB too |
| R7 | In-memory rate limit and logs | Abuse, no forensics | Medium | Open | Shared limiter, tamper-evident logs |
| R8 | Approver accepts blindly | Harmful action | Medium | Open | Show full action and source to approver |
