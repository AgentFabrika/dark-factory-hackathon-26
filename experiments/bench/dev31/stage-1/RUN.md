# Exposure Stage 1 run procedure

The service is a Python 3.12 standard-library HTTP server with a SQLite event log.
It listens on `0.0.0.0:$PORT` (default `8080`) and stores durable state in
`$EXPOSURE_DB` (default `/app/data/exposure.db` in the image, relative `data/exposure.db`
when run directly from this directory).

## Docker build and start

From this `stage-1` directory:

```sh
docker build -t exposure-stage1 . && \
docker run --rm -e PORT=8080 -p 8080:8080 -v exposure-stage1-data:/app/data exposure-stage1
```

Without the optional named volume, `/app/data` on the container filesystem still survives
restarting that same container (including an abrupt kill), as required. The health check is:

```sh
curl -fsS http://127.0.0.1:8080/health
```

## Direct test run (optional)

```sh
PORT=8080 EXPOSURE_DB=/tmp/exposure.db python3 -m exposure.server
```

## Local checks

From this `stage-1` directory:

```sh
python3 -m unittest discover -s tests -v
```

The service has no runtime outbound network dependency and no third-party runtime packages.
