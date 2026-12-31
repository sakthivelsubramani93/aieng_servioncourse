# Acceptance scenario results

| ID | Scenario | Expected | Actual | Result |
|---|---|---|---|---|
| AT01 | Voice with IVR, callback and Salesforce | draft_ready: voice, ivr, callback, salesforce | draft_ready: voice, ivr, callback, salesforce | PASS |
| AT02 | Clarification then draft | draft_ready: chat, email, reporting | draft_ready: chat, email, reporting | PASS |
| AT03 | Large deployment | draft_ready: voice | draft_ready: voice | PASS |
| AT04 | Excluded channel | draft_ready: chat | draft_ready: chat | PASS |
| AT05 | Several exclusions | draft_ready: email | draft_ready: email | PASS |
| AT06 | Chat with call recording | draft_ready: chat, recording | draft_ready: chat, recording | PASS |
| AT07 | Contact address is not a channel | draft_ready: chat | draft_ready: chat | PASS |
| AT08 | Unsupported channel is reported | partial: voice | partial: voice | PASS |
| AT09 | Unsupported integration is reported | partial: email | partial: email | PASS |
