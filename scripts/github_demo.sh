#!/usr/bin/env bash
# Steps 1, 8, 9: create the repo, open a PR that fails, then fix it. Needs git and `gh auth login`.
# Usage: ./scripts/github_demo.sh [repo-name]     (creates a PRIVATE repository)
set -euo pipefail
cd "$(dirname "$0")/.."
REPO=${1:-fde-day25-ci}
BRANCH=demo/ci-failure
[ -d .git ] && { echo "Already a git repository; run this on a fresh unzip."; exit 1; }
gh auth status
git init -q -b main
git add .
git commit -qm "Add FastAPI agent with CI pipeline"
gh repo create "$REPO" --private --source=. --push

git switch -qc $BRANCH
printf 'def test_controlled_failure():\n    assert 1 + 1 == 3\n' > tests/test_controlled_failure.py
git add tests/test_controlled_failure.py
git commit -qm "test: controlled failure"
git push -qu origin $BRANCH
gh pr create --base main --head $BRANCH --title "CI validation demo" \
  --body "First commit fails on purpose; second commit fixes it."
sleep 15
if gh pr checks --watch; then echo "UNEXPECTED: checks passed"; exit 1; fi
echo ">>> Red run confirmed. Screenshot the PR now, then press Enter."; read -r

git rm -q tests/test_controlled_failure.py
git commit -qm "fix: remove controlled failure"
git push -q
sleep 15
gh pr checks --watch
echo ">>> Green run. Screenshot the PR checks."
gh pr view --json url,statusCheckRollup
