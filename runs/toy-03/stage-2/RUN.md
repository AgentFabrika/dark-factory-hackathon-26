# Stage 2: shared counter with page

Python 3.12 standard-library HTTP service. No third-party dependencies are installed, and all page assets are served from the container.

## Build and start

From the repository root, build the image and start the container in one command:

```sh
docker build -t toy-counter-stage2 stage-2 && docker run --rm -e PORT=8080 -p 8080:8080 toy-counter-stage2
```

Open `http://localhost:8080/` for the page. The service binds `0.0.0.0` and reads its port from `PORT` (default `8080`). To use another port:

```sh
docker build -t toy-counter-stage2 stage-2 && docker run --rm -e PORT=9090 -p 9090:9090 toy-counter-stage2
```

## Endpoints

All endpoints are public. JSON responses use `Content-Type: application/json`.

| Request | Response | Effect |
|---|---|---|
| `GET /` | `200` HTML page | Shows the current counter value at `data-testid="counter-value"` and an increment button at `data-testid="increment-button"` |
| `GET /health` | `200 {"status":"ok"}` | None |
| `GET /counter` | `200 {"value":0}` | Returns the current value |
| `POST /counter/increment` | `200 {"value":1}` | Adds exactly 1 and returns the new value |
| `POST /_test/reset` with `{"value":7}` | `204` with empty body | Replaces the value with 7 |

The counter starts at `0` and is shared by all clients. Increment accepts an empty body or `{}`. On page load the page reads `GET /counter`; each click on the increment button sends one `POST /counter/increment` and shows the returned value. Reloading shows the server's current value.

## Example

```sh
curl -s http://localhost:8080/health
curl -s http://localhost:8080/counter
curl -s -X POST http://localhost:8080/counter/increment
curl -s -X POST -H 'Content-Type: application/json' -d '{"value":7}' http://localhost:8080/_test/reset
curl -s http://localhost:8080/counter
```

## Local checks

With `stage-2/counter.py` and `stage-2/server.py` present:

```sh
python3 stage-2/test_server.py
python3 stage-2/test_counter.py
```
