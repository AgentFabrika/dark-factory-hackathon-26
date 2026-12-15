# Stage 4: shared counter with increment amounts

Python 3.12 standard-library HTTP service. No third-party dependencies are installed, and all page assets are served from the container.

## Build and start

From the repository root, build the image and start the container in one command:

```sh
docker build -t toy-counter-stage4 stage-4 && docker run --rm -e PORT=8080 -p 8080:8080 toy-counter-stage4
```

Open `http://localhost:8080/` for the page. The service binds `0.0.0.0` and reads its port from `PORT` (default `8080`). To use another port:

```sh
docker build -t toy-counter-stage4 stage-4 && docker run --rm -e PORT=9090 -p 9090:9090 toy-counter-stage4
```

## Endpoints

All endpoints are public. JSON responses use `Content-Type: application/json`. The counter and page are shared by all clients; concurrent increments are serialized so every request is counted once.

| Request | Response | Effect |
|---|---|---|
| `GET /` | `200` HTML page | Shows the current counter value at `data-testid="counter-value"` and an increment button at `data-testid="increment-button"` |
| `GET /health` | `200 {"status":"ok"}` | None |
| `GET /counter` | `200 {"value":0}` | Returns the current value |
| `POST /counter/increment` | `200 {"value":1}` | Adds 1 and returns the new value |
| `POST /counter/increment` with `{"by":5}` | `200 {"value":12}` | Adds 5 and returns the new value |
| `POST /counter/increment` with `{"by":1}` | `200 {"value":8}` | Adds 1, same as an absent body or `{}` |
| `POST /counter/increment` with `{"by":0}`, a negative value, a string, a fraction, or a bool | `400` | Rejects the request; the value does not move |
| `POST /_test/reset` with `{"value":7}` | `204` with empty body | Replaces the value with 7 |

The counter starts at `0`. `by` must be an integer of 1 or more. A request with no body, `{}`, or `{"by":1}` adds exactly 1; the stage-2 page button still sends an increment of 1. Twenty simultaneous clients sending `by` 1 through 20 add exactly 210 in total and each receives a distinct new value. On page load the page reads `GET /counter`; each click on the increment button sends one `POST /counter/increment` and shows the returned value. Reloading shows the server's current value.

## Example

```sh
curl -s http://localhost:8080/health
curl -s http://localhost:8080/counter
curl -s -X POST -H 'Content-Type: application/json' -d '{"by":5}' http://localhost:8080/counter/increment
curl -s -X POST -H 'Content-Type: application/json' -d '{"value":7}' http://localhost:8080/_test/reset
curl -s http://localhost:8080/counter
```

## Local checks

With `stage-4/counter.py`, `stage-4/concurrency.py` and `stage-4/server.py` present:

```sh
python3 stage-4/test_server.py
python3 stage-4/test_counter.py
python3 stage-4/test_page.py
python3 stage-4/test_concurrency.py
```
