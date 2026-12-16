# Cachet — Stage 1: what to keep for the next tick

This stage defines the initial service and its API.

Work from the requirements in this document. Source code, API documentation and schemas from
existing products in this domain must not be used.

## 1. Scope

Cachet is the backend of a cache that sits in front of a slow origin. It is told about the
origin's objects: how big each is and what it costs to fetch it. Time runs in **ticks**. In
each tick a batch of requests for objects arrives, and at the end of it the service decides
which objects to keep cached for the next tick, within a capacity the caller gives it.

Only the HTTP API is required. The service does not fetch anything, serve object bodies or
read any clock. Which objects to keep is the service's decision.

The following apply to all operations:

1. A **tick** is an integer, 0 or more. The service takes it from the request and never from
   its own clock. Ticks go in order, one at a time, starting at 0 after a reset (§4).
2. A **request** is one id in the `ids` of a `POST /requests`. The same id may appear many
   times in one tick; each appearance is a request.
3. The **keep set** of tick `t` is the answer to the admit of tick `t` (§7). It is the set of
   objects cached during tick `t+1`. During tick 0 nothing is cached.
4. A request in tick `t` is a **hit** when its object is in the keep set of tick `t-1`, and a
   **miss** otherwise. Every miss costs the object's `fetch_cost`. Ticks are never
   reordered, and a keep set does not carry over: the cache of a tick is exactly the keep set
   before it.

Fetching, eviction mechanics and object contents are out of scope.

## 2. Delivery and limits

Deliver an HTTP service, a `Dockerfile` and a `RUN.md` with a command that builds and
starts the service without manual setup. Language, framework and storage are unrestricted.

The submitted `Dockerfile` is built, the resulting image is started with `-e PORT=<port>`
and a port mapping, and only its HTTP behaviour is exercised. Runtime networking has no
outbound access.

### Resource limits

| Limit | Value |
|---|---|
| CPU | 2 vCPU |
| Memory | 1 GiB |
| Start to first healthy response | 60 s |
| Data volume | up to 2,000 objects, 500 ticks, 10,000 ids per `POST /requests` |
| Per-request timeout | 1 s (10 s for `POST /_test/reset`) |
| Outbound network | available during `docker build`, **none at run time** |
| Disk | kept across a restart of the container |

State survives a restart of the container, including one that gives the process no chance to
shut down: every response the service has sent stays true after it.

`sim.py`, shipped with this stage, is the evaluation material: it generates episodes (a
seeded set of objects and the requests of every tick), plays them against a service over HTTP
and computes the cost (§9). A service answering any request in more than 1 s fails the
episode. `sample_test.py` holds four smoke checks of the contract.

The reference costs of `make_episode(7)` at its default size (500 objects, 200 ticks), for
the reference policy of §10 played by `sim.py`, are the target an independent implementation
of §10 must reproduce exactly:

| Profile | Cost |
|---|---|
| `steady` | 367640 |
| `bursty` | 337821 |
| `drift` | 383358 |

(For `make_episode(7, stage=2)`, under the stage-2 policy: `steady` 353752, `bursty` 322748,
`drift` 362739.) The simulator never sends more than 10,000 ids in one request.

## 3. Values

An **id** is an integer from 1 to 1,000,000. A **size** and a **fetch_cost** are integers
from 1 to 1,000,000. A **capacity** is an integer from 0 to 1,000,000,000. Where ids are
ordered, they compare as numbers.

## 4. Runtime contract

- `GET /health` returns `200` once the service is ready.
- Errors are `{"error": {"code": "<code>", "message": "<text>"}}` with the status given in
  this document. A malformed body, a missing field, a wrong type, a value out of range, or a
  field that is not named for the body is `422 invalid_input`.
- A request is checked in this order, and the first failure is the response: first its body
  and values (`422 invalid_input`), then tick order (`409`), then the state it needs (an
  unknown id, an existing object, capacity). A `422 invalid_input` is therefore never
  answered with a `409`.
- `POST /_test/reset` replaces all state with an empty one and returns `204`. After it there
  are no objects, no requests and no admitted ticks, and the open tick is 0.

## 5. Objects

`POST /objects` registers objects. The body is a non-empty list in `objects`:

```json
{"objects": [{"id": 1, "size": 4, "fetch_cost": 10}]}
```

