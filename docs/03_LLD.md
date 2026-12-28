# Low-level design

## API (bearer token from SSO, tenant taken from the token)
| Method and path | Body | Returns |
|---|---|---|
| POST /v1/requests | `{requirement}` + Idempotency-Key | 202 `{request_id}` |
| GET /v1/requests/{id} | | status, questions, recommendation |
| POST /v1/requests/{id}/decision | `{decision: approve or reject, version, comment}` | 200, 403 if not an approver, 409 if version changed |

Errors: `{request_id, code, message}` with 401, 403, 404, 409, 422, 429, 503.

## Workflow
`analyze → retrieve → design → validate → (design once more) → approval → export`
States: queued, needs_input, drafting, awaiting_approval, approved, rejected, manual_review.

## Agents
| Agent | Input | Output | Tools |
|---|---|---|---|
| Analyst | requirement | `Needs` or questions | none |
| Retriever | Needs, tenant | chunks with source ids | search_knowledge |
| Architect | Needs, chunks | `Recommendation` | list_skills, get_script (read) |
| Validator | Recommendation, chunks | list of problems | none |

Data contracts live in `assistant/contracts.py`.

## Tables
- `documents(id, tenant_id, source, version, acl, hash)`
- `chunks(id, document_id, tenant_id, text, embedding, tsv)`
- `requests(id, tenant_id, user_id, status, version, created_at)`
- `approvals(request_id, version, approver_id, decision, payload_hash, at)`
- `audit(request_id, actor, action, at)` append-only

## MCP tools
| Tool | Access | Guard |
|---|---|---|
| search_knowledge(query, k≤8) | read | tenant injected by server |
| list_skills() | read | allowlist |
| get_script(script_id) | read | secrets masked |
| create_draft(request_id) | write, sandbox | approved payload hash, approver ≠ requester, idempotent |

## Logic rules
- Every component in a recommendation cites at least one retrieved source.
- One revision at most, then `manual_review`.
- Cache retrieval by (tenant, knowledge version, query).
