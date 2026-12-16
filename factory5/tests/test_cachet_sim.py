import sys
import threading
import unittest
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import subprocess
import time

CACHET = Path(__file__).resolve().parent.parent / "problems" / "cachet"
sys.path.insert(0, str(CACHET))
import sim  # noqa: E402
from sim import Episode, Http, SimError, audit, make_episode  # noqa: E402


class FakeService:
    """In-process Cachet: the reference policy (stage 1 and 2 rules), or a variant."""

    def __init__(self, policy="count"):
        self.policy = policy
        self.reset()

    def reset(self):
        self.objs, self.reqs, self.keeps, self.caps = {}, {}, {}, {}
        self.last = None
        self.last_cost = 0
        self.total = 0

    def register(self, objects):
        for o in objects:
            self.objs[o["id"]] = dict(o)

    def requests(self, tick, ids):
        self.reqs.setdefault(tick, []).extend(ids)
        self.total += len(ids)

    def _expired(self, o, u):
        return o.get("expires_tick") is not None and o["expires_tick"] <= u

    def _choose(self, tick, capacity):
        u = tick + 1
        live = {i: o for i, o in self.objs.items() if not self._expired(o, u)}
        keep = [i for i, o in live.items() if o.get("pinned")]
        rem = capacity - sum(live[i]["size"] for i in keep)
        span = 3 if self.policy == "window_cost" else 1
        counts = Counter(i for t in range(tick - span + 1, tick + 1) for i in self.reqs.get(t, [])
                         if i in live and not live[i].get("pinned"))
        weighted = self.policy in ("count_cost", "window_cost")
        weight = (lambda i: counts[i] * live[i]["fetch_cost"]) if weighted else (lambda i: counts[i])
        for i in sorted(counts, key=lambda i: (-weight(i), i)):
            if live[i]["size"] <= rem:
                keep.append(i)
                rem -= live[i]["size"]
        return sorted(keep)

    def admit(self, tick, capacity):
        keep = self._choose(tick, capacity)
        prev = set(self.keeps.get(tick - 1, []))
        self.last_cost = sum(self.objs[i]["fetch_cost"] for i in self.reqs.get(tick, [])
                             if i not in prev and not self._expired(self.objs[i], tick))
        self.keeps[tick], self.last = keep, tick
        return {"tick": tick, "keep": keep}

    def stats(self):
        return {"tick": self.last, "objects": len(self.objs), "requests": self.total,
                "last_cost": self.last_cost}


def full(profile, stage=1, service=None):
    """Seed 7 at the default scale (500 objects, 200 ticks)."""
    ep = make_episode(7, profile=profile, stage=stage)
    svc = service or FakeService()
    return ep, Episode(ep, svc).play(), svc


def literal_reference(objects, requests, capacity, tick, stage):
    """The keep set of `tick`, written step by step from stage-1.md section 10 (and the stage-2
    policy), with no shared code with FakeService."""
    index = {}
    for o in objects:
        index[o["id"]] = o
    nxt = tick + 1
    space_left = capacity
    keep = []
    if stage == 2:
        for oid in sorted(index):
            o = index[oid]
            dead = o.get("expires_tick") is not None and o["expires_tick"] <= nxt
            if o.get("pinned") and not dead:
                keep.append(oid)
                space_left = space_left - o["size"]
    counts = {}
    for oid in requests[tick]:
        o = index[oid]
        if stage == 2:
            if o.get("pinned") or (o.get("expires_tick") is not None and o["expires_tick"] <= nxt):
                continue
        counts[oid] = counts.get(oid, 0) + 1
    pending = list(counts)
    while pending:
        best = pending[0]
        for oid in pending:
            if counts[oid] > counts[best] or (counts[oid] == counts[best] and oid < best):
                best = oid
        pending.remove(best)
        if index[best]["size"] <= space_left:
            keep.append(best)
            space_left = space_left - index[best]["size"]
    keep.sort()
    return keep


GOLDEN = {  # seed 7, default scale, reference policy: (stage, profile) -> episode cost
    (1, "steady"): 367640, (1, "bursty"): 337821, (1, "drift"): 383358,
    (2, "steady"): 353752, (2, "bursty"): 322748, (2, "drift"): 362739,
}


def play(seed=7, profile="steady", service=None, stage=1, **kw):
    ep = make_episode(seed, profile=profile, ticks=60, objects=120, stage=stage)
    res = Episode(ep, service or FakeService(), **kw).play()
    return ep, res


