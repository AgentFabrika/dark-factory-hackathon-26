"""Local reading of the stage 3 starting policy. Use the organizer's world for validation."""

import json
import sys
from collections import deque

import world_3 as w


class Reference(w.World):
    def __init__(self, quarter):
        super().__init__(quarter, self, 3)

    def reset(self, data):
        pass

    def compare(self):
        pass

    def group(self, d, key, versions, plan, used, slots):
        # Breadth-first repair gives the fewest upgrades. Break ties in version order.
        q = deque([{key: v} for v in versions])
        seen = set()
        running = self.reported[d] or {}
        while q:
            changes = q.popleft()
            token = frozenset(changes.items())
            if token in seen:
                continue
            seen.add(token)
            extra = [
                dict(deployment_id=d, version=v, **self.named(k))
                for k, v in changes.items()
            ]
            if self.cost(plan + extra) > slots:
                continue
            bad = self.broken(d, plan + extra)
            if not bad:
                return extra
            owner, _, dep, wanted, _ = bad
            for k in (dep, owner):
                if k in changes or (d, k) in used or k not in running:
                    continue
                eco = k.split("/")[0]
                for v in sorted(self.targets(k), key=lambda x: w.order(eco, x)):
                    if self.older(k, running[k], v) and (
                        k != dep or w.holds(eco, v, wanted)
                    ):
                        q.append({**changes, k: v})
        return []

    def send(self, path, token, body, *expected):
        self.accepted = max(self.accepted, body["day"])
        if path != "/plans":
            return {}
        slots = body["slots"]
        rows = []
        for d, a, e in self.pairs():
            if not self.windowed(d):
                continue
            k = e["package"]
            targets = sorted(
                self.closers(a, e), key=lambda x: w.order(k.split("/")[0], x)
            )
            if targets:
                risk = self.risk(
                    self.day, [(d, a, self.due(a, e["opened_day"], self.day))]
                )
                rows.append((-risk, d, a, k, targets))
        rows.sort()
        plan = []
        used = set()
        while True:
            before = len(plan)
            for _, d, a, k, targets in rows:
                if (d, k) in used:
                    continue
                for v in targets:
                    u = dict(deployment_id=d, version=v, **self.named(k))
                    if self.cost(plan + [u]) <= slots and not self.broken(
                        d, plan + [u]
                    ):
                        plan.append(u)
                        used.add((d, k))
                        break
            if len(plan) > before:
                continue
            for _, d, a, k, targets in rows:
                if (d, k) in used:
                    continue
                extra = self.group(d, k, targets, plan, used, slots)
                if extra:
                    used.update((d, self.key_of(u)) for u in extra)
                    plan.extend(extra)
                    break
            else:
                break
        return {"plan": {**body, "upgrades": plan}}


if __name__ == "__main__":
    for line in sys.stdin:
        seed, profile = line.split()
        r = Reference(w.make_quarter(int(seed), profile=profile)).play()
        print(
            json.dumps(
                dict(seed=int(seed), profile=profile, days=r.days, baseline_loss=r.loss)
            ),
            flush=True,
        )
