# Build, configure, run and test

Install Docker Desktop (Windows/macOS) or Docker Engine (Linux), then check with `docker run --rm hello-world`.

```bash
cp .env.example .env            # set APP_API_KEY for anything shared
docker build -t fde-day24-agent:local .
docker run --rm -p 127.0.0.1:8000:8000 --env-file .env fde-day24-agent:local
python3 scripts/smoke_test.py   # in a second terminal; export APP_API_KEY first if set
```

- Hot reload: `docker compose up --build`
- Production-like: `APP_API_KEY=... docker compose -f docker-compose.prod.yml up --build -d`
- Full check with saved evidence: `./scripts/verify.sh` (Linux, macOS or WSL; needs curl and python3)

| Variable | Default | Meaning |
|---|---|---|
| APP_ENV | development | `production` requires a key and hides /docs |
| APP_API_KEY | empty | Required in `X-API-Key` when set |
| APP_TENANT | acme | Data the service may read |
| LOG_LEVEL | INFO | Log verbosity |
| LLM_TIMEOUT | 10 | Seconds per attempt |
| RATE_LIMIT_PER_SECOND | 5 | Outbound service calls |

## Troubleshooting (`docker logs <container>`)
| Symptom | Fix |
|---|---|
| `configuration error:` then exit | Correct the named variable |
| `port is already allocated` | Use `-p 127.0.0.1:8001:8000` |
| `ModuleNotFoundError` | Add the package to requirements.txt and rebuild |
| Status `unhealthy` | Check logs and that PORT matches the mapping |
| 401 | Send the same key the container received |

Keys passed with `-e` or `--env-file` stay out of the image but are visible through `docker inspect`; use a secret manager in real production. The LLM and retriever are simulated.
