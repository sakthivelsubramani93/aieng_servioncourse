# Known limitations and recommendations

| Limitation | Recommendation |
|---|---|
| Sessions are not bound to a user (D08) | SSO and session ownership before any shared use |
| Keyword intake misses synonyms, complex negation and unlisted products | LLM structured extraction with an evaluation set |
| Injection filter is regex based and can be paraphrased around | Keep tools read-only; add a classifier and review |
| Sample knowledge notes, not official documentation | Load approved, versioned content and re-test |
| Grounding test checks copied text only; the optional LLM summary is untested | Add faithfulness evaluation with human-labelled cases |
| No CXone tenant connection or human approval step | Add sandbox integration and approval before writes |
| No load, concurrency, browser or penetration testing | Run these before production |
| One MCP process per request | Reuse a long-lived server |