class CachetSimTests(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(make_episode(7), make_episode(7))
        self.assertNotEqual(make_episode(7), make_episode(8))
        a = Episode(make_episode(7, ticks=40), FakeService()).play()
        b = Episode(make_episode(7, ticks=40), FakeService()).play()
        self.assertEqual(a.cost, b.cost)
        self.assertEqual(a.ticks, 40)

    def test_capacity_enforced(self):
        class Greedy(FakeService):
            def admit(self, tick, capacity):
                out = super().admit(tick, capacity)
                if tick == 3:
                    out["keep"] = sorted(self.objs)
                return out
        with self.assertRaises(SimError) as cm:
            play(service=Greedy())
        self.assertIn("tick 3", str(cm.exception))

    def test_reference_cost_positive_and_beatable(self):
        better = 0
        for profile in ("steady", "bursty", "drift"):
            _, ref, _ = full(profile)
            _, var, _ = full(profile, service=FakeService("window_cost"))
            self.assertGreater(ref.cost, 0)
            better += var.cost <= 0.95 * ref.cost
        self.assertGreaterEqual(better, 2)

    def test_profiles_differ(self):
        def top_share(ids, k=10):
            return sum(n for _, n in Counter(ids).most_common(k)) / len(ids)

        def mean(xs):
            return sum(xs) / len(xs)

        steady, bursty, drift = (make_episode(7, profile=p)["requests"] for p in ("steady", "bursty", "drift"))
        burst_ticks = [t for t in range(200) if t % 20 < 5]
        calm = mean([top_share(steady[t]) for t in range(200)])
        self.assertGreater(mean([top_share(bursty[t]) for t in burst_ticks]), calm + 0.25)

        def hottest(reqs, lo):
            return Counter(i for t in range(lo, lo + 5) for i in reqs[t]).most_common(1)[0][0]
        self.assertNotEqual(hottest(drift, 0), hottest(drift, 150))
        self.assertEqual(hottest(steady, 0), hottest(steady, 150))

    def test_request_batches_stay_within_limits(self):
        for profile in ("steady", "bursty", "drift"):
            ep = make_episode(7, profile=profile)
            self.assertLessEqual(max(len(t) for t in ep["requests"]), 10_000)

    def test_slow_reset_is_allowed(self):
        class SlowReset(FakeService):
            def reset(self):
                time.sleep(0.1)
                super().reset()
        _, res = play(service=SlowReset(), limit=0.05)
        self.assertEqual(res.ticks, 60)

    def test_bool_and_float_ticks_are_rejected(self):
        class Boolish(FakeService):
            def stats(self):
                s = super().stats()
                if s["tick"] == 1:
                    s["tick"] = True
                return s
        with self.assertRaises(SimError):
            play(service=Boolish())

        class Floaty(FakeService):
            def admit(self, tick, capacity):
                out = super().admit(tick, capacity)
                out["tick"] = float(tick)
                return out
        with self.assertRaises(SimError):
            play(service=Floaty())

    def test_unsorted_keep_is_rejected(self):
        class Backwards(FakeService):
            def admit(self, tick, capacity):
                out = super().admit(tick, capacity)
                out["keep"] = out["keep"][::-1]
                return out
        with self.assertRaises(SimError) as cm:
            play(service=Backwards())
        self.assertIn("ascending", str(cm.exception))

    def test_independent_reference_agrees_tick_by_tick(self):
        for stage in (1, 2):
            for profile in ("steady", "bursty", "drift"):
                ep, _, svc = full(profile, stage)
                for t in range(ep["ticks"]):
                    want = literal_reference(ep["objects"], ep["requests"], ep["capacity"], t, stage)
                    self.assertEqual(svc.keeps[t], want, f"stage {stage} {profile} tick {t}")

    def test_golden_reference_costs(self):
        for (stage, profile), cost in GOLDEN.items():
            _, res, _ = full(profile, stage)
            self.assertEqual(res.cost, cost, f"stage {stage} {profile}")

    def test_stage1_objects_have_no_stage2_fields(self):
        ep = make_episode(7, ticks=5, objects=50)
        self.assertEqual(set(ep["objects"][0]), {"id", "size", "fetch_cost"})

    def test_stage2_reference_passes_audit(self):
        ep, res = play(stage=2)
        self.assertTrue(any(o.get("pinned") for o in ep["objects"]))
        self.assertTrue(any(o.get("expires_tick") is not None for o in ep["objects"]))
        self.assertIsNone(audit(res))

    def test_pinned_dropped_is_rejected(self):
        class Drops(FakeService):
            def admit(self, tick, capacity):
                out = super().admit(tick, capacity)
                out["keep"] = [i for i in out["keep"] if not self.objs[i].get("pinned")]
                return out
        with self.assertRaises(SimError) as cm:
            play(stage=2, service=Drops())
        self.assertIn("tick 0", str(cm.exception))
        self.assertIn("pinned", str(cm.exception))

    def test_expired_kept_is_rejected(self):
        class Keeps(FakeService):
            def admit(self, tick, capacity):
                out = super().admit(tick, capacity)
                dead = [i for i, o in self.objs.items() if self._expired(o, tick + 1)]
                if dead:
                    out["keep"] = [dead[0]]
                return out
        with self.assertRaises(SimError) as cm:
            play(stage=2, service=Keeps())
        self.assertIn("expired", str(cm.exception))

    def test_wrong_stats_is_rejected(self):
        class Lies(FakeService):
            def stats(self):
                s = super().stats()
                s["last_cost"] += 1
                return s
        with self.assertRaises(SimError) as cm:
            play(service=Lies())
        self.assertIn("tick 0", str(cm.exception))

    def test_slow_service_names_tick(self):
        class Slow(FakeService):
            def admit(self, tick, capacity):
                if tick == 2:
                    time.sleep(0.1)
                return super().admit(tick, capacity)
        with self.assertRaises(SimError) as cm:
            play(service=Slow(), limit=0.05)
        self.assertIn("tick 2", str(cm.exception))

    def test_audit_catches_tampered_cost(self):
        _, res = play()
        audit(res)
        bad = sim.Result(res.cost + 1, res.ticks, res.log, res.episode)
        with self.assertRaises(SimError):
            audit(bad)

    def test_worked_example_in_spec(self):
        svc = FakeService()
        svc.register([{"id": 1, "size": 4, "fetch_cost": 10}, {"id": 2, "size": 3, "fetch_cost": 5},
                      {"id": 3, "size": 5, "fetch_cost": 1}, {"id": 4, "size": 2, "fetch_cost": 7}])
        svc.requests(6, [3, 3, 3, 1, 1, 2, 2, 4, 4])
        self.assertEqual(svc.admit(6, 11)["keep"], [1, 3, 4])
        svc.requests(7, [2, 2, 1, 4])
        svc.admit(7, 11)
        self.assertEqual(svc.last_cost, 10)
        svc.requests(8, [])
        self.assertEqual(svc.admit(8, 11)["keep"], [])

    def test_stage2_worked_example_in_spec(self):
        svc = FakeService()
        svc.register([{"id": 1, "size": 4, "fetch_cost": 10}, {"id": 2, "size": 3, "fetch_cost": 5},
                      {"id": 3, "size": 5, "fetch_cost": 1}, {"id": 4, "size": 2, "fetch_cost": 7, "expires_tick": 7},
                      {"id": 9, "size": 2, "fetch_cost": 3, "pinned": True}])
        svc.requests(6, [3, 3, 3, 1, 1, 2, 2, 4, 4])
        self.assertEqual(svc.admit(6, 11)["keep"], [1, 3, 9])


class VocabularyTests(unittest.TestCase):
    def test_cachet_files_are_free_of_exposure_track_terms(self):
        kickoff = Path(os.environ.get("KICKOFF") or CACHET.parents[3] / "starfield-buildathon-2026").resolve()
        if not (kickoff / "harness" / "vocabulary.py").exists():
            self.skipTest(f"kickoff checkout not found at {kickoff}; set KICKOFF to run this check")
        sys.path.insert(0, str(kickoff))
        try:
            from harness.vocabulary import for_track, terms_in
        finally:
            sys.path.remove(str(kickoff))
        banned = set(for_track("exposure"))
        self.assertTrue(banned, "vocabulary for the exposure track did not load")
        files = [*CACHET.glob("*.py"), *(CACHET / "spec").glob("*.md"), Path(__file__)]
        self.assertGreaterEqual(len(files), 5)
        for path in files:
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for _kind, term in terms_in(line):
                    self.assertNotIn(term, banned, f"{path.name}:{n} {term}")


class _Handler(BaseHTTPRequestHandler):
    svc = None

    def log_message(self, *a):
        pass

    def _send(self, status, body=None):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"status": "ok"})
        elif self.path == "/stats":
            self._send(200, self.svc.stats())
        else:
            self._send(404, {"error": {"code": "no_route", "message": self.path}})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        s = self.svc
        if self.path == "/_test/reset":
            s.reset()
            self._send(204)
        elif self.path == "/objects":
            if any(o["size"] < 1 or o["fetch_cost"] < 1 for o in body["objects"]):
                self._send(422, {"error": {"code": "invalid_input", "message": "size"}})
                return
            s.register(body["objects"])
            self._send(201, {"registered": len(body["objects"])})
        elif self.path == "/requests":
            s.requests(body["tick"], body["ids"])
            self._send(200, {"tick": body["tick"], "received": len(body["ids"])})
        elif self.path == "/admit":
            if body["tick"] in s.keeps:
                self._send(409, {"error": {"code": "already_admitted", "message": "once per tick"}})
            else:
                self._send(200, s.admit(body["tick"], body["capacity"]))


class HttpTests(unittest.TestCase):
    def setUp(self):
        _Handler.svc = FakeService()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_http_play_matches_in_process(self):
        ep = make_episode(7, ticks=30, objects=80)
        over_http = Episode(ep, Http(self.url)).play()
        local = Episode(ep, FakeService()).play()
        self.assertEqual(over_http.cost, local.cost)
        audit(over_http)

    def test_http_conflict_names_tick(self):
        http = Http(self.url)
        http.reset()
        http.register([{"id": 1, "size": 1, "fetch_cost": 1}])
        http.admit(0, 5)
        with self.assertRaises(sim.HttpError) as cm:
            http.admit(0, 5)
        self.assertEqual(cm.exception.status, 409)

    def test_sample_test_runs_against_service(self):
        env = dict(os.environ, CACHET_URL=self.url)
        out = subprocess.run([sys.executable, str(CACHET / "sample_test.py")], env=env,
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)


if __name__ == "__main__":
    unittest.main()
