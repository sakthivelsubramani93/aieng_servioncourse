# Requirement analysis

**Goal:** turn a business requirement into a reviewed CXone implementation recommendation.
**Users:** implementation consultants (submit), solution leads (approve), admins (manage knowledge).

| ID | Functional requirement |
|---|---|
| F1 | Accept a requirement in plain language and ask for missing details |
| F2 | Retrieve approved technical knowledge with citations |
| F3 | Recommend skills, routing, Studio script outline, integrations, risks and tests |
| F4 | Validate the output against a schema and rules |
| F5 | Require human approval before any export or tool write |
| F6 | Read tenant configuration through approved tools only |

| Non-functional (targets, to confirm with stakeholders) | Target |
|---|---|
| First progress update | under 2 s |
| Full recommendation, p95 | under 120 s (asynchronous) |
| Availability | 99.5% in business hours |
| Isolation | no cross-customer retrieval |
| Audit | every run traceable by request ID |

**Out of scope for v1:** production deployment to a CXone tenant, live call handling, automatic script publishing.
**Assumption:** 50 users, about 11,000 requests a month.
