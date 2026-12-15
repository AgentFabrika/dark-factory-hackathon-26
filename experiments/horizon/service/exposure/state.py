import copy
import hashlib
import json
import threading

from versions import fix_by_day, in_ranges, parse_version

from .validate import (
    ID_RE,
    is_int,
    is_str,
    require_exact_fields,
    require_object,
    validate_criticality,
    validate_day,
    validate_id,
    validate_name,
    validate_ranges,
    validate_reset_body,
    validate_token_text,
    validate_version,
    validate_windows,
)

EXPORT_FORMAT = "exposure-stage1-export-v1"
_MISSING = object()


def canonical_json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _weight(criticality, severity, exploited_day, day, due):
    value = criticality * severity
    if exploited_day is not None and exploited_day <= day:
        value *= 10
    if day > due:
        value *= 5
    return value


def _built_empty():
    return {
        "initialized": False,
        "reset_body": None,
        "feed_token": None,
        "scanner_token": None,
        "ops_token": None,
        "teams": {},
        "used_tokens": set(),
        "highest_day": 0,
        "deployments": {},
        "releases": {},
        "releases_by_pkg": {},
        "advisories": {},
        "scans": [],
        "changes": [],
        "new_tokens": [],
        "exposures": {},
        "closed_exposures": [],
        "plans": {},
        "idempotency": {},
    }


