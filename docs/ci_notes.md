# CI implementation notes

| Job | What it validates |
|---|---|
| lint | `ruff check`, `ruff format --check` |
| test | install, `pip check`, pytest (RAG, agent workflow, API) |
| audit | `pip-audit` on runtime and dev dependencies |
| docker | builds the image and runs the container checks (after lint and test) |
| ci-passed | fails if any job failed, was cancelled or was skipped |

- Actions are pinned to commit SHAs; Dependabot proposes updates.
- The token is read-only.
- pip-audit reports known vulnerabilities, not merely outdated packages (Dependabot covers that). A new advisory can turn a previously green build red.

## Enforce the quality gate
A failing check does not block merging by itself. In GitHub: Settings → Rules → Rulesets → new branch ruleset for `main` → require a pull request and require the status check `ci-passed`. Availability for private repositories depends on your GitHub plan.

## Evidence to capture
1. Red PR run (controlled failure)
2. Green PR run after the fix
3. The ruleset requiring `ci-passed`

Paste the run links here: _red:_ … _green:_ …

## Current status
The commands passed locally (`reports/`), a controlled failure was detected, and the workflow passes actionlint. No GitHub Actions run has happened yet.
