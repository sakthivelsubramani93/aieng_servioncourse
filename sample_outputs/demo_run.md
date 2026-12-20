# Sample execution - human-in-the-loop demo

Generated with `python -m day14_hitl.main --demo --save` (simulated human reviewer).

Requirements used: *Build an internal support assistant that answers employee questions from company documents and creates helpdesk tickets when it cannot answer.*

## 1. Approve immediately

```text
[intake      ] intake: requirements accepted (20 words)
[generate    ] generate: v1 created (5 items, approach: Managed cloud services)
[interrupt   ] PAUSED - waiting for a human decision (state is checkpointed)
[human      ] reviewing v1 -> 'approve'
[approval    ] approval: human chose APPROVE
[finalize    ] finalize: approved recommendations released

STATUS: APPROVED

FINAL APPROVED RECOMMENDATIONS (version 1)
------------------------------------------
Requirements : Build an internal support assistant that answers employee questions from company documents and creates helpdesk tickets when it cannot answer.
Approach     : Managed cloud services

  R1            Architecture & scope           2d   risk: low
      Serverless API on a managed container service in front of a hosted LLM, orchestrated as a LangGraph workflow.
  R2            Data & retrieval layer         3d   risk: low
      Managed vector database and object storage with a nightly ingestion job for new documents.
  R3            Core implementation            6d   risk: medium
      Implement each step as a typed LangGraph node; call the hosted model through one thin adapter.
  R4            Testing & evaluation           3d   risk: low
      Golden-question test set plus unit tests for every node and router.
  R5            Deployment & rollout           2d   risk: low
      CI/CD to a managed platform with one-click rollback and separate staging and production projects.
                Total estimated effort        16d

Human review history:
  v1: approve

```

## 2. Request changes, then approve

```text
[intake      ] intake: requirements accepted (20 words)
[generate    ] generate: v1 created (5 items, approach: Managed cloud services)
[interrupt   ] PAUSED - waiting for a human decision (state is checkpointed)
[human      ] reviewing v1 -> changes - "Add security hardening and monitoring."
[approval    ] approval: human chose CHANGES - "Add security hardening and monitoring."
[revise      ] revise: regenerating with the reviewer's changes: "Add security hardening and monitoring."
[generate    ] generate: v2 created (7 items, approach: Managed cloud services)
[interrupt   ] PAUSED - waiting for a human decision (state is checkpointed)
[human      ] reviewing v2 -> 'approve'
[approval    ] approval: human chose APPROVE
[finalize    ] finalize: approved recommendations released

STATUS: APPROVED

FINAL APPROVED RECOMMENDATIONS (version 2)
------------------------------------------
Requirements : Build an internal support assistant that answers employee questions from company documents and creates helpdesk tickets when it cannot answer.
Approach     : Managed cloud services

  R1            Architecture & scope           2d   risk: low
      Serverless API on a managed container service in front of a hosted LLM, orchestrated as a LangGraph workflow.
  R2            Data & retrieval layer         3d   risk: low
      Managed vector database and object storage with a nightly ingestion job for new documents.
  R3            Core implementation            6d   risk: medium
      Implement each step as a typed LangGraph node; call the hosted model through one thin adapter.
  R4            Testing & evaluation           3d   risk: low
      Golden-question test set plus unit tests for every node and router.
  R5            Deployment & rollout           2d   risk: low
      CI/CD to a managed platform with one-click rollback and separate staging and production projects.
  X-security    Security & access control      3d   risk: medium
      Add role-based access, secrets management, PII filtering and an audit log of every AI action.
  X-monitoring  Observability & alerting       2d   risk: low
      Add structured logs, a trace per graph run, latency/error dashboards and alerts on failure rates.
                Total estimated effort        21d

Human review history:
  v1: changes - "Add security hardening and monitoring."
  v2: approve

```

## 3. Reject -> a different approach is proposed -> approve

