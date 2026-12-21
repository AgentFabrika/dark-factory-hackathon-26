# Exposure stage 3 - build and run

Build the image:

```sh
docker build -t exposure-stage3 stage-3
```

Start the service (the service listens on `$PORT`, default 8000; state is stored under
`$DATA_DIR`, default `/app/data`, inside the container filesystem so it survives restarts
of the same container):

```sh
docker run --rm -p 8000:8000 -e PORT=8000 exposure-stage3
```

Health check and operations dashboard (dashboard needs no token):

```sh
curl -s http://127.0.0.1:8000/health
open http://127.0.0.1:8000/dashboard
```

Without Docker (Python 3.12 standard library only):

```sh
PORT=8000 DATA_DIR=./data python3 stage-3/serve.py
```

Policy switch: `stage-3/app/config.py` defines `POLICY_SWITCH = "reference" | "optimized"`.
