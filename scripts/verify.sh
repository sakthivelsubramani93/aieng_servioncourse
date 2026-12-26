#!/usr/bin/env bash
# Build, run, test and inspect the container. Evidence goes to reports/docker_evidence.txt
set -euo pipefail
cd "$(dirname "$0")/.."
IMAGE=fde-day24-agent:local; NAME=fde-day24-test; PORT=${HOST_PORT:-8000}
mkdir -p reports
exec > >(tee reports/docker_evidence.txt) 2>&1
export APP_API_KEY="$(python3 -c 'import secrets;print(secrets.token_hex(16))')"
trap 'docker rm -f $NAME >/dev/null 2>&1 || true' EXIT
docker --version
docker build ${BUILD_ARGS:-} -t $IMAGE .
docker image ls $IMAGE
docker run -d --name $NAME -p 127.0.0.1:$PORT:8000 --read-only --tmpfs /tmp --cap-drop ALL \
  --security-opt no-new-privileges -e APP_API_KEY -e APP_ENV=development $IMAGE
for _ in $(seq 30); do curl -fs http://127.0.0.1:$PORT/health >/dev/null && break; sleep 1; done
python3 scripts/smoke_test.py http://127.0.0.1:$PORT
echo "--- user and files"; docker exec $NAME id; docker exec $NAME ls -A /srv
echo "--- secret checks"
history="$(docker history --no-trunc $IMAGE)"; logs="$(docker logs $NAME 2>&1)"
if [[ "$history" == *"$APP_API_KEY"* ]]; then echo "FAIL key in image history"; exit 1; fi
echo "PASS key not in image history"
if [[ "$logs" == *"$APP_API_KEY"* ]]; then echo "FAIL key in logs"; exit 1; fi
echo "PASS key not in logs"
if ! docker exec $NAME sh -c 'test ! -e /srv/.env'; then echo "FAIL .env in image"; exit 1; fi
echo "PASS no .env in image"
echo "--- production without a key must fail"
if docker run --rm -e APP_ENV=production $IMAGE; then echo FAIL; exit 1; else echo "PASS refused to start"; fi
echo "--- container logs"; docker logs $NAME 2>&1 | tail -15
echo "ALL CHECKS PASSED"
