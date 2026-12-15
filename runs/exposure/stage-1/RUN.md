# Exposure — Stage 1

This folder is a complete, self-contained HTTP service implementing the Stage 1 Exposure
API. It uses only the Python 3.12 standard library at runtime and keeps durable state in
SQLite under `DATA_DIR` (default `/app/data` in the image, `/tmp/exposure-data` when run
directly).

## Build and start

```sh
docker build -t exposure-stage1 .
docker run --rm -e PORT=8080 -p 8080:8080 exposure-stage1
```

The service listens on `0.0.0.0:$PORT` and becomes healthy at `GET /health`.

State lives inside the container filesystem at `DATA_DIR`. Restarting the same container
(including an abrupt process restart) keeps the service's state and idempotency responses.
If you want to retain state across container replacement, mount a volume on `/app/data`:

```sh
docker run --rm -e PORT=8080 -p 8080:8080 -v exposure-data:/app/data exposure-stage1
```

## Run without Docker

From this folder, with Python 3.12+:

```sh
DATA_DIR=/tmp/exposure-data PORT=8080 python -u app.py
```

## Local checks

The tests use only the standard library and spawn a local server on a temporary data
directory:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 tests/test_api.py
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 python3 tests/test_planning.py
```

## State transfer

`GET /_test/export` returns the service's complete transfer document. `POST /_test/import`
accepts a document produced by this service and returns `204`; documents with an unknown
format, a failed integrity check, or inconsistent state are rejected with
`422 validation_failed` and leave the current state unchanged. `POST /_test/reset`
replaces all state with the provided fleet definition.
