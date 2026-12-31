# Knowledge handover

## Run
`pip install -r requirements.txt`, then `python validate.py`, then `uvicorn app.main:create_app --factory` (UI at `/`, API docs at `/docs`).
Container: `docker build -t cxone-assistant:1.0.0 .` then `docker run -p 127.0.0.1:8000:8000 -e APP_API_KEY cxone-assistant:1.0.0`. Sessions in the container are temporary.

| Setting | Meaning |
|---|---|
| APP_API_KEY | Required in `X-API-Key` when set |
| SESSION_DB | SQLite path |
| ANTHROPIC_API_KEY, LLM_MODEL | Optional summary (also `pip install anthropic`) |

## Where to change things
Knowledge: `data/knowledge/*.md` (file name = topic). Topics: `app/intake.py`. Flow: `app/workflow.py`. Tools: `app/mcp_server.py`.
Architecture: `docs/api_and_architecture.md`. Contract: `docs/openapi.json`. Limits: `docs/limitations.md`.

## Push and release
```bash
git remote add origin <your repo url>
git push -u origin HEAD:main
git push origin v1.0.0
```
The bundled commit has a placeholder author. To use your own name: `git commit --amend --reset-author --no-edit && git tag -fa v1.0.0 -m v1.0.0`.

## Handover checklist
- [ ] Repository access granted to the team
- [ ] Owner named: ______
- [ ] CI green on GitHub
- [ ] R1 and R2 accepted or fixed before shared use
- [ ] Sample notes replaced with approved content
