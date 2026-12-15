"""In-process stage-1 service used only for MLTune offline policy experiments.

It mirrors the stage-1 contract closely enough for world_1.World to play quarters and
audit reported state. It is NOT the deliverable and not what MLProof checks.
"""
from __future__ import annotations

from copy import deepcopy
from world_1 import inside, fix_by, version, weight


class LocalService:
    def __init__(self, selector):
        self.selector = selector
        self.reset({})

    def reset(self, body):
        self.reset_body = body
        self.tokens = {}
        self.team_tokens = {}
        self.teams = {}
        for t in body.get("teams", ()):
            self.teams[t["team_id"]] = t["token"]
            self.tokens[t["token"]] = ("team", t["team_id"])
            self.team_tokens[t["team_id"]] = t["token"]
        self.tokens[body.get("feed_token")] = ("feed", None)
        self.tokens[body.get("scanner_token")] = ("scanner", None)
        self.tokens[body.get("ops_token")] = ("ops", None)
        self.deployments = {}
        for d in body.get("deployments", ()):
            self.deployments[d["deployment_id"]] = {
                "deployment_id": d["deployment_id"],
                "team_id": d["team_id"],
                "criticality": d["criticality"],
                "windows": list(d["windows"]),
                "packages": {},
                "last_scan_day": None,
            }
        self.day = 0
        self.releases = {}
        self.advisories = {}
        self.adv_by_pkg = {}
        self.exposures = {d: {} for d in self.deployments}
        self.plans = {}

    def _ok(self, body):
        if "day" in body:
            self.day = max(self.day, body["day"])

    def _recompute(self, deployment_id, day):
        dep = self.deployments[deployment_id]
        current = {}
        for pkg, ver in dep["packages"].items():
            for aid in self.adv_by_pkg.get(pkg, ()):
                adv = self.advisories[aid]
                if inside(ver, adv["ranges"]):
                    old = self.exposures[deployment_id].get(aid)
                    if old is not None:
                        old["version"] = ver
                        current[aid] = old
                    else:
                        current[aid] = {
                            "deployment_id": deployment_id,
                            "advisory_id": aid,
                            "package": pkg,
                            "version": ver,
                            "opened_day": day,
                            "fix_by": fix_by(day, adv["severity"]),
                        }
        self.exposures[deployment_id] = current

    def _dep_row(self, deployment_id):
        dep = self.deployments[deployment_id]
        return {
            "deployment_id": dep["deployment_id"],
            "team_id": dep["team_id"],
            "criticality": dep["criticality"],
            "windows": list(dep["windows"]),
            "packages": [{"package": p, "version": v}
                         for p, v in sorted(dep["packages"].items())],
            "last_scan_day": dep["last_scan_day"],
        }

    def _adv_row(self, adv):
        return {k: adv[k] for k in ("advisory_id", "package", "ranges", "severity",
                                    "likelihood", "published_day", "exploited_day")}

    def _exposure_rows(self):
        rows = []
        for deployment_id in sorted(self.exposures):
            for aid in sorted(self.exposures[deployment_id]):
                e = self.exposures[deployment_id][aid]
                adv = self.advisories[aid]
                rows.append({
                    "deployment_id": deployment_id,
                    "advisory_id": aid,
                    "package": e["package"],
                    "version": e["version"],
                    "opened_day": e["opened_day"],
                    "fix_by": e["fix_by"],
                    "exploited": adv["exploited_day"] is not None,
                    "overdue": self.day > e["fix_by"],
                })
        return rows

    def post(self, path, token, body, key):
        caller = self.tokens.get(token)
        if caller is None:
            return 401, {"error": {"code": "unauthenticated", "message": "bad token"}}
        if path == "/releases":
            pkg, ver = body["package"], body["version"]
            self.releases.setdefault(pkg, set()).add(ver)
            self._ok(body)
            return 201, {"release": {"package": pkg, "version": ver, "day": body["day"]}}
        if path == "/advisories":
            adv = {
                "advisory_id": body["advisory_id"],
                "package": body["package"],
                "ranges": body["ranges"],
                "severity": body["severity"],
                "likelihood": body["likelihood"],
                "published_day": body["day"],
                "exploited_day": None,
            }
            self.advisories[adv["advisory_id"]] = adv
            self.adv_by_pkg.setdefault(adv["package"], []).append(adv["advisory_id"])
            self._ok(body)
            for deployment_id, dep in self.deployments.items():
                if adv["package"] in dep["packages"]:
                    self._recompute(deployment_id, self.day)
            return 201, {"advisory": self._adv_row(adv)}
        if path.startswith("/advisories/") and path.endswith("/exploited"):
            aid = path.split("/")[2]
            adv = self.advisories[aid]
            adv["exploited_day"] = body["day"]
            self._ok(body)
            return 200, {"advisory": self._adv_row(adv)}
        if path.startswith("/deployments/") and path.endswith("/scans"):
            deployment_id = path.split("/")[2]
            dep = self.deployments[deployment_id]
            dep["packages"] = {p["package"]: p["version"] for p in body["packages"]}
            dep["last_scan_day"] = body["day"]
            self._ok(body)
            self._recompute(deployment_id, self.day)
            return 200, {"deployment": self._dep_row(deployment_id)}
        if path.startswith("/deployments/") and path.endswith("/changes"):
            deployment_id = path.split("/")[2]
            dep = self.deployments[deployment_id]
            if "criticality" in body:
                dep["criticality"] = body["criticality"]
            if "windows" in body:
                dep["windows"] = list(body["windows"])
            self._ok(body)
            return 200, {"deployment": self._dep_row(deployment_id)}
        if path == "/tokens":
            new = body["token"]
            if "team_id" in body:
                tid = body["team_id"]
                old = self.team_tokens.get(tid)
                if old in self.tokens:
                    del self.tokens[old]
                self.team_tokens[tid] = new
                self.tokens[new] = ("team", tid)
                self._ok(body)
                return 200, {"token": {"team_id": tid, "day": body["day"]}}
            role = body.get("role") if "role" in body else ("feed" if "feed" in body else "scanner")
            old = getattr(self, f"_{role}_token", None)
            if old in self.tokens:
                del self.tokens[old]
            self.tokens[new] = (role, None)
            setattr(self, f"_{role}_token", new)
            self._ok(body)
            return 200, {"token": {"role": role, "day": body["day"]}}
        if path == "/plans":
            day, slots = body["day"], body["slots"]
            rows = self._exposure_rows()
            for row in rows:
                adv = self.advisories[row["advisory_id"]]
                dep = self.deployments[row["deployment_id"]]
                row["overdue"] = day > row["fix_by"]
                row["weight"] = weight(dep["criticality"], adv["severity"],
                                       adv["exploited_day"], day, row["fix_by"])
            snapshot = {
                "day": day, "slots": slots, "highest_day": max(self.day, day),
                "deployments": list(self.deployments.values()),
                "releases": {p: sorted(vs, key=version) for p, vs in self.releases.items()},
                "advisories": list(self.advisories.values()),
                "open_exposures": rows,
            }
            upgrades = self.selector(deepcopy(snapshot))
            self.plans[day] = upgrades
            self._ok(body)
            return 201, {"plan": {"day": day, "slots": slots, "upgrades": upgrades}}
        return 404, {"error": {"code": "not_found", "message": path}}

    def get(self, path, token, **params):
        caller = self.tokens.get(token)
        if path == "/exposures":
            rows = self._exposure_rows()
            if caller[0] == "team":
                own = {d for d, dep in self.deployments.items() if dep["team_id"] == caller[1]}
                rows = [r for r in rows if r["deployment_id"] in own]
            did = params.get("deployment_id")
            if did is not None:
                rows = [r for r in rows if r["deployment_id"] == did]
            after = params.get("after")
            if after:
                a = after.split("/")
                rows = [r for r in rows
                        if [r["deployment_id"], r["advisory_id"]] > a]
            limit = params.get("limit", 100)
            has_more = len(rows) > limit
            return {"exposures": rows[:limit], "has_more": has_more}
        if path == "/summary":
            rows = self._exposure_rows()
            risk = 0
            for e in rows:
                dep = self.deployments[e["deployment_id"]]
                adv = self.advisories[e["advisory_id"]]
                exploited = adv["exploited_day"] is not None and adv["exploited_day"] <= self.day
                risk += dep["criticality"] * adv["severity"] * (10 if exploited else 1) \
                    * (5 if self.day > e["fix_by"] else 1)
            return {"day": self.day, "open_exposures": len(rows),
                    "overdue": sum(e["overdue"] for e in rows),
                    "exploited_open": sum(e["exploited"] for e in rows), "risk": risk}
        if path.startswith("/deployments/"):
            return {"deployment": self._dep_row(path.split("/")[2])}
        if path.startswith("/advisories/"):
            return {"advisory": self._adv_row(self.advisories[path.split("/")[2]])}
        return {"error": {"code": "not_found", "message": path}}
