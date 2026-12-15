"""Planning policy module for Exposure stage 1 (MLTune draft).

State shape (JSON-like, all values already validated by the service):
  state["deployments"] = {
      deployment_id: {
          "criticality": int,
          "windows": [int, ...],
          "packages": {package: version},
      }
  }
  state["releases"] = {package: [version, ...]}
  state["advisories"] = {
      advisory_id: {
          "package": str,
          "ranges": [{"introduced": version|None, "fixed": version|None}, ...],
          "severity": int,
          "likelihood": int,
          "published_day": int,
          "exploited_day": int|None,
      }
  }
  state["exposures"] = [
      {"deployment_id": str, "advisory_id": str, "package": str, "version": str,
       "opened_day": int, "fix_by": int, "exploited": bool, "overdue": bool}, ...
  ]
"""
from __future__ import annotations

import re

VERSION = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")


def vtuple(text):
    m = VERSION.fullmatch(text)
    if not m:
        raise ValueError(text)
    return tuple(int(x) for x in m.groups())


def inside(v, ranges):
    at = vtuple(v)
    return any((r["introduced"] is None or at >= vtuple(r["introduced"]))
               and (r["fixed"] is None or at < vtuple(r["fixed"]))
               for r in ranges)


def fix_by(opened_day, severity):
    if severity >= 90:
        return opened_day + 7
    if severity >= 70:
        return opened_day + 30
    if severity >= 40:
        return opened_day + 90
    return opened_day + 180


def weight(criticality, severity, exploited, day, due):
    return (criticality * severity * (10 if exploited else 1)
            * (5 if day > due else 1))


def reference_plan_upgrades(state, day, slots):
    """The starting policy of spec section 14, verbatim."""
    advisories = state["advisories"]
    releases = state["releases"]
    deployments = state["deployments"]
    rows = []
    for e in state["exposures"]:
        d = deployments[e["deployment_id"]]
        if day % 7 not in d["windows"]:
            continue
        a = advisories[e["advisory_id"]]
        running = vtuple(e["version"])
        targets = [v for v in releases.get(e["package"], ())
                   if vtuple(v) > running and not inside(v, a["ranges"])]
        if not targets:
            continue
        w = weight(d["criticality"], a["severity"], a["exploited_day"] is not None,
                   day, e["fix_by"])
        rows.append((-w, e["deployment_id"], e["advisory_id"], e, a))
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    upgrades, taken = [], set()
    for _, deployment_id, advisory_id, e, a in rows:
        if len(upgrades) >= slots:
            break
        pair = (deployment_id, e["package"])
        if pair in taken:
            continue
        running = vtuple(e["version"])
        candidates = [v for v in releases.get(e["package"], ())
                      if vtuple(v) > running and not inside(v, a["ranges"])]
        if not candidates:
            continue
        target = min(candidates, key=vtuple)
        upgrades.append({"deployment_id": deployment_id, "package": e["package"],
                         "version": target})
        taken.add(pair)
    return upgrades


def _expected_weight(criticality, a, day, due):
    sev = a["severity"]
    if a["exploited_day"] is not None:
        exploit_factor = 10.0
    else:
        p = max(0.0, min(1.0, a["likelihood"] / 1000.0))
        t = max(0, day - a["published_day"])
        prob = 1.0 - (1.0 - p) ** t if p > 0 else 0.0
        exploit_factor = 1.0 + 9.0 * prob
    late = 5.0 if day > due else 1.0
    return criticality * sev * exploit_factor * late


def _future_score(criticality, a, day, due, horizon):
    """Expected cumulative exposure weight from `day` through `day + horizon`."""
    total = 0.0
    for t in range(day, day + horizon + 1):
        total += _expected_weight(criticality, a, t, due)
    return total


def _select_smart(state, day, slots, *, score_mode, horizon):
    advisories = state["advisories"]
    releases = state["releases"]
    deployments = state["deployments"]
    exposures = state["exposures"]

    scores = {}
    if score_mode == "expected":
        for idx, e in enumerate(exposures):
            d = deployments[e["deployment_id"]]
            a = advisories[e["advisory_id"]]
            scores[idx] = _future_score(d["criticality"], a, day, e["fix_by"], horizon)

    pairs = {}
    for idx, e in enumerate(exposures):
        d = deployments[e["deployment_id"]]
        if day % 7 not in d["windows"]:
            continue
        running = vtuple(e["version"])
        if not any(vtuple(v) > running for v in releases.get(e["package"], ())):
            continue
        pairs.setdefault((e["deployment_id"], e["package"]), []).append((idx, e))

    options = []
    for (deployment_id, package), items in pairs.items():
        d = deployments[deployment_id]
        running = vtuple(items[0][1]["version"])
        vals = [v for v in releases.get(package, ()) if vtuple(v) > running]
        open_ids = {e["advisory_id"] for _, e in items}
        # Known advisories for this package that are not currently open on this
        # deployment could be opened by a bad target version.
        other = []
        for aid, a in advisories.items():
            if a["package"] == package and aid not in open_ids:
                if score_mode == "expected":
                    due = fix_by(day, a["severity"])
                    other.append((a, _future_score(d["criticality"], a, day, due, horizon)))
                else:
                    other.append((a, weight(d["criticality"], a["severity"], False,
                                            day, day)))
        best = None
        for v in vals:
            closed_idx = [(idx, e) for idx, e in items
                          if not inside(v, advisories[e["advisory_id"]]["ranges"])]
            if not closed_idx:
                continue
            new_cost = 0.0
            for a, sc in other:
                if inside(v, a["ranges"]):
                    new_cost += sc
            if score_mode == "expected":
                gain = sum(scores[idx] for idx, _ in closed_idx)
            else:
                gain = sum(weight(d["criticality"], advisories[e["advisory_id"]]["severity"],
                                  advisories[e["advisory_id"]]["exploited_day"] is not None,
                                  day, e["fix_by"]) for _, e in closed_idx)
            net = gain - new_cost
            key = (net, vtuple(v))
            if best is None or key > best[0]:
                best = (key, v, net)
        if best is None:
            continue
        _, target, net = best
        options.append((-net, deployment_id, package, target))

    options.sort(key=lambda o: (o[0], o[1], o[2]))
    upgrades = []
    for _, deployment_id, package, target in options:
        if len(upgrades) >= slots:
            break
        upgrades.append({"deployment_id": deployment_id, "package": package,
                         "version": target})
    return upgrades


def make_candidate(*, score_mode="expected", horizon=60):
    def select(state, day, slots):
        if score_mode == "reference":
            return reference_plan_upgrades(state, day, slots)
        return _select_smart(state, day, slots, score_mode=score_mode, horizon=horizon)
    return select
