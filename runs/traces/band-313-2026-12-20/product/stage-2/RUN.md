# Exposure Stage 2

Build and start the service from this directory:

```sh
docker build -t exposure-stage2 .
docker run --rm -p 8080:8000 -e PORT=8000 exposure-stage2
```

The service listens on `PORT` (default 8000) inside the container and keeps its
state under `DATA_DIR` (default `/data`) so restarting the same container keeps
every acknowledged change and idempotency record. The operations dashboard is
served at `/dashboard` by the service itself and loads nothing from another host.
