"""The world a Cachet service lives in: a seeded episode generator and a simulator that plays an
episode against a service, enforces the rules and keeps the truth.

Evaluation material of the Cachet stages (see spec/stage-1.md and spec/stage-2.md). Standard
library only. An episode is deterministic: the same seed, size and profile make the same objects
and the same requests. The simulator reads the clock only to enforce the 1 s request limit; no
generated data depends on it.

A service, for `Episode`, has these methods (`Http` implements them over HTTP):
    reset(), register(objects), requests(tick, ids), admit(tick, capacity) -> {"tick", "keep"},
    stats() -> {"tick", "objects", "requests", "last_cost"}
"""
from __future__ import annotations

import http.client
import json
import random
import time
import urllib.parse
from dataclasses import dataclass, field

REQUEST_LIMIT = 1.0         # seconds per request (spec, delivery and limits)
RESET_LIMIT = 10.0          # seconds for POST /_test/reset
PROFILES = ("steady", "bursty", "drift")
ZIPF_S = 1.1                # popularity of the object of rank r is proportional to 1/(r+1)^S
PER_TICK = 100              # requests per tick
BURST_PERIOD, BURST_LEN, BURST_SET, BURST_SHARE = 20, 5, 10, 0.8
DRIFT_EVERY, DRIFT_STEP = 5, 3


class SimError(Exception):
    """The service broke a rule or a limit; the message names the tick."""


class HttpError(SimError):
    """A response that is not 2xx."""

    def __init__(self, status: int, body):
        super().__init__(f"HTTP {status}: {body}")
        self.status, self.body = status, body


# --- episode generation ------------------------------------------------------------------

