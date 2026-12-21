# Exposure stage 1 — build and run

Build the image:

```sh
docker build -t exposure-stage1 stage-1
```

Start the service (the service listens on `$PORT`, default 8000; state is stored under
`$DATA_DIR`, default `/app/data`, inside the container filesystem so it survives restarts
of the same container):

```sh
docker run --rm -p 8000:8000 -e PORT=8000 exposure-stage1
```

Health check:

```sh
curl -s http://127.0.0.1:8000/health
```

Without Docker (Python 3.12 standard library only):

```sh
PORT=8000 DATA_DIR=./data python3 stage-1/serve.py
```

Policy switch: `stage-1/app/config.py` defines `POLICY_SWITCH = "reference" | "optimized"`.
