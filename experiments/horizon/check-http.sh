#!/bin/bash
set -eu
cd "$(dirname "$0")"
opts=(--rm --cap-drop ALL --security-opt no-new-privileges --read-only --cpus 2 --memory 3g --pids-limit 128 --user 10001:10001)
id=$(docker run -d "${opts[@]}" --network none --tmpfs /data:uid=10001,gid=10001,size=256m -e DATA_DIR=/data -e PORT=8080 -v "$PWD/service:/app:ro" -w /app python:3.12-slim python -B app.py)
trap 'docker stop -t 2 "$id" >/dev/null || true' EXIT
sleep 2
docker run "${opts[@]}" --network "container:$id" -v "$PWD:/trial:ro" -v "$PWD/../judge:/libclient:ro" -e PYTHONPATH=/libclient -w /trial python:3.12-slim python -B http_trial.py