def make_episode(seed: int, *, objects: int = 500, ticks: int = 200, profile: str = "steady",
                 stage: int = 1) -> dict:
    """An episode: objects, one capacity, and the requests of every tick.

    Object ids are 1..objects. `stage=2` adds `expires_tick` to about a tenth of the objects
    and `pinned` to three small ones. The popularity of objects is Zipf; `profile` decides how
    it behaves over time (steady, bursty, drift)."""
    if profile not in PROFILES:
        raise ValueError(f"unknown profile {profile!r}")
    rng = random.Random(seed)
    objs = [{"id": i, "size": rng.randint(1, 20), "fetch_cost": rng.randint(1, 100)}
            for i in range(1, objects + 1)]
    order = list(range(objects))
    rng.shuffle(order)                      # order[i]: the base popularity rank of object i+1
    capacity = max(1, sum(o["size"] for o in objs) // 10)
    if stage == 2:
        extra = random.Random(seed + 7_000_001)
        for o in objs:
            if extra.random() < 0.1:
                o["expires_tick"] = extra.randint(max(1, ticks // 4), ticks)
        small = [o for o in objs if o["size"] <= 5 and "expires_tick" not in o]
        for o in extra.sample(small, min(3, len(small))):
            o["pinned"] = True
        capacity = max(capacity, 4 * sum(o["size"] for o in objs if o.get("pinned")))
    cum, total = [], 0.0
    for r in range(objects):
        total += 1.0 / (r + 1) ** ZIPF_S
        cum.append(total)
    rng = random.Random(seed * 1_000_003 + PROFILES.index(profile) + 1)
    by_rank = [0] * objects                 # by_rank[r]: object index at rank r, at tick 0
    for i, r in enumerate(order):
        by_rank[r] = i
    reqs: list[list[int]] = []
    burst: list[int] = []
    for t in range(ticks):
        if profile == "drift":
            shift = (t // DRIFT_EVERY) * DRIFT_STEP
            ranks = rng.choices(range(objects), cum_weights=cum, k=PER_TICK)
            ids = [by_rank[(r + shift) % objects] + 1 for r in ranks]
        else:
            ranks = rng.choices(range(objects), cum_weights=cum, k=PER_TICK)
            ids = [by_rank[r] + 1 for r in ranks]
            if profile == "bursty":
                if t % BURST_PERIOD == 0:
                    burst = rng.sample(range(1, objects + 1), min(BURST_SET, objects))
                if t % BURST_PERIOD < BURST_LEN:
                    ids = [rng.choice(burst) if rng.random() < BURST_SHARE else i for i in ids]
        reqs.append(ids)
    return {"seed": seed, "profile": profile, "stage": stage, "capacity": capacity,
            "ticks": ticks, "objects": objs, "requests": reqs}


def _is_int(value) -> bool:
    """An integer as JSON writes one: not a boolean, not a float."""
    return type(value) is int


# --- rules -------------------------------------------------------------------------------

def expired(obj: dict, tick: int) -> bool:
    """Whether the object has expired at `tick`: `expires_tick` is set and at most `tick`."""
    return obj.get("expires_tick") is not None and obj["expires_tick"] <= tick


def miss_cost(index: dict, tick: int, ids: list[int], cached: set[int]) -> int:
    """The cost of the requests of `tick`: each occurrence of a requested object that is not in
    `cached` and has not expired at `tick` costs its `fetch_cost`."""
    return sum(index[i]["fetch_cost"] for i in ids if i not in cached and not expired(index[i], tick))


def check_keep(index: dict, tick: int, capacity: int, keep) -> list[int]:
    """The keep set an admit of `tick` answered, checked against the rules; raises SimError
    naming the tick."""
    if not isinstance(keep, list) or not all(_is_int(i) for i in keep):
        raise SimError(f"tick {tick}: keep must be a list of integer ids")
    if len(set(keep)) != len(keep):
        raise SimError(f"tick {tick}: keep lists an id twice")
    if keep != sorted(keep):
        raise SimError(f"tick {tick}: keep is not in ascending id order")
    unknown = [i for i in keep if i not in index]
    if unknown:
        raise SimError(f"tick {tick}: keep has unregistered ids {unknown[:3]}")
    used = sum(index[i]["size"] for i in keep)
    if used > capacity:
        raise SimError(f"tick {tick}: keep uses {used} of capacity {capacity}")
    dead = [i for i in keep if expired(index[i], tick + 1)]
    if dead:
        raise SimError(f"tick {tick}: keep has expired object {dead[0]}")
    absent = [i for i, o in index.items() if o.get("pinned") and not expired(o, tick + 1) and i not in keep]
    if absent:
        raise SimError(f"tick {tick}: keep lacks pinned object {absent[0]}")
    return list(keep)


# --- the player --------------------------------------------------------------------------

@dataclass(frozen=True)
class Result:
    cost: int
    ticks: int
    log: tuple = field(default=(), compare=False, repr=False)   # per tick: (tick, keep, cost, stats_cost)
    episode: dict = field(default_factory=dict, compare=False, repr=False)


class Episode:
    """Plays an episode against a service tick by tick: the requests of tick t, then admit t."""

    def __init__(self, episode: dict, service, limit: float = REQUEST_LIMIT):
        self.episode, self.service, self.limit = episode, service, limit

    def _call(self, tick: int, what: str, fn, *args, limit: float | None = None):
        limit = self.limit if limit is None else limit
        started = time.monotonic()
        try:
            out = fn(*args)
        except HttpError as err:
            raise SimError(f"tick {tick}: {what} failed: {err}") from err
        except (OSError, http.client.HTTPException, ValueError) as err:
            raise SimError(f"tick {tick}: {what} failed: {err!r}") from err
        if time.monotonic() - started > limit:
            raise SimError(f"tick {tick}: {what} took longer than {limit} s")
        return out

    def play(self) -> Result:
        ep, svc = self.episode, self.service
        index = {o["id"]: o for o in ep["objects"]}
        self._call(0, "reset", svc.reset, limit=max(RESET_LIMIT, self.limit))
        self._call(0, "register objects", svc.register, ep["objects"])
        cached: set[int] = set()
        cost, log, seen = 0, [], 0
        for t in range(ep["ticks"]):
            ids = ep["requests"][t]
            seen += len(ids)
            self._call(t, "requests", svc.requests, t, ids)
            answer = self._call(t, "admit", svc.admit, t, ep["capacity"])
            if not isinstance(answer, dict) or not _is_int(answer.get("tick")) or answer["tick"] != t:
                raise SimError(f"tick {t}: admit answered {answer!r}")
            keep = check_keep(index, t, ep["capacity"], answer.get("keep"))
            tick_cost = miss_cost(index, t, ids, cached)
            cost += tick_cost
            stats = self._call(t, "stats", svc.stats)
            want = {"tick": t, "objects": len(index), "requests": seen, "last_cost": tick_cost}
            got = {k: stats.get(k) for k in want} if isinstance(stats, dict) else stats
            if got != want or not all(_is_int(v) for v in got.values()):
                raise SimError(f"tick {t}: stats {got!r}, expected {want!r}")
            log.append((t, tuple(keep), tick_cost, stats["last_cost"]))
            cached = set(keep)
        return Result(cost, ep["ticks"], tuple(log), ep)


def audit(played: Result) -> None:
    """Re-checks a played episode from its log: every keep against the rules and the cost
    against the requests. Raises SimError."""
    ep = played.episode
    index = {o["id"]: o for o in ep["objects"]}
    cached: set[int] = set()
    total = 0
    if len(played.log) != played.ticks or played.ticks != ep["ticks"]:
        raise SimError(f"played {len(played.log)} ticks of {ep['ticks']}")
    for t, keep, cost, stats_cost in played.log:
        check_keep(index, t, ep["capacity"], list(keep))
        want = miss_cost(index, t, ep["requests"][t], cached)
        if cost != want or stats_cost != want:
            raise SimError(f"tick {t}: cost {cost}, stats {stats_cost}, expected {want}")
        total += want
        cached = set(keep)
    if total != played.cost:
        raise SimError(f"cost {played.cost} does not match the log's {total}")


# --- http --------------------------------------------------------------------------------

class Http:
    """A Cachet service over HTTP, one connection per request, held to the 1 s limit."""

    def __init__(self, base_url: str, timeout: float = REQUEST_LIMIT):
        u = urllib.parse.urlsplit(base_url)
        self.host, self.port, self.timeout = u.hostname, u.port or 80, timeout

    def call(self, method: str, path: str, body=None, timeout: float | None = None):
        """(status, parsed JSON or None). Raises OSError on a timeout or a refused connection."""
        conn = http.client.HTTPConnection(self.host, self.port, timeout=timeout or self.timeout)
        try:
            data = None if body is None else json.dumps(body).encode()
            conn.request(method, path, body=data, headers={"Content-Type": "application/json"})
            resp = conn.getresponse()
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else None)
        finally:
            conn.close()

    def _ok(self, method, path, body=None, timeout=None):
        status, out = self.call(method, path, body, timeout)
        if not 200 <= status < 300:
            raise HttpError(status, out)
        return out

    def health(self):
        return self._ok("GET", "/health")

    def reset(self):
        self._ok("POST", "/_test/reset", {}, RESET_LIMIT)

    def register(self, objects):
        return self._ok("POST", "/objects", {"objects": objects})

    def requests(self, tick, ids):
        return self._ok("POST", "/requests", {"tick": tick, "ids": ids})

    def admit(self, tick, capacity):
        return self._ok("POST", "/admit", {"tick": tick, "capacity": capacity})

    def stats(self):
        return self._ok("GET", "/stats")

    def close(self):
        pass