It answers `201 {"registered": <n>}`. The batch is all or nothing: one invalid entry, or an
id twice in the batch, is `422 invalid_input` and registers none. An id that is already
registered is `409 object_exists` and registers none, unless every object of the batch is
already registered with exactly these values, which is `201` and changes nothing. Objects may be registered
at any time.

## 6. Requests

`POST /requests {"tick": <t>, "ids": [<id>, ...]}` adds the ids to the requests of tick `t`
and answers `200 {"tick": <t>, "received": <n>}`. `ids` may be empty; more than 10,000 ids in one request is `422 invalid_input`. The call may be made
several times for one tick; the requests add up.

- `t` must be the open tick, the one after the last admitted tick (0 when none). A lower `t`
  is `409 tick_closed`; a higher one is `409 tick_out_of_order`. Neither changes anything.
- An id that is not registered is `422 unknown_object`, and none of the ids count.

## 7. Admit

`POST /admit {"tick": <t>, "capacity": <c>}` closes tick `t` and answers
`200 {"tick": <t>, "keep": [<id>, ...]}`: the keep set of `t`, ids in ascending order, each at
most once, every id registered, the total `size` of the set at most `c`.

- Exactly one admit per tick. `t` equal to or lower than the last admitted tick is
  `409 already_admitted`; `t` higher than the open tick is `409 tick_out_of_order`. Neither
  changes anything. `t` is the open tick otherwise, whether or not it had any requests.
- The answer to an admit is final. After a restart (§2) the same tick is still admitted, with
  the same keep set.
- `c` may differ from tick to tick.

## 8. Stats

`GET /stats` answers `200`:

```json
{"tick": 3, "objects": 500, "requests": 1204, "last_cost": 87}
```

- `tick`: the last admitted tick, or `null` when none.
- `objects`: how many objects are registered.
- `requests`: how many requests were received since the last reset, in every tick including
  the open one.
- `last_cost`: the cost (§9) of the last admitted tick's requests, or 0 when none.

## 9. Objective

The cost of tick `t` is the sum of `fetch_cost`, over every request of tick `t`, of the
requests that miss (§1 rule 4). A repeated id counts at every appearance. The cost of tick 0
is the `fetch_cost` of all its requests, because nothing is cached. The **cost of an
episode** is the sum of the costs of its ticks; the lower, the better. The simulator computes
the cost from its own record of the requests and the keep sets, never from `last_cost`, and
fails an episode whose `last_cost` differs from its own.

A service may answer any keep set that satisfies §7, using anything it has seen: the objects,
the requests of earlier ticks and the requests received so far in tick `t`. A service that
keeps better objects ends the same episode with a lower cost.

## 10. A starting policy

The following policy satisfies this document. It is the **reference policy**; it is a starting
point, not a requirement, and a result is measured against it.

> For the admit of tick `t`, count the requests of tick `t` per id (every appearance counts).
> List the ids that have at least one request, in order of count, highest first, and on a tie
> the lower id first. Start with the capacity `c` as the space left. Take the list in order:
> when the object's `size` is at most the space left, add it to the keep set and take its size
> from the space left; otherwise skip it and go on to the next one. Stop at the end of the
> list. Requests of tick `t-1` or earlier have no effect. Answer the set in ascending id
> order.

So a tick without requests keeps nothing, and an object that does not fit is skipped without
stopping the walk: a later, smaller one may still fit.

Worked example. Objects `1` (size 4, cost 10), `2` (size 3, cost 5), `3` (size 5, cost 1),
`4` (size 2, cost 7). Capacity 11.

| Tick | Requests | Keep set answered | Cost of the tick |
|---|---|---|---|
| 6 | `3 3 3 1 1 2 2 4 4` | `[1, 3, 4]` | (not shown) |
| 7 | `2 2 1 4` | `[1, 2, 4]` | 10 |
| 8 | (none) | `[]` | 0 |

At tick 6 the counts are 3 for object `3`, then 2 each for `1`, `2` and `4`, taken in the
order `3, 1, 2, 4`. Object `3` leaves 6, object `1` leaves 2, object `2` (size 3) is skipped,
object `4` (size 2) fits and leaves 0. The tick-7 requests (`2 2 1 4`) find `1` and
`4` cached and miss `2` twice: 5 + 5 = 10. Its counts are 2 for object `2`, then 1 each for
`1` and `4`: `2` leaves 8, `1` leaves 4, `4` leaves 2, so the keep set is `[1, 2, 4]`. At
tick 8 nothing was requested, so nothing is kept.
