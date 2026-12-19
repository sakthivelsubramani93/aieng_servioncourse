# Answers with source attribution (offline extractive mode; real runs with an LLM read more fluently)

Every answer is rendered by `rag/display.py`, the same renderer the CLI, API (`display` field) and web page use.

## How many days of annual leave do full-time employees get?

**Answer** (confidence: high)

Full-time employees receive 25 days of paid annual leave per calendar year, plus public holidays [1].

**Sources**
[1] employee_handbook.md, section "Annual leave"  _(policy | hr | updated 2026-03-01)_
    > Full-time employees receive 25 days of paid annual leave per calendar year, plus public holidays.

`status=answered reason=None fallbacks=[]`

## How long is customer data kept after a contract ends?

**Answer** (confidence: medium)

After a contract ends, customer data is retained for 90 days so that the customer can export it, and is then permanently deleted [1].

**Sources**
[1] customer_data_handling.pdf, page 2, section "Retention and deletion"  _(standard | legal | updated 2026-02-01)_
    > After a contract ends, customer data is retained for 90 days so that the customer can export it, and is then permanently deleted.

`status=answered reason=None fallbacks=[]`

## How quickly must a suspected data breach be reported internally versus to customers?

**Answer** (confidence: medium)

Any suspected data breach must be reported to the internal security team immediately, and no later than 24 hours after discovery [1]. Affected customers must be notified of a confirmed personal data breach without undue delay and no later than 72 hours after discovery [3].

**Sources**
[1] it_security_policy.md, section "Reporting security incidents"  _(policy | it | updated 2026-05-20)_
    > Any suspected data breach must be reported to the internal security team immediately, and no later than 24 hours after discovery.
[3] customer_data_handling.pdf, page 3, section "Breach notification"  _(standard | legal | updated 2026-02-01)_
    > Affected customers must be notified of a confirmed personal data breach without undue delay and no later than 72 hours after discovery.

`status=answered reason=None fallbacks=[]`

## How much time off do new parents get?

**Answer** (confidence: medium)

Primary caregivers receive 18 weeks of fully paid parental leave and secondary caregivers receive 6 weeks [1].

**Sources**
[1] employee_handbook.md, section "Parental leave"  _(policy | hr | updated 2026-03-01)_
    > Primary caregivers receive 18 weeks of fully paid parental leave and secondary caregivers receive 6 weeks.

_Fallbacks used: query_expansion_

`status=answered reason=None fallbacks=['query_expansion']`

## What is the capital of France?

**No answer** (NO_RELEVANT_CONTEXT)

I can't find this in the provided documents. Try rephrasing with terms the documents use, or ask about one of the closest topics.

Closest topics (not answers):
- expense_policy.md, section "Submitting and reimbursement"
- incident_runbook.md, section "Postmortems"
- it_security_policy.md, section "Software installation"

`status=no_answer reason=NO_RELEVANT_CONTEXT fallbacks=[]`

## Does the Enterprise plan include on-premise deployment?

**No answer** (NO_RELEVANT_CONTEXT)

I can't find this in the provided documents. Try rephrasing with terms the documents use, or ask about one of the closest topics.

Closest topics (not answers):
- product_faq.md, section "Service level and support"
- product_faq.md, section "Single sign-on"
- product_faq.md, section "API rate limits"

`status=no_answer reason=NO_RELEVANT_CONTEXT fallbacks=[]`

## Same kind of question, scoped with a filter `{doc_type: standard}`

**Answer** (confidence: medium)

After a contract ends, customer data is retained for 90 days so that the customer can export it, and is then permanently deleted [1].

**Sources**
[1] customer_data_handling.pdf, page 2, section "Retention and deletion"  _(standard | legal | updated 2026-02-01)_
    > After a contract ends, customer data is retained for 90 days so that the customer can export it, and is then permanently deleted.

_Fallbacks used: answer_expansion_

## Right question, wrong scope `{doc_type: faq}`

**No answer** (NOT_IN_SELECTED_SCOPE)

I can't find this in the provided documents. It is not covered by the selected documents, but related content exists outside them. (filters: doc_type=faq)

Closest topics (not answers):
- employee_handbook.md, section "Annual leave"