```text
[intake      ] intake: requirements accepted (20 words)
[generate    ] generate: v1 created (5 items, approach: Managed cloud services)
[interrupt   ] PAUSED - waiting for a human decision (state is checkpointed)
[human      ] reviewing v1 -> reject - "Too expensive for us, we prefer open-source."
[approval    ] approval: human chose REJECT - "Too expensive for us, we prefer open-source."
[revise      ] revise: proposal rejected -> trying a different approach: Open-source self-hosted stack
[generate    ] generate: v2 created (6 items, approach: Open-source self-hosted stack)
[interrupt   ] PAUSED - waiting for a human decision (state is checkpointed)
[human      ] reviewing v2 -> 'approve'
[approval    ] approval: human chose APPROVE
[finalize    ] finalize: approved recommendations released

STATUS: APPROVED

FINAL APPROVED RECOMMENDATIONS (version 2)
------------------------------------------
Requirements : Build an internal support assistant that answers employee questions from company documents and creates helpdesk tickets when it cannot answer.
Approach     : Open-source self-hosted stack

  R1            Architecture & scope           3d   risk: low
      Self-hosted FastAPI service with an open-weights model served locally, orchestrated with LangGraph.
  R2            Data & retrieval layer         4d   risk: medium
      Self-hosted Postgres with pgvector plus a scheduled ingestion script; no vendor lock-in.
  R3            Core implementation            8d   risk: medium
      Implement each step as a typed LangGraph node; wrap the local model server behind one adapter.
  R4            Testing & evaluation           4d   risk: low
      Offline evaluation set, unit tests per node and load tests on the model server.
  R5            Deployment & rollout           4d   risk: medium
      Docker Compose on your own servers with health checks, backups and a documented rollback.
  X-cost        Cost controls                  2d   risk: low
      Cache repeated calls, set per-request token budgets, route easy tasks to a smaller model and track spend.
                Total estimated effort        25d

Human review history:
  v1: reject - "Too expensive for us, we prefer open-source."
  v2: approve

```

## 4. Invalid human replies are handled and re-asked

```text
[intake      ] intake: requirements accepted (20 words)
[generate    ] generate: v1 created (5 items, approach: Managed cloud services)
[interrupt   ] PAUSED - waiting for a human decision (state is checkpointed)
[human      ] reviewing v1 -> 'maybe'
[approval    ] approval: invalid reply ignored (Unknown action 'maybe'. Use approve, reject or changes.)
[interrupt   ] PAUSED - waiting for a human decision (state is checkpointed)
[human      ] reviewing v1 -> changes - ""
[approval    ] approval: invalid reply ignored (Requesting changes requires feedback text describing what to change.)
[interrupt   ] PAUSED - waiting for a human decision (state is checkpointed)
[human      ] reviewing v1 -> 'approve'
[approval    ] approval: human chose APPROVE
[finalize    ] finalize: approved recommendations released

STATUS: APPROVED

FINAL APPROVED RECOMMENDATIONS (version 1)
------------------------------------------
Requirements : Build an internal support assistant that answers employee questions from company documents and creates helpdesk tickets when it cannot answer.
Approach     : Managed cloud services

  R1            Architecture & scope           2d   risk: low
      Serverless API on a managed container service in front of a hosted LLM, orchestrated as a LangGraph workflow.
  R2            Data & retrieval layer         3d   risk: low
      Managed vector database and object storage with a nightly ingestion job for new documents.
  R3            Core implementation            6d   risk: medium
      Implement each step as a typed LangGraph node; call the hosted model through one thin adapter.
  R4            Testing & evaluation           3d   risk: low
      Golden-question test set plus unit tests for every node and router.
  R5            Deployment & rollout           2d   risk: low
      CI/CD to a managed platform with one-click rollback and separate staging and production projects.
                Total estimated effort        16d

Human review history:
  v1: approve

```

## 5. Rejected repeatedly -> review closed (nothing approved)