def validate_import_payload(payload):
    require_exact_fields(
        payload,
        {"reset", "current", "used_tokens", "highest_day", "deployments", "releases",
         "advisories", "scans", "changes", "new_tokens", "exposures",
         "closed_exposures", "plans", "idempotency"},
        label="payload",
    )
    highest = payload["highest_day"]
    if not is_int(highest) or highest < 0:
        raise ValueError("highest_day is invalid")

    if payload["reset"] is None:
        if highest != 0 or payload["used_tokens"] != []:
            raise ValueError("empty export is inconsistent")
        current = payload["current"]
        require_exact_fields(current,
                             {"feed_token", "scanner_token", "ops_token", "teams"},
                             label="current")
        if current["feed_token"] is not None or current["scanner_token"] is not None \
                or current["ops_token"] is not None or current["teams"] != []:
            raise ValueError("empty export is inconsistent")
        for key in ("deployments", "releases", "advisories", "scans", "changes",
                    "new_tokens", "exposures", "closed_exposures", "plans", "idempotency"):
            if payload[key] != []:
                raise ValueError("empty export is inconsistent")
        return _built_empty()

    reset_body = validate_reset_body(payload["reset"])
    reset_team_tokens = {t["team_id"]: t["token"] for t in reset_body["teams"]}
    reset_team_ids = set(reset_team_tokens)
    reset_dep_teams = {d["deployment_id"]: d["team_id"] for d in reset_body["deployments"]}
    reset_dep_ids = set(reset_dep_teams)
    reset_dep_init = {d["deployment_id"]: (d["criticality"], list(d["windows"]))
                      for d in reset_body["deployments"]}

    current = payload["current"]
    require_exact_fields(current,
                         {"feed_token", "scanner_token", "ops_token", "teams"},
                         label="current")
    feed_token = validate_token_text(current["feed_token"], "feed_token")
    scanner_token = validate_token_text(current["scanner_token"], "scanner_token")
    ops_token = validate_token_text(current["ops_token"], "ops_token")
    teams = {}
    if not isinstance(current["teams"], list):
        raise ValueError("current teams must be a list")
    for item in current["teams"]:
        require_exact_fields(item, {"team_id", "token"}, label="current team")
        tid = validate_id(item["team_id"], "team_id")
        tok = validate_token_text(item["token"], "team token")
        if tid in teams:
            raise ValueError("duplicate current team")
        teams[tid] = tok
    if set(teams) != reset_team_ids:
        raise ValueError("team set does not match reset")
    current_tokens = [feed_token, scanner_token, ops_token, *teams.values()]
    if len(set(current_tokens)) != len(current_tokens):
        raise ValueError("current tokens are not unique")

    used_in = payload["used_tokens"]
    if not isinstance(used_in, list):
        raise ValueError("used_tokens must be a list")
    used_tokens = set()
    for tok in used_in:
        validate_token_text(tok, "used token")
        if tok in used_tokens:
            raise ValueError("duplicate used token")
        used_tokens.add(tok)

    releases_rows = payload["releases"]
    if not isinstance(releases_rows, list):
        raise ValueError("releases must be a list")
    releases = {}
    release_pairs = set()
    for row in releases_rows:
        require_exact_fields(row, {"package", "version", "day"}, label="release")
        pkg = validate_name(row["package"])
        ver = validate_version(row["version"])
        day = validate_day(row["day"])
        if day > highest:
            raise ValueError("release day exceeds highest day")
        pair = (pkg, ver)
        if pair in release_pairs:
            raise ValueError("duplicate release")
        release_pairs.add(pair)
        releases.setdefault(pkg, {})[ver] = day
    releases_by_pkg = {
        pkg: sorted(vers.keys(), key=parse_version) for pkg, vers in releases.items()
    }

    advisories_rows = payload["advisories"]
    if not isinstance(advisories_rows, list):
        raise ValueError("advisories must be a list")
    advisories = {}
    for row in advisories_rows:
        require_exact_fields(row, {"advisory_id", "package", "ranges", "severity",
                                   "likelihood", "published_day", "exploited_day"},
                             label="advisory")
        aid = validate_id(row["advisory_id"], "advisory_id")
        pkg = validate_name(row["package"])
        ranges = validate_ranges(row["ranges"])
        sev = row["severity"]
        lik = row["likelihood"]
        if not is_int(sev) or not 0 <= sev <= 100:
            raise ValueError("severity is invalid")
        if not is_int(lik) or not 0 <= lik <= 1000:
            raise ValueError("likelihood is invalid")
        pub = validate_day(row["published_day"], "published_day")
        if pub > highest:
            raise ValueError("published_day exceeds highest day")
        exp = row["exploited_day"]
        if exp is not None:
            validate_day(exp, "exploited_day")
            if exp > highest or exp < pub:
                raise ValueError("exploited_day is invalid")
        if aid in advisories:
            raise ValueError("duplicate advisory")
        advisories[aid] = {"advisory_id": aid, "package": pkg, "ranges": ranges,
                           "severity": sev, "likelihood": lik,
                           "published_day": pub, "exploited_day": exp}

    dep_rows = payload["deployments"]
    if not isinstance(dep_rows, list):
        raise ValueError("deployments must be a list")
    deployments = {}
    for row in dep_rows:
        require_exact_fields(row, {"deployment_id", "team_id", "criticality", "windows",
                                   "packages", "last_scan_day"}, label="deployment")
        did = validate_id(row["deployment_id"], "deployment_id")
        if did not in reset_dep_teams:
            raise ValueError("unknown deployment in payload")
        team_id = row["team_id"]
        if not is_str(team_id) or team_id != reset_dep_teams[did]:
            raise ValueError("deployment team mismatch")
        crit = validate_criticality(row["criticality"])
        windows = validate_windows(row["windows"])
        if not isinstance(row["packages"], list):
            raise ValueError("packages must be a list")
        packages = {}
        for entry in row["packages"]:
            require_exact_fields(entry, {"package", "version"}, label="package entry")
            p = validate_name(entry["package"])
            v = validate_version(entry["version"])
            if p in packages:
                raise ValueError("duplicate package")
            if v not in releases.get(p, {}):
                raise ValueError("package version is not released")
            packages[p] = v
        lsd = row["last_scan_day"]
        if lsd is None:
            if packages:
                raise ValueError("packages without a scan")
        else:
            validate_day(lsd, "last_scan_day")
            if lsd > highest:
                raise ValueError("last_scan_day exceeds highest day")
        if did in deployments:
            raise ValueError("duplicate deployment")
        deployments[did] = {"deployment_id": did, "team_id": team_id,
                            "criticality": crit, "windows": windows,
                            "packages": packages, "last_scan_day": lsd}
    if set(deployments) != reset_dep_ids:
        raise ValueError("deployment set does not match reset")

    scans_rows = payload["scans"]
    if not isinstance(scans_rows, list):
        raise ValueError("scans must be a list")
    scans = []
    scan_by_dep = {}
    for row in scans_rows:
        require_exact_fields(row, {"deployment_id", "day", "packages"}, label="scan")
        did = row["deployment_id"]
        if not is_str(did) or did not in deployments:
            raise ValueError("scan deployment is unknown")
        day = validate_day(row["day"])
        if day > highest:
            raise ValueError("scan day exceeds highest day")
        if not isinstance(row["packages"], list):
            raise ValueError("scan packages must be a list")
        packages = []
        seen = set()
        pkg_map = {}
        for entry in row["packages"]:
            require_exact_fields(entry, {"package", "version"}, label="scan package")
            p = validate_name(entry["package"])
            v = validate_version(entry["version"])
            if p in seen:
                raise ValueError("duplicate package in scan")
            if v not in releases.get(p, {}):
                raise ValueError("scan package version is not released")
            seen.add(p)
            pkg_map[p] = v
            packages.append({"package": p, "version": v})
        scans.append({"deployment_id": did, "day": day, "packages": packages})
        scan_by_dep.setdefault(did, []).append((day, pkg_map))
    for did, dep in deployments.items():
        history = scan_by_dep.get(did)
        if not history:
            if dep["last_scan_day"] is not None or dep["packages"]:
                raise ValueError("deployment scan state is inconsistent")
        else:
            last_day, last_packages = history[-1]
            if dep["last_scan_day"] != last_day or dep["packages"] != last_packages:
                raise ValueError("deployment scan state is inconsistent")

    changes_rows = payload["changes"]
    if not isinstance(changes_rows, list):
        raise ValueError("changes must be a list")
    changes = []
    sim_crit = {d: reset_dep_init[d][0] for d in reset_dep_ids}
    sim_windows = {d: list(reset_dep_init[d][1]) for d in reset_dep_ids}
    for row in changes_rows:
        require_object(row, "change")
        if not set(row) <= {"deployment_id", "day", "criticality", "windows"}:
            raise ValueError("change has an unnamed field")
        if "deployment_id" not in row or "day" not in row:
            raise ValueError("change is missing a field")
        if "criticality" not in row and "windows" not in row:
            raise ValueError("change has no change")
        did = row["deployment_id"]
        if not is_str(did) or did not in deployments:
            raise ValueError("change deployment is unknown")
        day = validate_day(row["day"])
        if day > highest:
            raise ValueError("change day exceeds highest day")
        entry = {"deployment_id": did, "day": day}
        if "criticality" in row:
            entry["criticality"] = validate_criticality(row["criticality"])
            sim_crit[did] = entry["criticality"]
        if "windows" in row:
            entry["windows"] = validate_windows(row["windows"])
            sim_windows[did] = list(entry["windows"])
        changes.append(entry)
    for did, dep in deployments.items():
        if dep["criticality"] != sim_crit[did] or dep["windows"] != sim_windows[did]:
            raise ValueError("deployment settings are inconsistent")

    reset_all_tokens = [reset_body["feed_token"], reset_body["scanner_token"],
                        reset_body["ops_token"], *reset_team_tokens.values()]
    new_rows = payload["new_tokens"]
    if not isinstance(new_rows, list):
        raise ValueError("new_tokens must be a list")
    new_tokens = []
    sim_roles = {"feed": reset_body["feed_token"],
                 "scanner": reset_body["scanner_token"],
                 "ops": reset_body["ops_token"]}
    sim_teams = dict(reset_team_tokens)
    sim_used = set(reset_all_tokens)
    for row in new_rows:
        require_object(row, "new token")
        keys = set(row)
        if keys == {"role", "token", "day"}:
            role = row["role"]
            if role not in ("feed", "scanner"):
                raise ValueError("new token role is invalid")
            entry = {"role": role, "token": validate_token_text(row["token"]),
                     "day": validate_day(row["day"])}
            if entry["day"] > highest:
                raise ValueError("new token day exceeds highest day")
            sim_roles[role] = entry["token"]
        elif keys == {"team_id", "token", "day"}:
            tid = validate_id(row["team_id"], "team_id")
            if tid not in reset_team_ids:
                raise ValueError("new token team is unknown")
            entry = {"team_id": tid, "token": validate_token_text(row["token"]),
                     "day": validate_day(row["day"])}
            if entry["day"] > highest:
                raise ValueError("new token day exceeds highest day")
            sim_teams[tid] = entry["token"]
        else:
            raise ValueError("new token row is invalid")
        if entry["token"] in sim_used:
            raise ValueError("new token was already used")
        sim_used.add(entry["token"])
        new_tokens.append(entry)
    if sim_roles["feed"] != feed_token or sim_roles["scanner"] != scanner_token \
            or sim_roles["ops"] != ops_token or sim_teams != teams:
        raise ValueError("current tokens do not match token history")
    if sim_used != used_tokens:
        raise ValueError("used_tokens does not match token history")

    exp_rows = payload["exposures"]
    if not isinstance(exp_rows, list):
        raise ValueError("exposures must be a list")
    exposures = {}
    for row in exp_rows:
        require_exact_fields(row, {"deployment_id", "advisory_id", "package",
                                   "version", "opened_day", "fix_by"}, label="exposure")
        did = row["deployment_id"]
        aid = row["advisory_id"]
        if not is_str(did) or did not in deployments:
            raise ValueError("exposure deployment is unknown")
        if not is_str(aid) or aid not in advisories:
            raise ValueError("exposure advisory is unknown")
        pkg = validate_name(row["package"])
        ver = validate_version(row["version"])
        adv = advisories[aid]
        dep = deployments[did]
        if adv["package"] != pkg or dep["packages"].get(pkg) != ver \
                or not in_ranges(ver, adv["ranges"]):
            raise ValueError("open exposure does not hold")
        opened = validate_day(row["opened_day"], "opened_day")
        if opened > highest:
            raise ValueError("opened_day exceeds highest day")
        due = row["fix_by"]
        if not is_int(due) or due != fix_by_day(opened, adv["severity"]):
            raise ValueError("fix_by is invalid")
        if (did, aid) in exposures:
            raise ValueError("duplicate exposure")
        exposures[(did, aid)] = {"deployment_id": did, "advisory_id": aid,
                                 "package": pkg, "version": ver,
                                 "opened_day": opened, "fix_by": due}

    closed_rows = payload["closed_exposures"]
    if not isinstance(closed_rows, list):
        raise ValueError("closed_exposures must be a list")
    closed_exposures = []
    for row in closed_rows:
        require_exact_fields(row, {"deployment_id", "advisory_id", "package",
                                   "version", "opened_day", "fix_by", "closed_day"},
                             label="closed exposure")
        did = row["deployment_id"]
        aid = row["advisory_id"]
        if not is_str(did) or did not in deployments:
            raise ValueError("closed exposure deployment is unknown")
        if not is_str(aid) or aid not in advisories:
            raise ValueError("closed exposure advisory is unknown")
        pkg = validate_name(row["package"])
        ver = validate_version(row["version"])
        adv = advisories[aid]
        if adv["package"] != pkg:
            raise ValueError("closed exposure package mismatch")
        opened = validate_day(row["opened_day"], "opened_day")
        closed_day = validate_day(row["closed_day"], "closed_day")
        if opened > closed_day or closed_day > highest:
            raise ValueError("closed exposure days are invalid")
        due = row["fix_by"]
        if not is_int(due) or due != fix_by_day(opened, adv["severity"]):
            raise ValueError("closed exposure fix_by is invalid")
        closed_exposures.append({"deployment_id": did, "advisory_id": aid,
                                 "package": pkg, "version": ver,
                                 "opened_day": opened, "fix_by": due,
                                 "closed_day": closed_day})

    plan_rows = payload["plans"]
    if not isinstance(plan_rows, list):
        raise ValueError("plans must be a list")
    plans = {}
    for row in plan_rows:
        require_exact_fields(row, {"day", "slots", "upgrades"}, label="plan")
        day = validate_day(row["day"])
        if day > highest:
            raise ValueError("plan day exceeds highest day")
        if day in plans:
            raise ValueError("duplicate plan day")
        slots = row["slots"]
        if not is_int(slots) or not 0 <= slots <= 1000:
            raise ValueError("plan slots are invalid")
        if not isinstance(row["upgrades"], list):
            raise ValueError("plan upgrades must be a list")
        upgrades = []
        seen = set()
        for item in row["upgrades"]:
            require_exact_fields(item, {"deployment_id", "package", "version"},
                                 label="upgrade")
            did = item["deployment_id"]
            if not is_str(did) or did not in deployments:
                raise ValueError("upgrade deployment is unknown")
            pkg = validate_name(item["package"])
            ver = validate_version(item["version"])
            if ver not in releases.get(pkg, {}):
                raise ValueError("upgrade version is not released")
            if (did, pkg) in seen:
                raise ValueError("duplicate upgrade")
            seen.add((did, pkg))
            upgrades.append({"deployment_id": did, "package": pkg, "version": ver})
        if len(upgrades) > slots:
            raise ValueError("plan exceeds slots")
        plans[day] = {"day": day, "slots": slots, "upgrades": upgrades}

    idem_rows = payload["idempotency"]
    if not isinstance(idem_rows, list):
        raise ValueError("idempotency must be a list")
    idempotency = {}
    for row in idem_rows:
        require_exact_fields(row, {"caller", "key", "path", "body", "status", "response"},
                             label="idempotency record")
        caller = row["caller"]
        if not is_str(caller):
            raise ValueError("idempotency caller is invalid")
        if caller not in ("feed", "scanner", "ops"):
            if not caller.startswith("team:") or caller[5:] not in teams:
                raise ValueError("idempotency caller is invalid")
        key = row["key"]
        if not is_str(key) or not 1 <= len(key) <= 200:
            raise ValueError("idempotency key is invalid")
        path = row["path"]
        if not is_str(path) or not path.startswith("/"):
            raise ValueError("idempotency path is invalid")
        body = row["body"]
        if not is_str(body):
            raise ValueError("idempotency body is invalid")
        status = row["status"]
        if not is_int(status) or not 100 <= status <= 599:
            raise ValueError("idempotency status is invalid")
        response = row["response"]
        if not isinstance(response, dict):
            raise ValueError("idempotency response is invalid")
        if (caller, key) in idempotency:
            raise ValueError("duplicate idempotency record")
        idempotency[(caller, key)] = {"path": path, "body": body, "status": status,
                                      "response": copy.deepcopy(response)}

    return {
        "initialized": True,
        "reset_body": reset_body,
        "feed_token": feed_token,
        "scanner_token": scanner_token,
        "ops_token": ops_token,
        "teams": teams,
        "used_tokens": used_tokens,
        "highest_day": highest,
        "deployments": deployments,
        "releases": releases,
        "releases_by_pkg": releases_by_pkg,
        "advisories": advisories,
        "scans": scans,
        "changes": changes,
        "new_tokens": new_tokens,
        "exposures": exposures,
        "closed_exposures": closed_exposures,
        "plans": plans,
        "idempotency": idempotency,
    }


