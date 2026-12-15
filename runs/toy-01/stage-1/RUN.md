# Stage 1 — shared counter

Build and start the service from this directory:

```sh
docker build -t toy-counter-stage1 . && docker run --rm -p 8080:8080 -e PORT=8080 toy-counter-stage1
```

The service listens on `0.0.0.0:$PORT` (default `8080`). Verify with `curl http://127.0.0.1:8080/health`.
