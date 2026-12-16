"""Rehearsal only. Compare a real HTTP stage 2 service with the starting policy."""

import argparse
import json
import re
import time

import world_2 as w


class Starting(w.World):
    """Local baseline, no candidate HTTP calls. Reuse the simulator's upgrade checks."""

    def __init__(self, quarter):
        super().__init__(quarter, self, 2)

    def reset(self, data):
        pass

    def compare(self):
        # No independent service to audit for this in-process reference.
        pass

    def send(self, path, token, body, *expected):
        self.accepted = max(self.accepted, body["day"])
        if path != "/plans":
            return {}
        upgrades = []
        chosen = set()
        exposures = []
        for d, a, e in self.pairs():
            if not self.windowed(d):
                continue
            due = self.due(a, e["opened_day"], self.day)
            risk = self.risk(self.day, [(d, a, due)])
            exposures.append((-risk, d, a, e))
        for _, d, a, e in sorted(exposures):
            key = e["package"]
            if (d, key) in chosen:
                continue
            ecosystem = key.split("/")[0]
            for v in sorted(self.closers(a, e), key=lambda ver: w.order(ecosystem, ver)):
                upgrade = dict(deployment_id=d, version=v, **self.named(key))
                if self.cost(upgrades + [upgrade]) <= body["slots"]:
                    chosen.add((d, key))
                    upgrades.append(upgrade)
                    break
        return {"plan": {**body, "upgrades": upgrades}}


def baseline(seed):
    return Starting(w.make_quarter(seed)).play().loss


def run(seed, ui):
    h = w.Http("http://127.0.0.1:8080")
    row = dict(seed=seed, audit=False)
    world = None
    try:
        for _ in range(30):
            try:
                if h.client.get("/health").status_code == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            raise RuntimeError("health")
        world = w.World(w.make_quarter(seed), h, 2)
        if ui:
            for _ in range(12):
                world.step()
            # Forward only this generated simulator fixture to the browser in memory.
            return {"ops": world.ops, "day": world.day}
        started = time.monotonic()
        result = world.play()
        w.audit(world)
        row.update(
            days=result.days,
            loss=result.loss,
            audit=True,
            elapsed_s=round(time.monotonic() - started, 2),
        )
    except Exception as e:
        if ui:
            raise RuntimeError("could not create synthetic UI fixture") from None
        row.update(days=world.day if world else 0, error=type(e).__name__)
        row["reason"] = [
            s
            for s in (
                "slots",
                "no response",
                "upgrades",
                "answered",
                "would close",
                "the service says",
                "outside",
                "exposures",
            )
            if s in str(e)
        ]
        status = re.search(r"answered ([0-9]{3})", str(e))
        if status:
            row["http_status"] = int(status[1])
    finally:
        h.close()
    row.update(calls=h.calls, peak_ms=round(h.slowest * 1000, 2))
    if row["audit"]:
        row["baseline_loss"] = baseline(seed)
        row["score"] = round(max(0, 100 * (1 - row["loss"] / row["baseline_loss"])), 1)
    return row


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("seeds", type=int, nargs="+")
    p.add_argument("--ui", action="store_true")
    args = p.parse_args()
    if args.ui and len(args.seeds) != 1:
        p.error("one seed for UI")
    for seed in args.seeds:
        print(json.dumps(run(seed, args.ui)), flush=True)
