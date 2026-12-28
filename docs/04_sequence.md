# End-to-end sequence

```mermaid
sequenceDiagram
  actor U as Consultant
  actor S as Solution lead
  participant A as API
  participant O as Orchestrator
  participant K as Knowledge base
  participant L as LLM gateway
  participant M as MCP server
  participant C as CXone sandbox
  U->>A: Submit requirement
  A-->>U: 202 request_id
  A->>O: Start workflow
  O->>L: Extract needs from redacted text
  alt details missing
    O-->>U: Clarifying questions
    U->>A: Answers
    A->>O: Resume
  end
  O->>K: Search (tenant filtered)
  K-->>O: Chunks with source ids
  O->>M: Read current configuration
  M->>C: Read-only API call
  C-->>M: Configuration
  M-->>O: Masked result
  O->>L: Generate recommendation
  O->>O: Validate schema, citations, rules
  opt validation fails once
    O->>L: Revise with error list
  end
  O-->>S: Request approval
  S->>A: Approve or reject a specific version
  A->>O: Resume with decision
  alt approved
    O->>M: create_draft
    M->>C: Write draft to sandbox
    O-->>U: Recommendation and draft reference
  else rejected
    O-->>U: Feedback, no changes made
  end
```
