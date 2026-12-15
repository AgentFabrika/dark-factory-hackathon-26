# Stage 1: shared counter

Python 3.12 standard-library HTTP service. No third-party dependencies are installed.

## Build and start

From the repository root, build the image and start the container in one command:

```sh
docker build -t toy-counter-stage1 stage-1 && docker run --rm -e PORT=8080 -p 8080:8080 toy-counter-stage1
```

The service binds `0.0.0.0` and reads its port from `PORT` (default `8080`). To use another port:

```sh
docker build -t toy-counter-stage1 stage-1 && docker run --rm -e PORT=9090 -p 9090:9090 toy-counter-stage1
```

## Endpoints

All endpoints are public and JSON responses use `Content-Type: application/json`.

| Request | Response | Effect |
|---|---|---|
| `GET /health` | `200 {"status":"ok"}` | None |
| `GET /counter` | `200 {"value":0}` | Returns the current value |
| `POST /counter/increment` | `200 {"value":1}` | Adds exactly 1 and returns the new value |
| `POST /_test/reset` with `{"value":7}` | `204` with empty body | Replaces the value with 7 |

The counter starts at `0` and is shared by all clients. Increment accepts an empty body or `{}`.

## Example

```sh
curl -s http://localhost:8080/health
curl -s http://localhost:8080/counter
curl -s -X POST http://localhost:8080/counter/increment
curl -s -X POST -H 'Content-Type: application/json' -d '{"value":7}' http://localhost:8080/_test/reset
curl -s http://localhost:8080/counter
```

## Local checks

With `stage-1/counter.py` and `stage-1/server.py` present:

```sh
python3 stage-1/test_server.py
```