```text
[intake      ] intake: requirements accepted (20 words)
[generate    ] generate: v1 created (5 items, approach: Managed cloud services)
[interrupt   ] PAUSED - waiting for a human decision (state is checkpointed)
[human      ] reviewing v1 -> reject - "Not what we need."
[approval    ] approval: human chose REJECT - "Not what we need."
[revise      ] revise: proposal rejected -> trying a different approach: Open-source self-hosted stack
[generate    ] generate: v2 created (6 items, approach: Open-source self-hosted stack)
[interrupt   ] PAUSED - waiting for a human decision (state is checkpointed)
[human      ] reviewing v2 -> reject - "Not what we need."
[approval    ] approval: human chose REJECT - "Not what we need."
[revise      ] revise: proposal rejected -> trying a different approach: Hybrid, incremental rollout
[generate    ] generate: v3 created (6 items, approach: Hybrid, incremental rollout)
[interrupt   ] PAUSED - waiting for a human decision (state is checkpointed)
[human      ] reviewing v3 -> reject - "Not what we need."
[approval    ] approval: human chose REJECT - "Not what we need."
[close       ] close: Review limit reached (3 rounds) without approval.

STATUS: REJECTED

NO RECOMMENDATIONS WERE APPROVED
--------------------------------
Requirements : Build an internal support assistant that answers employee questions from company documents and creates helpdesk tickets when it cannot answer.
Reason       : Review limit reached (3 rounds) without approval.

Last proposal (for reference only, NOT approved):

  R1            Architecture & scope           2d   risk: low
      Start with a thin vertical slice: one workflow, one data source, hosted model behind an adapter.
  R2            Data & retrieval layer         3d   risk: low
      Begin with a single document collection in a managed index; add sources one at a time.
  R3            Core implementation            5d   risk: low
      Ship the human-approval path first, then add automation step by step behind feature flags.
  R4            Testing & evaluation           3d   risk: low
      Pilot with a small user group; review failures weekly and grow the evaluation set from them.
  R5            Deployment & rollout           3d   risk: medium
      Gradual rollout (10% -> 50% -> 100%) with a kill switch and a migration plan to self-hosting if needed.
  X-feedback    Address review feedback        2d   risk: low
      Reviewer asked: "Not what we need". Add a task to the plan that resolves this explicitly.
                Total estimated effort        18d

Human review history:
  v1: reject - "Not what we need."
  v2: reject - "Not what we need."
  v3: reject - "Not what we need."

```

## 6. LLM fails twice, retry recovers, then human approves

```text
[intake      ] intake: requirements accepted (20 words)
[generate    ] generate: FAILED (TransientLLMError: simulated provider timeout (call 1))
[handle_error] handle_error: retrying (retry 1/2)
[generate    ] generate: FAILED (TransientLLMError: simulated provider timeout (call 2))
[handle_error] handle_error: retrying (retry 2/2)
[generate    ] generate: v1 created (5 items, approach: Managed cloud services)
[interrupt   ] PAUSED - waiting for a human decision (state is checkpointed)
[human      ] reviewing v1 -> 'approve'
[approval    ] approval: human chose APPROVE
[finalize    ] finalize: approved recommendations released

STATUS: APPROVED

FINAL APPROVED RECOMMENDATIONS (version 1)
------------------------------------------
Requirements : Build an internal support assistant that answers employee questions from company documents and creates helpdesk tickets when it cannot answer.
Approach     : Managed cloud services

  R1            Architecture & scope           2d   risk: low
      Serverless API on a managed container service in front of a hosted LLM, orchestrated as a LangGraph workflow.
  R2            Data & retrieval layer         3d   risk: low
      Managed vector database and object storage with a nightly ingestion job for new documents.
  R3            Core implementation            6d   risk: medium
      Implement each step as a typed LangGraph node; call the hosted model through one thin adapter.
  R4            Testing & evaluation           3d   risk: low
      Golden-question test set plus unit tests for every node and router.
  R5            Deployment & rollout           2d   risk: low
      CI/CD to a managed platform with one-click rollback and separate staging and production projects.
                Total estimated effort        16d

Human review history:
  v1: approve

```

## 7. LLM keeps failing -> workflow fails gracefully (no human needed)

```text
[intake      ] intake: requirements accepted (20 words)
[generate    ] generate: FAILED (TransientLLMError: simulated provider timeout (call 1))
[handle_error] handle_error: retrying (retry 1/2)
[generate    ] generate: FAILED (TransientLLMError: simulated provider timeout (call 2))
[handle_error] handle_error: retrying (retry 2/2)
[generate    ] generate: FAILED (TransientLLMError: simulated provider timeout (call 3))
[handle_error] handle_error: retries exhausted
[fail        ] fail: Could not generate recommendations after 3 attempts. Last error: TransientLLMError: simulated provider timeout (call 3)

STATUS: FAILED

WORKFLOW FAILED
---------------
Requirements : Build an internal support assistant that answers employee questions from company documents and creates helpdesk tickets when it cannot answer.
Reason       : Could not generate recommendations after 3 attempts. Last error: TransientLLMError: simulated provider timeout (call 3)

```