class ExposureState:
    def __init__(self, storage):
        self.storage = storage
        self.lock = threading.RLock()
        self._install(_built_empty())
        self._replay()

    def _install(self, built):
        self.initialized = built["initialized"]
        self.reset_body = built["reset_body"]
        self.feed_token = built["feed_token"]
        self.scanner_token = built["scanner_token"]
        self.ops_token = built["ops_token"]
        self.teams = built["teams"]
        self.used_tokens = built["used_tokens"]
        self.highest_day = built["highest_day"]
        self.deployments = built["deployments"]
        self.releases = built["releases"]
        self.releases_by_pkg = built["releases_by_pkg"]
        self.advisories = built["advisories"]
        self.scans = built["scans"]
        self.changes = built["changes"]
        self.new_tokens = built["new_tokens"]
        self.exposures = built["exposures"]
        self.closed_exposures = built["closed_exposures"]
        self.plans = built["plans"]
        self.idempotency = built["idempotency"]
        self._rebuild_token_map()

    def _rebuild_token_map(self):
        mapping = {}
        if self.feed_token is not None:
            mapping[self.feed_token] = ("role", "feed")
            mapping[self.scanner_token] = ("role", "scanner")
            mapping[self.ops_token] = ("role", "ops")
        for team_id, token in self.teams.items():
            mapping[token] = ("team", team_id)
        self.token_map = mapping

    def authenticate(self, token):
        return self.token_map.get(token)

    @staticmethod
    def caller_id(caller):
        if caller[0] == "role":
            return caller[1]
        return "team:" + caller[1]

    def _replay(self):
        for event in self.storage.load_events():
            kind = event.get("t")
            if kind == "reset":
                self._apply_reset(event["body"])
            elif kind == "import":
                self._install(validate_import_payload(event["payload"]))
            elif kind == "outcome":
                if event.get("action") is not None:
                    self._apply_action(event["action"])
                if event.get("idem") is not None:
                    self._put_idem(event["idem"])
            else:
                raise RuntimeError("corrupt event log")

    def _apply_reset(self, reset_body):
        built = _built_empty()
        built["initialized"] = True
        built["reset_body"] = copy.deepcopy(reset_body)
        built["feed_token"] = reset_body["feed_token"]
        built["scanner_token"] = reset_body["scanner_token"]
        built["ops_token"] = reset_body["ops_token"]
        built["teams"] = {t["team_id"]: t["token"] for t in reset_body["teams"]}
        tokens = [reset_body["feed_token"], reset_body["scanner_token"],
                  reset_body["ops_token"], *built["teams"].values()]
        built["used_tokens"] = set(tokens)
        built["deployments"] = {
            d["deployment_id"]: {
                "deployment_id": d["deployment_id"],
                "team_id": d["team_id"],
                "criticality": d["criticality"],
                "windows": list(d["windows"]),
                "packages": {},
                "last_scan_day": None,
            }
            for d in reset_body["deployments"]
        }
        self._install(built)

    def request_reset(self, normalized_body):
        self.storage.replace({"t": "reset", "body": normalized_body})
        self._apply_reset(normalized_body)

    def _insert_release_version(self, package, version):
        versions = self.releases_by_pkg.setdefault(package, [])
        key = parse_version(version)
        lo, hi = 0, len(versions)
        while lo < hi:
            mid = (lo + hi) // 2
            if parse_version(versions[mid]) < key:
                lo = mid + 1
            else:
                hi = mid
        versions.insert(lo, version)

    def _touch(self, day):
        if day > self.highest_day:
            self.highest_day = day

    def _apply_action(self, action):
        kind = action["t"]
        if kind == "release":
            package = action["package"]
            version = action["version"]
            day = action["day"]
            self.releases.setdefault(package, {})[version] = day
            self._insert_release_version(package, version)
            self._touch(day)
        elif kind == "advisory":
            day = action["day"]
            advisory = {
                "advisory_id": action["advisory_id"],
                "package": action["package"],
                "ranges": copy.deepcopy(action["ranges"]),
                "severity": action["severity"],
                "likelihood": action["likelihood"],
                "published_day": day,
                "exploited_day": None,
            }
            aid = advisory["advisory_id"]
            self.advisories[aid] = advisory
            for did, dep in self.deployments.items():
                running = dep["packages"].get(advisory["package"])
                if running is not None and in_ranges(running, advisory["ranges"]):
                    key = (did, aid)
                    if key not in self.exposures:
                        self.exposures[key] = {
                            "deployment_id": did,
                            "advisory_id": aid,
                            "package": advisory["package"],
                            "version": running,
                            "opened_day": day,
                            "fix_by": fix_by_day(day, advisory["severity"]),
                        }
            self._touch(day)
        elif kind == "exploited":
            day = action["day"]
            self.advisories[action["advisory_id"]]["exploited_day"] = day
            self._touch(day)
        elif kind == "scan":
            did = action["deployment_id"]
            day = action["day"]
            dep = self.deployments[did]
            packages = {}
            for entry in action["packages"]:
                packages[entry["package"]] = entry["version"]
            dep["packages"] = packages
            dep["last_scan_day"] = day
            for key in [k for k in self.exposures if k[0] == did]:
                exp = self.exposures[key]
                aid = key[1]
                adv = self.advisories[aid]
                running = packages.get(exp["package"])
                if running is not None and in_ranges(running, adv["ranges"]):
                    exp["version"] = running
                else:
                    closed = dict(exp)
                    closed["closed_day"] = day
                    self.closed_exposures.append(closed)
                    del self.exposures[key]
            for aid, adv in self.advisories.items():
                package = adv["package"]
                running = packages.get(package)
                key = (did, aid)
                if running is not None and key not in self.exposures \
                        and in_ranges(running, adv["ranges"]):
                    self.exposures[key] = {
                        "deployment_id": did,
                        "advisory_id": aid,
                        "package": package,
                        "version": running,
                        "opened_day": day,
                        "fix_by": fix_by_day(day, adv["severity"]),
                    }
            self.scans.append({"deployment_id": did, "day": day,
                               "packages": copy.deepcopy(action["packages"])})
            self._touch(day)
        elif kind == "change":
            did = action["deployment_id"]
            day = action["day"]
            dep = self.deployments[did]
            entry = {"deployment_id": did, "day": day}
            if "criticality" in action:
                dep["criticality"] = action["criticality"]
                entry["criticality"] = action["criticality"]
            if "windows" in action:
                dep["windows"] = list(action["windows"])
                entry["windows"] = list(action["windows"])
            self.changes.append(entry)
            self._touch(day)
        elif kind == "token":
            day = action["day"]
            token = action["token"]
            if "role" in action:
                role = action["role"]
                if role == "feed":
                    self.feed_token = token
                else:
                    self.scanner_token = token
                self.new_tokens.append({"role": role, "token": token, "day": day})
            else:
                tid = action["team_id"]
                self.teams[tid] = token
                self.new_tokens.append({"team_id": tid, "token": token, "day": day})
            self.used_tokens.add(token)
            self._rebuild_token_map()
            self._touch(day)
        elif kind == "plan":
            day = action["day"]
            self.plans[day] = {
                "day": day,
                "slots": action["slots"],
                "upgrades": copy.deepcopy(action["upgrades"]),
            }
            self._touch(day)
        else:
            raise RuntimeError("unknown action")

    def _put_idem(self, record):
        self.idempotency[(record["caller"], record["key"])] = {
            "path": record["path"],
            "body": record["body"],
            "status": record["status"],
            "response": copy.deepcopy(record["response"]),
        }

    def lookup_idem(self, caller, key):
        cid = self.caller_id(caller)
        return self.idempotency.get((cid, key))

    def commit_outcome(self, action, idem_record):
        event = {"t": "outcome", "action": action, "idem": idem_record}
        self.storage.append(event)
        if action is not None:
            self._apply_action(action)
        if idem_record is not None:
            self._put_idem(idem_record)

    def make_idem(self, caller, key, path, body_canonical, status, response):
        return {
            "caller": self.caller_id(caller),
            "key": key,
            "path": path,
            "body": body_canonical,
            "status": status,
            "response": response,
        }

    def deployment_view(self, deployment_id, criticality=None, windows=None,
                        packages=None, last_scan_day=_MISSING):
        dep = self.deployments[deployment_id]
        crit = dep["criticality"] if criticality is None else criticality
        wins = list(dep["windows"]) if windows is None else list(windows)
        pkgs = dep["packages"] if packages is None else packages
        lsd = dep["last_scan_day"] if last_scan_day is _MISSING else last_scan_day
        return {
            "deployment_id": dep["deployment_id"],
            "team_id": dep["team_id"],
            "criticality": crit,
            "windows": wins,
            "packages": [{"package": p, "version": pkgs[p]} for p in sorted(pkgs)],
            "last_scan_day": lsd,
        }

    def advisory_view(self, advisory_id):
        adv = self.advisories[advisory_id]
        return {
            "advisory_id": adv["advisory_id"],
            "package": adv["package"],
            "ranges": copy.deepcopy(adv["ranges"]),
            "severity": adv["severity"],
            "likelihood": adv["likelihood"],
            "published_day": adv["published_day"],
            "exploited_day": adv["exploited_day"],
        }

    def exposures_page(self, caller, deployment_id_filter, limit, after):
        rows = []
        for (did, aid) in sorted(self.exposures):
            exp = self.exposures[(did, aid)]
            dep = self.deployments[did]
            adv = self.advisories[aid]
            rows.append({
                "deployment_id": did,
                "advisory_id": aid,
                "package": exp["package"],
                "version": exp["version"],
                "opened_day": exp["opened_day"],
                "fix_by": exp["fix_by"],
                "exploited": adv["exploited_day"] is not None,
                "overdue": self.highest_day > exp["fix_by"],
            })
        if caller[0] == "team":
            team_id = caller[1]
            rows = [r for r in rows if self.deployments[r["deployment_id"]]["team_id"] == team_id]
        if deployment_id_filter is not None:
            rows = [r for r in rows if r["deployment_id"] == deployment_id_filter]
        if after is not None:
            rows = [r for r in rows if (r["deployment_id"], r["advisory_id"]) > after]
        has_more = len(rows) > limit
        return {"exposures": rows[:limit], "has_more": has_more}

    def summary(self):
        day = self.highest_day
        open_count = 0
        overdue = 0
        exploited_open = 0
        risk = 0
        for (did, aid), exp in self.exposures.items():
            dep = self.deployments[did]
            adv = self.advisories[aid]
            open_count += 1
            if day > exp["fix_by"]:
                overdue += 1
            if adv["exploited_day"] is not None:
                exploited_open += 1
            risk += _weight(dep["criticality"], adv["severity"], adv["exploited_day"],
                            day, exp["fix_by"])
        return {"day": day, "open_exposures": open_count, "overdue": overdue,
                "exploited_open": exploited_open, "risk": risk}

    def build_snapshot(self, day, slots):
        releases = {pkg: list(versions) for pkg, versions in self.releases_by_pkg.items()}
        advisories = [self.advisory_view(aid) for aid in sorted(self.advisories)]
        deployments = []
        for did in sorted(self.deployments):
            dep = self.deployments[did]
            deployments.append({
                "deployment_id": did,
                "team_id": dep["team_id"],
                "criticality": dep["criticality"],
                "windows": list(dep["windows"]),
                "packages": {p: dep["packages"][p] for p in sorted(dep["packages"])},
                "last_scan_day": dep["last_scan_day"],
            })
        open_exposures = []
        for (did, aid) in sorted(self.exposures):
            exp = self.exposures[(did, aid)]
            adv = self.advisories[aid]
            dep = self.deployments[did]
            open_exposures.append({
                "deployment_id": did,
                "advisory_id": aid,
                "package": exp["package"],
                "version": exp["version"],
                "opened_day": exp["opened_day"],
                "fix_by": exp["fix_by"],
                "exploited": adv["exploited_day"] is not None,
                "weight": _weight(dep["criticality"], adv["severity"],
                                  adv["exploited_day"], day, exp["fix_by"]),
            })
        return {"day": day, "slots": slots, "highest_day": self.highest_day,
                "releases": releases, "advisories": advisories,
                "deployments": deployments, "open_exposures": open_exposures}

    @staticmethod
    def normalize_upgrades(snapshot, upgrades):
        if not isinstance(upgrades, list):
            return None
        slots = snapshot["slots"]
        day = snapshot["day"]
        if len(upgrades) > slots:
            return None
        deps = {d["deployment_id"]: d for d in snapshot["deployments"]}
        advs = {a["advisory_id"]: a for a in snapshot["advisories"]}
        releases = snapshot["releases"]
        seen = set()
        out = []
        for item in upgrades:
            if not isinstance(item, dict):
                return None
            if set(item) != {"deployment_id", "package", "version"}:
                return None
            did = item["deployment_id"]
            pkg = item["package"]
            ver = item["version"]
            if not all(is_str(x) for x in (did, pkg, ver)):
                return None
            if did not in deps or (did, pkg) in seen:
                return None
            dep = deps[did]
            if day % 7 not in dep["windows"]:
                return None
            current = dep["packages"].get(pkg)
            if current is None:
                return None
            if ver not in releases.get(pkg, ()):
                return None
            try:
                if parse_version(ver) <= parse_version(current):
                    return None
            except ValueError:
                return None
            seen.add((did, pkg))
            out.append({"deployment_id": did, "package": pkg, "version": ver})
        if len(out) < slots:
            for exp in snapshot["open_exposures"]:
                did = exp["deployment_id"]
                aid = exp["advisory_id"]
                pkg = exp["package"]
                dep = deps.get(did)
                if dep is None or day % 7 not in dep["windows"]:
                    continue
                if (did, pkg) in seen:
                    continue
                current = dep["packages"].get(pkg)
                if current is None:
                    continue
                adv = advs.get(aid)
                if adv is None:
                    continue
                for ver in releases.get(pkg, ()):
                    try:
                        newer = parse_version(ver) > parse_version(current)
                    except ValueError:
                        continue
                    if newer and not in_ranges(ver, adv["ranges"]):
                        return None
        return out

    def select_upgrades(self, day, slots):
        import importlib
        planning = importlib.import_module("planning")
        snapshot = self.build_snapshot(day, slots)
        candidate = None
        try:
            candidate = planning.plan_day(snapshot)
        except Exception:
            candidate = None
        normalized = self.normalize_upgrades(snapshot, candidate)
        if normalized is None:
            baseline = planning.plan_starting(snapshot)
            normalized = self.normalize_upgrades(snapshot, baseline)
            if normalized is None:
                raise RuntimeError("starting policy returned an invalid plan")
        return normalized

    def _export_payload(self):
        teams = [{"team_id": tid, "token": self.teams[tid]} for tid in sorted(self.teams)]
        deployments = []
        for did in sorted(self.deployments):
            dep = self.deployments[did]
            deployments.append({
                "deployment_id": did,
                "team_id": dep["team_id"],
                "criticality": dep["criticality"],
                "windows": list(dep["windows"]),
                "packages": [{"package": p, "version": dep["packages"][p]}
                             for p in sorted(dep["packages"])],
                "last_scan_day": dep["last_scan_day"],
            })
        releases = []
        for pkg in sorted(self.releases):
            for ver in sorted(self.releases[pkg], key=parse_version):
                releases.append({"package": pkg, "version": ver,
                                 "day": self.releases[pkg][ver]})
        advisories = [self.advisory_view(aid) for aid in sorted(self.advisories)]
        exposures = []
        for (did, aid) in sorted(self.exposures):
            exp = self.exposures[(did, aid)]
            exposures.append({"deployment_id": did, "advisory_id": aid,
                              "package": exp["package"], "version": exp["version"],
                              "opened_day": exp["opened_day"], "fix_by": exp["fix_by"]})
        plans = []
        for day in sorted(self.plans):
            plan = self.plans[day]
            plans.append({"day": plan["day"], "slots": plan["slots"],
                          "upgrades": copy.deepcopy(plan["upgrades"])})
        idem = []
        for (cid, key) in sorted(self.idempotency):
            rec = self.idempotency[(cid, key)]
            idem.append({"caller": cid, "key": key, "path": rec["path"],
                         "body": rec["body"], "status": rec["status"],
                         "response": copy.deepcopy(rec["response"])})
        return {
            "reset": copy.deepcopy(self.reset_body),
            "current": {
                "feed_token": self.feed_token,
                "scanner_token": self.scanner_token,
                "ops_token": self.ops_token,
                "teams": teams,
            },
            "used_tokens": sorted(self.used_tokens),
            "highest_day": self.highest_day,
            "deployments": deployments,
            "releases": releases,
            "advisories": advisories,
            "scans": copy.deepcopy(self.scans),
            "changes": copy.deepcopy(self.changes),
            "new_tokens": copy.deepcopy(self.new_tokens),
            "exposures": exposures,
            "closed_exposures": copy.deepcopy(self.closed_exposures),
            "plans": plans,
            "idempotency": idem,
        }

    def export_doc(self):
        payload = self._export_payload()
        canonical = canonical_json(payload)
        return {"format": EXPORT_FORMAT, "payload": payload, "sha256": _sha256(canonical)}

    def export_bytes(self):
        payload = self._export_payload()
        payload_json = canonical_json(payload)
        checksum = _sha256(payload_json)
        wrapper = ('{"format":' + json.dumps(EXPORT_FORMAT, ensure_ascii=True)
                   + ',"payload":' + payload_json + ',"sha256":'
                   + json.dumps(checksum, ensure_ascii=True) + "}")
        return wrapper.encode("utf-8")

    def import_doc(self, doc):
        require_exact_fields(doc, {"format", "payload", "sha256"}, label="export document")
        if doc["format"] != EXPORT_FORMAT:
            raise ValueError("unknown export format")
        checksum = doc["sha256"]
        if not is_str(checksum) or len(checksum) != 64:
            raise ValueError("invalid checksum")
        payload = doc["payload"]
        if not isinstance(payload, dict):
            raise ValueError("payload must be an object")
        if _sha256(canonical_json(payload)) != checksum:
            raise ValueError("checksum mismatch")
        built = validate_import_payload(payload)
        self.storage.replace({"t": "import", "payload": payload})
        self._install(built)
