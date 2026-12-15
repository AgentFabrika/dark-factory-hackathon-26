# Toy stage 1 — shared counter

From the `stage-1/` directory, build and start the service:

```sh
docker build -t toy-stage-1 . && docker run --rm -p 8080:8080 toy-stage-1
```

The service listens on `PORT` (default `8080`) and stores its counter in memory,
starting at `0`. Endpoints: `GET /health`, `GET /counter`,
`POST /counter/increment`, and `POST /_test/reset` with `{"value": 7}`.
