"""HTTP request handling and domain behaviour for Exposure stage 4."""
from __future__ import annotations

import json
import re
import threading
from bisect import bisect_right
from urllib.parse import parse_qs, urlsplit

from . import versions
from .dashboard import DASHBOARD_HTML
from .store import (ID_RE, PACKAGE_RE, Store, canonical_json, canonical_nested_packages,
                    entries_to_nested, fix_by_day, packages_to_entries, response_json)


class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _is_int(value):
    return type(value) is int


def _is_str(value):
    return type(value) is str


def _exact(obj, keys):
    return type(obj) is dict and set(obj.keys()) == set(keys)


def _optional_exact(obj, required, optional):
    if type(obj) is not dict:
        return False
    keys = set(obj.keys())
    return set(required) <= keys <= set(required) | set(optional)


def _valid_package(value):
    return _is_str(value) and PACKAGE_RE.fullmatch(value) is not None


def _valid_id(value):
    return _is_str(value) and ID_RE.fullmatch(value) is not None


def _valid_ecosystem(value):
    return _is_str(value) and value in versions.ECOSYSTEM_SET


def _valid_version(ecosystem, value):
    return versions.is_version(ecosystem, value)


def _valid_windows(value):
    if type(value) is not list or not value:
        return False
    seen = set()
    for item in value:
        if not _is_int(item) or item < 0 or item > 6 or item in seen:
            return False
        seen.add(item)
    return True


def _valid_ranges(ecosystem, value):
    if type(value) is not list or not (1 <= len(value) <= 10):
        return False
    for rng in value:
        if not _exact(rng, ("introduced", "fixed")):
            return False
        introduced, fixed = rng["introduced"], rng["fixed"]
        if introduced is not None and not _valid_version(ecosystem, introduced):
            return False
        if fixed is not None and not _valid_version(ecosystem, fixed):
            return False
        if introduced is not None and fixed is not None:
            if versions.parse_version(ecosystem, introduced) >= \
                    versions.parse_version(ecosystem, fixed):
                return False
    return True


def _clean_ranges(value):
    return [{"introduced": rng["introduced"], "fixed": rng["fixed"]} for rng in value]


def _clean_requires(ecosystem, requires, own_package):
    if requires is None:
        raise ApiError(422, "validation_failed", "requires must be a list")
    if type(requires) is not list or len(requires) > 10:
        raise ApiError(422, "validation_failed", "bad requires")
    seen = set()
    result = []
    for req in requires:
        if not _exact(req, ("package", "range")):
            raise ApiError(422, "validation_failed", "bad requirement")
        package = req["package"]
        if not _valid_package(package) or package == own_package or package in seen:
            raise ApiError(422, "validation_failed", "bad requirement package")
        seen.add(package)
        rng = req["range"]
        if not _exact(rng, ("introduced", "fixed")):
            raise ApiError(422, "validation_failed", "bad requirement range")
        introduced, fixed = rng["introduced"], rng["fixed"]
        if introduced is not None and not _valid_version(ecosystem, introduced):
            raise ApiError(422, "validation_failed", "bad requirement range version")
        if fixed is not None and not _valid_version(ecosystem, fixed):
            raise ApiError(422, "validation_failed", "bad requirement range version")
        if introduced is not None and fixed is not None:
            if versions.parse_version(ecosystem, introduced) >= \
                    versions.parse_version(ecosystem, fixed):
                raise ApiError(422, "validation_failed", "bad requirement range order")
        result.append({"package": package,
                       "range": {"introduced": introduced, "fixed": fixed}})
    return result


class _PlanData:
    def __init__(self, snapshot, day, slots):
        self.day = day
        self.slots = slots
        self.day_mod = day % 7
        frozen = set(snapshot.get("frozen_deployments", ()) or ())
        self.deps = {}
        for dep in snapshot.get("deployments", ()) or ():
            dep_id = dep["deployment_id"]
            packages = {}
            for eco, entries in (dep.get("packages", {}) or {}).items():
                for pkg, ver in (entries or {}).items():
                    packages[(eco, pkg)] = ver
            windows = dep.get("windows", ()) or ()
            self.deps[dep_id] = {
                "packages": packages,
                "criticality": dep.get("criticality", 1),
                "active": dep_id not in frozen and self.day_mod in windows,
            }
        self.release_lists = {}
        self.release_texts = {}
        for eco, packages in (snapshot.get("releases", {}) or {}).items():
            for pkg, texts in (packages or {}).items():
                parsed = []
                seen = set()
                for text in texts or ():
                    try:
                        key = versions.parse_version(eco, text)
                    except ValueError:
                        continue
                    if key in seen:
                        continue
                    seen.add(key)
                    parsed.append((key, text))
                parsed.sort(key=lambda row: row[0])
                self.release_lists[(eco, pkg)] = parsed
                self.release_texts[(eco, pkg)] = {text for _key, text in parsed}
        self.requires = {}
        for eco, packages in (snapshot.get("requires", {}) or {}).items():
            for pkg, by_text in (packages or {}).items():
                bucket = self.requires.setdefault((eco, pkg), {})
                for text, reqs in (by_text or {}).items():
                    try:
                        key = versions.parse_version(eco, text)
                    except ValueError:
                        continue
                    bucket[key] = reqs
        self.advisories = {a["advisory_id"]: a
                           for a in snapshot.get("advisories", ()) or ()}
        self.exposures = list(snapshot.get("exposures", ()) or ())
        self._newer_cache = {}
        self._closing_cache = {}
        self._candidate_cache = {}

    def release_requires(self, eco, package, version_text):
        try:
            key = versions.parse_version(eco, version_text)
        except ValueError:
            return ()
        return self.requires.get((eco, package), {}).get(key, ())

    def newer_candidates(self, eco, package, running_text):
        cache_key = (eco, package, running_text)
        cached = self._newer_cache.get(cache_key)
        if cached is not None:
            return cached
        try:
            running_key = versions.parse_version(eco, running_text)
        except ValueError:
            result = []
        else:
            result = [(key, text) for key, text in self.release_lists.get((eco, package), ())
                      if key > running_key]
        self._newer_cache[cache_key] = result
        return result

    def closing_candidates(self, eco, package, running_text, adv):
        ranges = adv["ranges"]
        ranges_key = tuple((r.get("introduced"), r.get("fixed")) for r in ranges)
        cache_key = (eco, package, running_text, ranges_key)
        cached = self._closing_cache.get(cache_key)
        if cached is not None:
            return cached
        result = [(vkey, text)
                  for vkey, text in self.newer_candidates(eco, package, running_text)
                  if not versions.version_in_ranges(eco, text, ranges)]
        self._closing_cache[cache_key] = result
        return result

    def search_candidates(self, dep_id, fixed_upg, plan_slot_keys):
        cache_key = (dep_id, frozenset(fixed_upg.items()), frozenset(plan_slot_keys))
        cached = self._candidate_cache.get(cache_key)
        if cached is not None:
            return cached
        current = self.deps[dep_id]["packages"]
        candidates = {}
        for pkey in current:
            if pkey in fixed_upg:
                continue
            eco = pkey[0]
            running = current[pkey]
            values = []
            for vkey, text in self.newer_candidates(eco, pkey[1], running):
                if eco == "plain":
                    cost = 1
                else:
                    cost = 0 if (eco, pkey[1], vkey) in plan_slot_keys else 1
                values.append((text, vkey, cost))
            if values:
                candidates[pkey] = values
        self._candidate_cache[cache_key] = candidates
        return candidates

    def rule3_ok(self, dep_id, upgrades_map):
        dep = self.deps[dep_id]
        current = dep["packages"]
        post = dict(current)
        for key, text in upgrades_map.items():
            post[key] = text
        upgraded = set(upgrades_map)
        for src in post:
            eco = src[0]
            reqs = self.release_requires(eco, src[1], post[src])
            src_upgraded = src in upgraded
            for req in reqs:
                target = (eco, req["package"])
                if not (src_upgraded or target in upgraded):
                    continue
                target_ver = post.get(target)
                if target_ver is None:
                    return False
                if not versions.version_in_range(eco, target_ver, req["range"]):
                    return False
        return True

    def validate_proposed(self, proposed):
        if not isinstance(proposed, list):
            return None
        result = []
        seen = set()
        dep_upg = {}
        plain = 0
        shared = set()
        for item in proposed:
            if type(item) is not dict or \
                    set(item.keys()) != {"deployment_id", "ecosystem", "package", "version"}:
                return None
            dep_id = item["deployment_id"]
            eco = item["ecosystem"]
            pkg = item["package"]
            ver = item["version"]
            if not (_is_str(dep_id) and _is_str(eco) and _is_str(pkg) and _is_str(ver)):
                return None
            if not _valid_ecosystem(eco) or not _valid_package(pkg):
                return None
            dep = self.deps.get(dep_id)
            if dep is None or not dep["active"]:
                return None
            key = (eco, pkg)
            if key not in dep["packages"]:
                return None
            if ver not in self.release_texts.get(key, set()):
                return None
            try:
                if versions.parse_version(eco, ver) <= \
                        versions.parse_version(eco, dep["packages"][key]):
                    return None
            except ValueError:
                return None
            pair = (dep_id, eco, pkg)
            if pair in seen:
                return None
            if eco == "plain":
                if plain + len(shared) + 1 > self.slots:
                    return None
                plain += 1
            else:
                slot_key = (eco, pkg, versions.parse_version(eco, ver))
                if slot_key not in shared:
                    if plain + len(shared) + 1 > self.slots:
                        return None
                    shared.add(slot_key)
            seen.add(pair)
            dep_upg.setdefault(dep_id, {})[key] = ver
            result.append({"deployment_id": dep_id, "ecosystem": eco,
                           "package": pkg, "version": ver})
        for dep_id, upg in dep_upg.items():
            if not self.rule3_ok(dep_id, upg):
                return None
        used = plain + len(shared)
        if used < self.slots:
            plan_upgrades = {}
            for dep_id, upg in dep_upg.items():
                for key, text in upg.items():
                    plan_upgrades[(dep_id, key[0], key[1])] = text
            if self.rule4_violated(dep_upg, plan_upgrades, used):
                return None
        return result

    def rule4_violated(self, dep_upg, plan_upgrades, used):
        remaining = self.slots - used
        if remaining < 0:
            return True
        plan_slot_keys = set()
        for (_dep_id, eco, pkg), text in plan_upgrades.items():
            if eco != "plain":
                plan_slot_keys.add((eco, pkg, versions.parse_version(eco, text)))
        seen_exp = set()
        for exp in self.exposures:
            if exp.get("accepted_until") is not None:
                continue
            dep_id = exp.get("deployment_id")
            dep = self.deps.get(dep_id)
            if dep is None or not dep["active"]:
                continue
            adv = self.advisories.get(exp.get("advisory_id"))
            if adv is None:
                continue
            withdrawn = adv.get("withdrawn_day")
            if withdrawn is not None and withdrawn <= self.day:
                continue
            eco = exp.get("ecosystem", adv["ecosystem"])
            pkg = exp.get("package", adv["package"])
            key = (eco, pkg)
            if key not in dep["packages"]:
                continue
            fixed = dep_upg.get(dep_id, {})
            if key in fixed:
                continue
            closers = self.closing_candidates(eco, pkg, dep["packages"][key], adv)
            if not closers:
                continue
            fits = False
            for vkey, _text in closers:
                if eco == "plain":
                    cost = 1
                else:
                    cost = 0 if (eco, pkg, vkey) in plan_slot_keys else 1
                if cost <= remaining:
                    fits = True
                    break
            if not fits:
                continue
            marker = (dep_id, exp.get("advisory_id"))
            if marker in seen_exp:
                continue
            seen_exp.add(marker)
            if self.search_closing_set(dep_id, key, adv, fixed, plan_slot_keys,
                                       remaining) is not None:
                return True
        return False

    def search_closing_set(self, dep_id, target_key, adv, fixed_upg, plan_slot_keys,
                           max_cost, max_size=None):
        dep = self.deps[dep_id]
        current = dep["packages"]
        if target_key not in current or target_key in fixed_upg or max_cost < 0:
            return None
        candidates = self.search_candidates(dep_id, fixed_upg, plan_slot_keys)
        if not candidates.get(target_key):
            return None
        if max_size is None:
            max_size = sum(1 for p in current if p not in fixed_upg)
        if max_size < 1:
            return None
        eco = target_key[0]
        running = current[target_key]
        target_candidates = []
        for vkey, text in self.closing_candidates(eco, target_key[1], running, adv):
            if eco == "plain":
                cost = 1
            else:
                cost = 0 if (eco, target_key[1], vkey) in plan_slot_keys else 1
            if cost > max_cost:
                continue
            target_candidates.append((text, cost))
        if not target_candidates:
            return None

        def violation_of(S):
            upgrades = dict(fixed_upg)
            for key, (text, _cost) in S.items():
                upgrades[key] = text
            post = dict(current)
            post.update(upgrades)
            upgraded = set(upgrades)
            for src in sorted(post):
                eco = src[0]
                reqs = self.release_requires(eco, src[1], post[src])
                src_upgraded = src in upgraded
                for req in reqs:
                    target = (eco, req["package"])
                    if not (src_upgraded or target in upgraded):
                        continue
                    target_ver = post.get(target)
                    if target_ver is None or \
                            not versions.version_in_range(eco, target_ver, req["range"]):
                        return (src, target, req)
            return None

        def state_key(S):
            return frozenset((key, value[0]) for key, value in S.items())

        if max_size < 1:
            return None
        visited = set()
        stack = []
        for text, cost in target_candidates:
            S = {target_key: (text, cost)}
            sk = state_key(S)
            if sk in visited:
                continue
            visited.add(sk)
            if violation_of(S) is None:
                return {key: value[0] for key, value in S.items()}
            stack.append(S)
        while stack:
            S = stack.pop()
            total_cost = sum(value[1] for value in S.values())
            violation = violation_of(S)
            if violation is None:
                return {key: value[0] for key, value in S.items()}
            src, tgt, req = violation
            for X in (tgt, src):
                if X == target_key or X in fixed_upg or X not in current:
                    continue
                eco_x = X[0]
                if X in S:
                    old_cost = S[X][1]
                    for text2, _vkey2, cost2 in candidates.get(X, ()):
                        if text2 == S[X][0]:
                            continue
                        if total_cost - old_cost + cost2 > max_cost:
                            continue
                        if X == tgt and \
                                not versions.version_in_range(eco_x, text2, req["range"]):
                            continue
                        S2 = dict(S)
                        S2[X] = (text2, cost2)
                        sk = state_key(S2)
                        if sk in visited:
                            continue
                        visited.add(sk)
                        if violation_of(S2) is None:
                            return {key: value[0] for key, value in S2.items()}
                        stack.append(S2)
                    S2 = dict(S)
                    del S2[X]
                    if S2:
                        sk = state_key(S2)
                        if sk not in visited:
                            visited.add(sk)
                            if violation_of(S2) is None:
                                return {key: value[0] for key, value in S2.items()}
                            stack.append(S2)
                else:
                    if len(S) + 1 > max_size:
                        continue
                    for text2, _vkey2, cost2 in candidates.get(X, ()):
                        if total_cost + cost2 > max_cost:
                            continue
                        if X == tgt and \
                                not versions.version_in_range(eco_x, text2, req["range"]):
                            continue
                        if X == src:
                            blocked = False
                            for req2 in self.release_requires(eco_x, X[1], text2):
                                target2 = (eco_x, req2["package"])
                                if target2 == target_key or target2 in fixed_upg:
                                    if target2 in fixed_upg:
                                        tver = fixed_upg[target2]
                                    else:
                                        tver = S[target_key][0]
                                    if not versions.version_in_range(
                                            eco_x, tver, req2["range"]):
                                        blocked = True
                                        break
                            if blocked:
                                continue
                        S2 = dict(S)
                        S2[X] = (text2, cost2)
                        sk = state_key(S2)
                        if sk in visited:
                            continue
                        visited.add(sk)
                        if violation_of(S2) is None:
                            return {key: value[0] for key, value in S2.items()}
                        stack.append(S2)
        return None

    def starting_policy_plan(self):
        if self.slots <= 0:
            return []
        plan_upg = {}
        ranked = []
        for exp in self.exposures:
            if exp.get("accepted_until") is not None:
                continue
            dep_id = exp.get("deployment_id")
            dep = self.deps.get(dep_id)
            if dep is None or not dep["active"]:
                continue
            adv = self.advisories.get(exp.get("advisory_id"))
            if adv is None:
                continue
            withdrawn = adv.get("withdrawn_day")
            if withdrawn is not None and withdrawn <= self.day:
                continue
            eco = exp.get("ecosystem", adv["ecosystem"])
            pkg = exp.get("package", adv["package"])
            key = (eco, pkg)
            if key not in dep["packages"]:
                continue
            running = dep["packages"][key]
            if not self.closing_candidates(eco, pkg, running, adv):
                continue
            weight = dep["criticality"] * adv["severity"]
            exploited_day = adv.get("exploited_day")
            if exploited_day is not None and exploited_day <= self.day:
                weight *= 10
            fix_by = exp.get("fix_by")
            if fix_by is None:
                fix_by = fix_by_day(exp.get("opened_day", self.day), adv["severity"])
            if self.day > fix_by:
                weight *= 5
            ranked.append((-weight, dep_id, exp.get("advisory_id", ""), eco, pkg, adv))
        ranked.sort(key=lambda row: (row[0], row[1], row[2]))

        def slot_state(plan):
            plain = 0
            shared = set()
            for _dep_id, upg in plan.items():
                for key, text in upg.items():
                    if key[0] == "plain":
                        plain += 1
                    else:
                        shared.add((key[0], key[1], versions.parse_version(key[0], text)))
            return plain + len(shared), shared

        def allowed(dep_id, additions):
            if not additions:
                return False
            dep = self.deps[dep_id]
            existing = plan_upg.get(dep_id, {})
            for key, text in additions.items():
                if key in existing or key not in dep["packages"]:
                    return False
                if text not in self.release_texts.get(key, set()):
                    return False
                eco = key[0]
                try:
                    if versions.parse_version(eco, text) <= \
                            versions.parse_version(eco, dep["packages"][key]):
                        return False
                except ValueError:
                    return False
            combined = dict(existing)
            combined.update(additions)
            if not self.rule3_ok(dep_id, combined):
                return False
            plain = 0
            shared = set()
            for other_dep, upg in plan_upg.items():
                if other_dep == dep_id:
                    continue
                for key, text in upg.items():
                    if key[0] == "plain":
                        plain += 1
                    else:
                        shared.add((key[0], key[1], versions.parse_version(key[0], text)))
            for key, text in combined.items():
                if key[0] == "plain":
                    plain += 1
                else:
                    shared.add((key[0], key[1], versions.parse_version(key[0], text)))
            return plain + len(shared) <= self.slots

        while True:
            used, _keys = slot_state(plan_upg)
            if used >= self.slots:
                break
            added = False
            for _weight, dep_id, _aid, eco, pkg, adv in ranked:
                key = (eco, pkg)
                if key in plan_upg.get(dep_id, {}):
                    continue
                dep = self.deps[dep_id]
                running = dep["packages"][key]
                for _vkey, text in self.closing_candidates(eco, pkg, running, adv):
                    if allowed(dep_id, {key: text}):
                        plan_upg.setdefault(dep_id, {})[key] = text
                        added = True
                        break
                if added:
                    break
            if added:
                continue
            chosen = None
            for _weight, dep_id, _aid, eco, pkg, adv in ranked:
                key = (eco, pkg)
                existing = plan_upg.get(dep_id, {})
                if key in existing:
                    continue
                dep = self.deps[dep_id]
                used, plan_slot_keys = slot_state(plan_upg)
                remaining = self.slots - used
                if remaining < 0:
                    break
                max_size = sum(1 for p in dep["packages"] if p not in existing)
                found = None
                for size in range(1, max_size + 1):
                    found = self.search_closing_set(
                        dep_id, key, adv, existing, plan_slot_keys, remaining,
                        max_size=size)
                    if found is not None:
                        break
                if found is not None and allowed(dep_id, found):
                    chosen = (dep_id, found)
                    break
            if chosen is None:
                break
            plan_upg.setdefault(chosen[0], {}).update(chosen[1])
        result = []
        for dep_id in sorted(plan_upg):
            upg = plan_upg[dep_id]
            for key in sorted(upg):
                result.append({"deployment_id": dep_id, "ecosystem": key[0],
                               "package": key[1], "version": upg[key]})
        return result



def _bad_constant(_text):
    raise ValueError("invalid JSON constant")


def _no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def parse_json(raw):
    try:
        text = raw.decode("utf-8")
        value = json.loads(text, parse_constant=_bad_constant,
                           object_pairs_hook=_no_duplicate_keys)
    except (UnicodeDecodeError, ValueError, TypeError):
        raise ApiError(422, "validation_failed", "malformed JSON body") from None
    if type(value) is not dict:
        raise ApiError(422, "validation_failed", "body must be a JSON object")
    return value


def _error_obj(code, message):
    return {"error": {"code": code, "message": message}}


ROUTES = (
    ("GET", re.compile(r"^/health$"), "health"),
    ("GET", re.compile(r"^/dashboard$"), "dashboard"),
    ("POST", re.compile(r"^/_test/reset$"), "reset"),
    ("GET", re.compile(r"^/_test/export$"), "export"),
    ("POST", re.compile(r"^/_test/import$"), "import"),
    ("POST", re.compile(r"^/tokens$"), "tokens"),
    ("POST", re.compile(r"^/releases$"), "releases"),
    ("POST", re.compile(r"^/advisories$"), "advisories"),
    ("POST", re.compile(r"^/advisories/([^/]+)/amendments$"), "amendments"),
    ("POST", re.compile(r"^/advisories/([^/]+)/withdrawal$"), "withdrawal"),
    ("POST", re.compile(r"^/advisories/([^/]+)/exploited$"), "exploited"),
    ("GET", re.compile(r"^/advisories/([^/]+)$"), "get_advisory"),
    ("POST", re.compile(r"^/deployments/([^/]+)/scans$"), "scans"),
    ("GET", re.compile(r"^/deployments/([^/]+)$"), "get_deployment"),
    ("POST", re.compile(r"^/deployments/([^/]+)/changes$"), "changes"),
    ("GET", re.compile(r"^/exposures$"), "exposures"),
    ("POST", re.compile(r"^/plans$"), "plans"),
    ("POST", re.compile(r"^/yanks$"), "yanks"),
    ("POST", re.compile(r"^/freezes$"), "freezes"),
    ("POST", re.compile(r"^/acceptances$"), "acceptances"),
    ("GET", re.compile(r"^/summary$"), "summary"),
)


class Service:
    def __init__(self, db_path):
        self.store = Store(db_path)
        self.lock = threading.RLock()

    def close(self):
        self.store.close()

    def dispatch(self, method, raw_path, headers, body_bytes):
        parsed = urlsplit(raw_path)
        path = parsed.path
        endpoint = None
        path_id = None
        for route_method, pattern, name in ROUTES:
            if route_method != method:
                continue
            match = pattern.fullmatch(path)
            if match:
                endpoint = name
                if match.groups():
                    path_id = match.group(1)
                break
        if endpoint is None:
            raw = response_json(_error_obj("not_found", "unknown endpoint"))
            return 404, raw.encode("utf-8")

        if endpoint == "health":
            return 200, response_json({"status": "ok"}).encode("utf-8")
        if endpoint == "dashboard":
            return 200, DASHBOARD_HTML.encode("utf-8")

        with self.lock:
            try:
                if endpoint == "reset":
                    return self._handle_reset(body_bytes)
                if endpoint == "export":
                    doc = self.store.export_document()
                    return 200, response_json(doc).encode("utf-8")
                if endpoint == "import":
                    return self._handle_import(body_bytes)
                return self._handle_authenticated(endpoint, path_id, path,
                                                  parsed.query, headers, body_bytes)
            except ApiError as err:
                raw = response_json(_error_obj(err.code, err.message))
                return err.status, raw.encode("utf-8")

    # ---- unauthenticated test endpoints -----------------------------------------------

    def _handle_reset(self, body_bytes):
        body = parse_json(body_bytes)
        normalized = self._validate_reset(body)
        self.store.reset(normalized)
        return 204, b""

    def _handle_import(self, body_bytes):
        document = parse_json(body_bytes)
        try:
            self.store.import_document(document)
        except Exception:
            raise ApiError(422, "validation_failed", "invalid import document") from None
        return 204, b""

    def _validate_reset(self, body):
        if not _exact(body, ("teams", "deployments", "feed_token", "scanner_token",
                             "ops_token")):
            raise ApiError(422, "validation_failed", "reset body has wrong fields")
        for name in ("feed_token", "scanner_token", "ops_token"):
            if not _is_str(body[name]) or not body[name]:
                raise ApiError(422, "validation_failed", f"{name} must be non-empty")
        if type(body["teams"]) is not list or type(body["deployments"]) is not list:
            raise ApiError(422, "validation_failed", "teams and deployments must be lists")
        team_ids = set()
        tokens = {body["feed_token"], body["scanner_token"], body["ops_token"]}
        all_tokens = [body["feed_token"], body["scanner_token"], body["ops_token"]]
        teams = []
        for team in body["teams"]:
            if not _exact(team, ("team_id", "token")):
                raise ApiError(422, "validation_failed", "bad team entry")
            if not _valid_id(team["team_id"]):
                raise ApiError(422, "validation_failed", "bad team_id")
            if not _is_str(team["token"]) or not team["token"]:
                raise ApiError(422, "validation_failed", "bad team token")
            if team["team_id"] in team_ids:
                raise ApiError(422, "validation_failed", "duplicate team_id")
            if team["token"] in tokens:
                raise ApiError(422, "validation_failed", "duplicate token")
            team_ids.add(team["team_id"])
            tokens.add(team["token"])
            all_tokens.append(team["token"])
            teams.append({"team_id": team["team_id"], "token": team["token"]})
        if len(tokens) != len(all_tokens):
            raise ApiError(422, "validation_failed", "duplicate tokens")
        deployment_ids = set()
        deployments = []
        for dep in body["deployments"]:
            if not _exact(dep, ("deployment_id", "team_id", "criticality", "windows")):
                raise ApiError(422, "validation_failed", "bad deployment entry")
            if not _valid_id(dep["deployment_id"]):
                raise ApiError(422, "validation_failed", "bad deployment_id")
            if dep["deployment_id"] in deployment_ids:
                raise ApiError(422, "validation_failed", "duplicate deployment_id")
            if not _valid_id(dep["team_id"]) or dep["team_id"] not in team_ids:
                raise ApiError(422, "validation_failed", "unknown deployment team")
            if not _is_int(dep["criticality"]) or not (1 <= dep["criticality"] <= 5):
                raise ApiError(422, "validation_failed", "bad criticality")
            if not _valid_windows(dep["windows"]):
                raise ApiError(422, "validation_failed", "bad windows")
            deployment_ids.add(dep["deployment_id"])
            deployments.append({"deployment_id": dep["deployment_id"],
                                "team_id": dep["team_id"],
                                "criticality": dep["criticality"],
                                "windows": list(dep["windows"])})
        return {"teams": teams, "deployments": deployments,
                "feed_token": body["feed_token"],
                "scanner_token": body["scanner_token"],
                "ops_token": body["ops_token"]}

    # ---- authenticated routes ---------------------------------------------------------

    def _handle_authenticated(self, endpoint, path_id, path, query, headers, body_bytes):
        kind, team_id = self._authenticate(headers)
        allowed = {
            "tokens": ("ops",),
            "releases": ("feed",),
            "advisories": ("feed",),
            "amendments": ("feed",),
            "withdrawal": ("feed",),
            "exploited": ("feed",),
            "get_advisory": ("ops",),
            "scans": ("scanner",),
            "get_deployment": ("ops", "team"),
            "changes": ("ops",),
            "exposures": ("ops", "team"),
            "plans": ("ops",),
            "yanks": ("feed",),
            "freezes": ("ops", "team"),
            "acceptances": ("ops", "team"),
            "summary": ("ops",),
        }[endpoint]
        if kind not in allowed:
            raise ApiError(403, "forbidden", "caller may not make this request")

        adv_for_path = None
        if endpoint in ("amendments", "withdrawal", "exploited", "get_advisory"):
            adv_for_path = self.store.get_advisory(path_id)
            if adv_for_path is None:
                raise ApiError(404, "not_found", "unknown advisory")
        if endpoint in ("scans", "get_deployment", "changes"):
            dep = self.store.get_deployment(path_id)
            if dep is None:
                raise ApiError(404, "not_found", "unknown deployment")
            if endpoint == "get_deployment" and kind == "team" and dep["team_id"] != team_id:
                raise ApiError(404, "not_found", "unknown deployment")

        if endpoint == "get_deployment":
            dep = self.store.get_deployment(path_id)
            return self._handle_get_deployment(dep, query)

        if endpoint == "get_advisory":
            adv = self.store.get_advisory(path_id)
            return 200, response_json({"advisory": self._advisory_obj(adv)}).encode()

        if endpoint == "summary":
            return self._handle_summary(query)

        if endpoint == "exposures":
            return self._handle_exposures(query, kind, team_id)

        idem_required = endpoint in ("tokens", "releases", "advisories", "amendments",
                                     "withdrawal", "exploited", "scans", "changes",
                                     "plans", "yanks", "freezes", "acceptances")
        if idem_required:
            body = parse_json(body_bytes)
            key = headers.get("Idempotency-Key")
            if key is None or not (1 <= len(key) <= 200):
                raise ApiError(422, "validation_failed", "invalid or missing Idempotency-Key")
            if endpoint == "amendments":
                data = self._validate_amendment(body, adv_for_path["ecosystem"])
            elif endpoint == "withdrawal":
                data = self._validate_withdrawal(body)
            elif endpoint == "exploited":
                data = self._validate_exploited(body)
            elif endpoint == "acceptances":
                data = self._validate_acceptance(body)
            else:
                validator = {
                    "tokens": self._validate_tokens,
                    "releases": self._validate_release,
                    "advisories": self._validate_advisory,
                    "scans": self._validate_scan,
                    "changes": self._validate_change,
                    "plans": self._validate_plan,
                    "yanks": self._validate_yank,
                    "freezes": self._validate_freeze,
                }[endpoint]
                data = validator(body)
            caller = self._caller_key(kind, team_id)
            return self._run_mutating(endpoint, path, path_id, caller, key,
                                      canonical_json(body), data, kind, team_id)
        raise ApiError(404, "not_found", "unknown endpoint")

    def _authenticate(self, headers):
        authorization = headers.get("Authorization")
        if not _is_str(authorization):
            raise ApiError(401, "unauthenticated", "missing token")
        parts = authorization.split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
            raise ApiError(401, "unauthenticated", "malformed Authorization header")
        found = self.store.authenticate(parts[1])
        if found is None:
            raise ApiError(401, "unauthenticated", "unknown token")
        return found

    @staticmethod
    def _caller_key(kind, team_id):
        return "team:" + team_id if kind == "team" else kind

    # ---- mutating endpoint validation -------------------------------------------------

    @staticmethod
    def _ecosystem(body):
        if "ecosystem" not in body:
            return "plain"
        value = body["ecosystem"]
        if not _valid_ecosystem(value):
            raise ApiError(422, "validation_failed", "bad ecosystem")
        return value

    def _validate_release(self, body):
        if not _optional_exact(body, ("package", "version", "day"),
                               ("ecosystem", "requires")):
            raise ApiError(422, "validation_failed", "release body has wrong fields")
        ecosystem = self._ecosystem(body)
        if not _valid_package(body["package"]):
            raise ApiError(422, "validation_failed", "bad package name")
        if not _valid_version(ecosystem, body["version"]):
            raise ApiError(422, "validation_failed", "bad version")
        if not _is_int(body["day"]) or body["day"] < 0:
            raise ApiError(422, "validation_failed", "bad day")
        if "requires" in body:
            requires = _clean_requires(ecosystem, body["requires"], body["package"])
        else:
            requires = []
        return {"ecosystem": ecosystem, "package": body["package"],
                "version": body["version"], "day": body["day"],
                "requires": requires}

    def _validate_advisory(self, body):
        if not _optional_exact(
                body, ("advisory_id", "package", "ranges", "severity", "likelihood", "day"),
                ("ecosystem",)):
            raise ApiError(422, "validation_failed", "advisory body has wrong fields")
        ecosystem = self._ecosystem(body)
        if not _valid_id(body["advisory_id"]):
            raise ApiError(422, "validation_failed", "bad advisory_id")
        if not _valid_package(body["package"]):
            raise ApiError(422, "validation_failed", "bad package name")
        if not _valid_ranges(ecosystem, body["ranges"]):
            raise ApiError(422, "validation_failed", "bad ranges")
        if not _is_int(body["severity"]) or not (0 <= body["severity"] <= 100):
            raise ApiError(422, "validation_failed", "bad severity")
        if not _is_int(body["likelihood"]) or not (0 <= body["likelihood"] <= 1000):
            raise ApiError(422, "validation_failed", "bad likelihood")
        if not _is_int(body["day"]) or body["day"] < 0:
            raise ApiError(422, "validation_failed", "bad day")
        return {"advisory_id": body["advisory_id"], "ecosystem": ecosystem,
                "package": body["package"], "ranges": _clean_ranges(body["ranges"]),
                "severity": body["severity"], "likelihood": body["likelihood"],
                "day": body["day"]}

    def _validate_amendment(self, body, ecosystem):
        if type(body) is not dict or not set(body.keys()) <= {"day", "ranges", "severity"}:
            raise ApiError(422, "validation_failed", "amendment body has wrong fields")
        if "day" not in body or ("ranges" not in body and "severity" not in body):
            raise ApiError(422, "validation_failed", "amendment needs day and ranges or severity")
        if not _is_int(body["day"]) or body["day"] < 0:
            raise ApiError(422, "validation_failed", "bad day")
        ranges = None
        if "ranges" in body:
            if not _valid_ranges(ecosystem, body["ranges"]):
                raise ApiError(422, "validation_failed", "bad ranges")
            ranges = _clean_ranges(body["ranges"])
        severity = None
        if "severity" in body:
            if not _is_int(body["severity"]) or not (0 <= body["severity"] <= 100):
                raise ApiError(422, "validation_failed", "bad severity")
            severity = body["severity"]
        return {"day": body["day"], "ranges": ranges, "severity": severity,
                "has_ranges": "ranges" in body, "has_severity": "severity" in body}

    def _validate_withdrawal(self, body):
        if not _exact(body, ("day",)):
            raise ApiError(422, "validation_failed", "withdrawal body has wrong fields")
        if not _is_int(body["day"]) or body["day"] < 0:
            raise ApiError(422, "validation_failed", "bad day")
        return {"day": body["day"]}

    def _validate_exploited(self, body):
        if not _optional_exact(body, ("day",), ("since",)):
            raise ApiError(422, "validation_failed", "exploited body has wrong fields")
        if not _is_int(body["day"]) or body["day"] < 0:
            raise ApiError(422, "validation_failed", "bad day")
        has_since = "since" in body
        since = body.get("since")
        if has_since:
            if not _is_int(since) or since < 0 or since > body["day"]:
                raise ApiError(422, "validation_failed", "bad since")
        return {"day": body["day"], "has_since": has_since, "since": since}

    def _validate_acceptance(self, body):
        if not _exact(body, ("deployment_id", "advisory_id", "until", "day")):
            raise ApiError(422, "validation_failed", "acceptance body has wrong fields")
        if not _valid_id(body["deployment_id"]):
            raise ApiError(422, "validation_failed", "bad deployment_id")
        if not _valid_id(body["advisory_id"]):
            raise ApiError(422, "validation_failed", "bad advisory_id")
        if not _is_int(body["day"]) or body["day"] < 0:
            raise ApiError(422, "validation_failed", "bad day")
        if not _is_int(body["until"]) or body["until"] < body["day"]:
            raise ApiError(422, "validation_failed", "bad until")
        return {"deployment_id": body["deployment_id"],
                "advisory_id": body["advisory_id"], "day": body["day"],
                "until": body["until"]}

    def _validate_scan(self, body):
        if not _exact(body, ("day", "packages")):
            raise ApiError(422, "validation_failed", "scan body has wrong fields")
        if not _is_int(body["day"]) or body["day"] < 0:
            raise ApiError(422, "validation_failed", "bad day")
        if type(body["packages"]) is not list:
            raise ApiError(422, "validation_failed", "packages must be a list")
        packages = {}
        for item in body["packages"]:
            if not _optional_exact(item, ("package", "version"), ("ecosystem",)):
                raise ApiError(422, "validation_failed", "bad scan package entry")
            ecosystem = self._ecosystem(item)
            if not _valid_package(item["package"]):
                raise ApiError(422, "validation_failed", "bad package name")
            if not _valid_version(ecosystem, item["version"]):
                raise ApiError(422, "validation_failed", "bad version")
            pair = (ecosystem, item["package"])
            if pair in packages:
                raise ApiError(422, "validation_failed", "duplicate package in scan")
            packages[pair] = item["version"]
        return {"day": body["day"], "packages": packages}

    def _validate_change(self, body):
        if type(body) is not dict or "day" not in body:
            raise ApiError(422, "validation_failed", "change body needs day")
        if not set(body.keys()) <= {"day", "criticality", "windows"}:
            raise ApiError(422, "validation_failed", "change body has wrong fields")
        if not _is_int(body["day"]) or body["day"] < 0:
            raise ApiError(422, "validation_failed", "bad day")
        if "criticality" not in body and "windows" not in body:
            raise ApiError(422, "validation_failed", "change needs criticality or windows")
        criticality = body.get("criticality")
        windows = body.get("windows")
        if "criticality" in body:
            if not _is_int(criticality) or not (1 <= criticality <= 5):
                raise ApiError(422, "validation_failed", "bad criticality")
        if "windows" in body:
            if not _valid_windows(windows):
                raise ApiError(422, "validation_failed", "bad windows")
            windows = list(windows)
        return {"day": body["day"], "criticality": criticality, "windows": windows,
                "has_criticality": "criticality" in body, "has_windows": "windows" in body}

    def _validate_tokens(self, body):
        if type(body) is not dict:
            raise ApiError(422, "validation_failed", "token body must be an object")
        if not set(body.keys()) <= {"token", "day", "role", "team_id"}:
            raise ApiError(422, "validation_failed", "token body has wrong fields")
        if not {"token", "day", "role"} <= set(body.keys()) and \
                not {"token", "day", "team_id"} <= set(body.keys()):
            raise ApiError(422, "validation_failed", "token body needs role or team_id")
        if ("role" in body) == ("team_id" in body):
            raise ApiError(422, "validation_failed", "name exactly one of role or team_id")
        if not _is_str(body["token"]) or not body["token"]:
            raise ApiError(422, "validation_failed", "bad token")
        if not _is_int(body["day"]) or body["day"] < 0:
            raise ApiError(422, "validation_failed", "bad day")
        if "role" in body:
            if body["role"] not in ("feed", "scanner"):
                raise ApiError(422, "validation_failed", "bad role")
            identity = ("role", body["role"])
        else:
            if not _valid_id(body["team_id"]):
                raise ApiError(422, "validation_failed", "bad team_id")
            identity = ("team", body["team_id"])
        return {"token": body["token"], "day": body["day"], "identity": identity}

    def _validate_plan(self, body):
        if not _exact(body, ("day", "slots")):
            raise ApiError(422, "validation_failed", "plan body has wrong fields")
        if not _is_int(body["day"]) or body["day"] < 0:
            raise ApiError(422, "validation_failed", "bad day")
        if not _is_int(body["slots"]) or not (0 <= body["slots"] <= 1000):
            raise ApiError(422, "validation_failed", "bad slots")
        return {"day": body["day"], "slots": body["slots"]}

    def _validate_yank(self, body):
        if not _optional_exact(body, ("package", "version", "day"), ("ecosystem",)):
            raise ApiError(422, "validation_failed", "yank body has wrong fields")
        ecosystem = self._ecosystem(body)
        if not _valid_package(body["package"]):
            raise ApiError(422, "validation_failed", "bad package name")
        if not _valid_version(ecosystem, body["version"]):
            raise ApiError(422, "validation_failed", "bad version")
        if not _is_int(body["day"]) or body["day"] < 0:
            raise ApiError(422, "validation_failed", "bad day")
        return {"ecosystem": ecosystem, "package": body["package"],
                "version": body["version"], "day": body["day"]}

    def _validate_freeze(self, body):
        if not _exact(body, ("deployment_id", "from", "until", "day")):
            raise ApiError(422, "validation_failed", "freeze body has wrong fields")
        if not _valid_id(body["deployment_id"]):
            raise ApiError(422, "validation_failed", "bad deployment_id")
        for name in ("day", "from", "until"):
            if not _is_int(body[name]) or body[name] < 0:
                raise ApiError(422, "validation_failed", "bad freeze day")
        if body["from"] < body["day"] or body["until"] < body["from"]:
            raise ApiError(422, "validation_failed", "bad freeze range")
        return {"deployment_id": body["deployment_id"], "day": body["day"],
                "from": body["from"], "until": body["until"]}

    # ---- idempotency and mutation flow ------------------------------------------------

    def _run_mutating(self, endpoint, path, path_id, caller, key, canonical_body,
                      data, kind, team_id):
        existing = self.store.get_idempotency(caller, key)
        if existing is not None:
            if existing["path"] == path and existing["body"] == canonical_body:
                return existing["status"], existing["response"].encode("utf-8")
            raise ApiError(409, "idempotency_key_reuse",
                           "idempotency key reused with a different request")
        day = data["day"]
        highest = self.store.highest_day()
        if endpoint == "scans":
            stale = day < max(self.store.scan_floor(), highest - 14)
        else:
            stale = day < highest
        if stale:
            status = 409
            raw = response_json(_error_obj("stale_time",
                                           "day is older than the highest accepted day"))
            with self.store.transaction():
                self.store.put_idempotency(caller, key, path, canonical_body, status, raw)
            return status, raw.encode("utf-8")
        perform = {
            "tokens": self._perform_token,
            "releases": self._perform_release,
            "advisories": self._perform_advisory,
            "amendments": self._perform_amendment,
            "withdrawal": self._perform_withdrawal,
            "exploited": self._perform_exploited,
            "scans": self._perform_scan,
            "changes": self._perform_change,
            "plans": self._perform_plan,
            "yanks": self._perform_yank,
            "freezes": self._perform_freeze,
            "acceptances": self._perform_acceptance,
        }[endpoint]
        try:
            with self.store.transaction():
                accept_seq = self.store.allocate_accept(day, endpoint)
                status, obj = perform(path_id, data, kind, team_id, accept_seq)
                if status in (200, 201) and day > highest:
                    self.store.set_highest_day(day)
                raw = response_json(obj)
                self.store.put_idempotency(caller, key, path, canonical_body, status, raw)
                return status, raw.encode("utf-8")
        except ApiError as err:
            status = err.status
            raw = response_json(_error_obj(err.code, err.message))
            with self.store.transaction():
                self.store.put_idempotency(caller, key, path, canonical_body, status, raw)
            return status, raw.encode("utf-8")

    def _perform_token(self, path_id, data, kind, team_id, accept_seq):
        day = data["day"]
        new_token = data["token"]
        identity_kind, identity_value = data["identity"]
        if identity_kind == "team":
            if not self.store.team_exists(identity_value):
                raise ApiError(404, "not_found", "unknown team")
            token_kind, token_team = "team", identity_value
            response_token = {"team_id": identity_value}
        else:
            token_kind, token_team = identity_value, None
            response_token = {"role": identity_value}
        if self.store.token_exists(new_token):
            raise ApiError(409, "token_taken", "token already held")
        self.store.rotate_token(token_kind, token_team, new_token, day)
        response_token["day"] = day
        return 200, {"token": response_token}

    def _perform_release(self, path_id, data, kind, team_id, accept_seq):
        ecosystem = data["ecosystem"]
        package, version, day = data["package"], data["version"], data["day"]
        if self.store.find_release(ecosystem, package, version) is not None:
            raise ApiError(409, "already_released", "package version already released")
        self.store.add_release(ecosystem, package, version, day, data["requires"], accept_seq)
        return 201, {"release": {"ecosystem": ecosystem, "package": package,
                                 "version": version, "day": day,
                                 "requires": data["requires"]}}

    def _perform_advisory(self, path_id, data, kind, team_id, accept_seq):
        advisory_id = data["advisory_id"]
        if self.store.advisory_exists(advisory_id):
            raise ApiError(409, "already_exists", "advisory already exists")
        day = data["day"]
        ecosystem, package, ranges = data["ecosystem"], data["package"], data["ranges"]
        self.store.add_advisory(advisory_id, ecosystem, package, ranges,
                                data["severity"], data["likelihood"], day, accept_seq)
        for dep in self.store.list_deployments():
            running = dep["packages"].get(ecosystem, {}).get(package)
            if running is not None and \
                    versions.version_in_ranges(ecosystem, running, ranges):
                self.store.add_exposure(dep["deployment_id"], advisory_id, ecosystem,
                                        package, day, None)
        adv = self.store.get_advisory(advisory_id)
        return 201, {"advisory": self._advisory_obj(adv)}

    def _apply_advisory_state_change(self, advisory_id, day, ranges, severity, withdrawn):
        adv = self.store.get_advisory(advisory_id)
        eco, pkg = adv["ecosystem"], adv["package"]
        open_by_dep = {exp["deployment_id"]: exp
                       for exp in self.store.open_exposures_for_advisory(advisory_id)}
        for dep in self.store.list_deployments():
            running = dep["packages"].get(eco, {}).get(pkg)
            matches = (not withdrawn) and running is not None and \
                versions.version_in_ranges(eco, running, ranges)
            dep_id = dep["deployment_id"]
            if matches:
                if dep_id not in open_by_dep:
                    self.store.add_exposure(dep_id, advisory_id, eco, pkg, day, None)
            else:
                if dep_id in open_by_dep:
                    self.store.close_exposure(open_by_dep[dep_id]["seq"], day)
        for dep_id, exp in open_by_dep.items():
            if dep_id not in {d["deployment_id"] for d in self.store.list_deployments()}:
                self.store.close_exposure(exp["seq"], day)

    def _perform_amendment(self, path_id, data, kind, team_id, accept_seq):
        adv = self.store.get_advisory(path_id)
        if adv is None:
            raise ApiError(404, "not_found", "unknown advisory")
        if adv["withdrawn_day"] is not None:
            raise ApiError(409, "withdrawn", "advisory is withdrawn")
        day = data["day"]
        ranges = data["ranges"] if data["has_ranges"] else adv["ranges"]
        severity = data["severity"] if data["has_severity"] else adv["severity"]
        self.store.amend_advisory(path_id, day, ranges, severity, accept_seq)
        self._apply_advisory_state_change(path_id, day, ranges, severity, False)
        return 200, {"advisory": self._advisory_obj(self.store.get_advisory(path_id))}

    def _perform_withdrawal(self, path_id, data, kind, team_id, accept_seq):
        adv = self.store.get_advisory(path_id)
        if adv is None:
            raise ApiError(404, "not_found", "unknown advisory")
        if adv["withdrawn_day"] is not None:
            raise ApiError(409, "withdrawn", "advisory is withdrawn")
        day = data["day"]
        self.store.withdraw_advisory(path_id, day, accept_seq)
        self._apply_advisory_state_change(path_id, day, adv["ranges"], adv["severity"], True)
        return 200, {"advisory": self._advisory_obj(self.store.get_advisory(path_id))}

    def _perform_exploited(self, path_id, data, kind, team_id, accept_seq):
        day = data["day"]
        adv = self.store.get_advisory(path_id)
        if adv is None:
            raise ApiError(404, "not_found", "unknown advisory")
        if adv["withdrawn_day"] is not None:
            raise ApiError(409, "withdrawn", "advisory is withdrawn")
        if adv["exploited_day"] is not None:
            raise ApiError(409, "already_exploited", "advisory already exploited")
        since = data["since"] if data["has_since"] else day
        if since < adv["published_day"]:
            raise ApiError(409, "before_publication", "since is before publication")
        self.store.set_exploited(path_id, since, accept_seq)
        return 200, {"advisory": self._advisory_obj(self.store.get_advisory(path_id))}

    def _apply_scan_forward(self, deployment_id, packages_nested, day):
        open_exps = self.store.open_exposures_for_deployment(deployment_id)
        open_by_adv = {exp["advisory_id"]: exp for exp in open_exps}
        matching = {}
        keys = [(eco, pkg) for eco, entries in packages_nested.items()
                for pkg in entries]
        for adv in self.store.advisories_for_packages(keys):
            if adv["withdrawn_day"] is not None:
                continue
            eco = adv["ecosystem"]
            version = packages_nested.get(eco, {}).get(adv["package"])
            if version is not None and versions.version_in_ranges(eco, version, adv["ranges"]):
                matching[adv["advisory_id"]] = adv
        for adv_id, exp in open_by_adv.items():
            if adv_id not in matching:
                self.store.close_exposure(exp["seq"], day)
        for adv_id, adv in matching.items():
            if adv_id not in open_by_adv:
                self.store.add_exposure(deployment_id, adv_id, adv["ecosystem"],
                                        adv["package"], day, None)

    def _repair_deployment_exposures(self, deployment_id):
        scans = self.store.scans_for_deployment(deployment_id)
        if not scans:
            return
        pkg_union = set()
        scan_events = []
        for scan in scans:
            nested = entries_to_nested(scan["packages"])
            scan_events.append((scan["day"], scan["accept_seq"], "scan", nested))
            for eco, entries in nested.items():
                for pkg in entries:
                    pkg_union.add((eco, pkg))
        adv_info = {}
        pkg_advs = {}
        for adv in self.store.list_advisories():
            key = (adv["ecosystem"], adv["package"])
            if key not in pkg_union:
                continue
            adv_info[adv["advisory_id"]] = (adv["ecosystem"], adv["package"])
            pkg_advs.setdefault(key, []).append(adv["advisory_id"])
        events = list(scan_events)
        for ev in self.store.advisory_events_for_ids(adv_info.keys()):
            events.append((ev["day"], ev["accept_seq"], "adv", ev))
        events.sort(key=lambda item: (item[0], item[1]))
        states = {}
        open_by = {}
        intervals = []
        dep_packages = {}

        def matching_advs(packages):
            result = set()
            for eco, entries in packages.items():
                for pkg, version in entries.items():
                    for adv_id in pkg_advs.get((eco, pkg), ()):
                        st = states.get(adv_id)
                        if st and st["published"] and not st["withdrawn"] and \
                                versions.version_in_ranges(eco, version, st["ranges"]):
                            result.add(adv_id)
            return result

        for day, _seq, kind, payload in events:
            if kind == "scan":
                dep_packages = payload
                matching = matching_advs(dep_packages)
                for adv_id in list(open_by):
                    if adv_id not in matching:
                        intervals.append((adv_id, open_by.pop(adv_id), day))
                for adv_id in matching:
                    if adv_id not in open_by:
                        open_by[adv_id] = day
            else:
                ev = payload
                adv_id = ev["advisory_id"]
                state = {"published": True, "withdrawn": ev["kind"] == "withdrawal",
                         "ranges": ev["ranges"], "severity": ev["severity"]}
                states[adv_id] = state
                eco, pkg = adv_info[adv_id]
                version = dep_packages.get(eco, {}).get(pkg)
                matches = (not state["withdrawn"]) and version is not None and \
                    versions.version_in_ranges(eco, version, state["ranges"])
                if matches and adv_id not in open_by:
                    open_by[adv_id] = day
                elif not matches and adv_id in open_by:
                    intervals.append((adv_id, open_by.pop(adv_id), day))
        for adv_id, opened in open_by.items():
            intervals.append((adv_id, opened, None))
        rows = []
        for adv_id, opened, closed in intervals:
            eco, pkg = adv_info[adv_id]
            rows.append({"advisory_id": adv_id, "ecosystem": eco, "package": pkg,
                         "opened_day": opened, "closed_day": closed})
        self.store.replace_deployment_exposures(deployment_id, rows)

    def _perform_scan(self, path_id, data, kind, team_id, accept_seq):
        day = data["day"]
        packages = data["packages"]
        if self.store.get_deployment(path_id) is None:
            raise ApiError(404, "not_found", "unknown deployment")
        for (ecosystem, package), version in packages.items():
            if self.store.find_release(ecosystem, package, version) is None:
                raise ApiError(409, "unknown_release",
                               f"{ecosystem} {package} {version} has not been released")
        old_highest = self.store.highest_day()
        old_dep = self.store.get_deployment(path_id)
        nested = {}
        for (ecosystem, package), version in packages.items():
            nested.setdefault(ecosystem, {})[package] = version
        entries = [{"ecosystem": ecosystem, "package": package,
                    "version": packages[(ecosystem, package)]}
                   for (ecosystem, package) in sorted(packages)]
        self.store.add_scan(path_id, day, entries, accept_seq)
        if day < old_highest:
            self._repair_deployment_exposures(path_id)
        elif old_dep is None or canonical_json(old_dep["packages"]) != \
                canonical_json(canonical_nested_packages(nested)):
            self._apply_scan_forward(path_id, nested, day)
        dep = self.store.get_deployment(path_id)
        return 200, {"deployment": self._deployment_obj(dep)}

    def _perform_change(self, path_id, data, kind, team_id, accept_seq):
        day = data["day"]
        criticality = data["criticality"] if data["has_criticality"] else None
        windows = data["windows"] if data["has_windows"] else None
        if self.store.get_deployment(path_id) is None:
            raise ApiError(404, "not_found", "unknown deployment")
        self.store.add_change(path_id, day, criticality, windows, accept_seq)
        self.store.apply_change(path_id, day, criticality, windows)
        dep = self.store.get_deployment(path_id)
        return 200, {"deployment": self._deployment_obj(dep)}

    def _perform_yank(self, path_id, data, kind, team_id, accept_seq):
        ecosystem, package = data["ecosystem"], data["package"]
        day = data["day"]
        release = self.store.find_release(ecosystem, package, data["version"])
        if release is None:
            raise ApiError(409, "unknown_release", "version has not been released")
        stored_version = release["version"]
        if self.store.find_yank(ecosystem, package, stored_version) is not None:
            raise ApiError(409, "already_yanked", "release already yanked")
        self.store.add_yank(ecosystem, package, stored_version, day)
        return 200, {"yank": {"ecosystem": ecosystem, "package": package,
                              "version": stored_version, "day": day}}

    def _perform_freeze(self, path_id, data, kind, team_id, accept_seq):
        dep = self.store.get_deployment(data["deployment_id"])
        if dep is None or (kind == "team" and dep["team_id"] != team_id):
            raise ApiError(404, "not_found", "unknown deployment")
        self.store.add_freeze(data["deployment_id"], data["from"], data["until"], data["day"])
        return 201, {"freeze": {"deployment_id": data["deployment_id"],
                                "from": data["from"], "until": data["until"],
                                "day": data["day"]}}

    def _perform_acceptance(self, path_id, data, kind, team_id, accept_seq):
        dep = self.store.get_deployment(data["deployment_id"])
        if dep is None or (kind == "team" and dep["team_id"] != team_id):
            raise ApiError(404, "not_found", "unknown deployment")
        if not self.store.exposure_exists_open(data["deployment_id"], data["advisory_id"]):
            raise ApiError(409, "not_exposed", "deployment has no open exposure to advisory")
        self.store.add_acceptance(accept_seq, data["deployment_id"], data["advisory_id"],
                                  data["day"], data["until"])
        return 201, {"acceptance": {"deployment_id": data["deployment_id"],
                                    "advisory_id": data["advisory_id"],
                                    "from": data["day"], "until": data["until"]}}

    def _perform_plan(self, path_id, data, kind, team_id, accept_seq):
        day, slots = data["day"], data["slots"]
        if self.store.plan_exists(day):
            raise ApiError(409, "already_planned", "this day already has a plan")
        snapshot = self._planner_snapshot(day, slots)
        proposed = None
        try:
            from . import planner
            proposed = planner.make_plan(snapshot)
        except Exception:
            proposed = None
        upgrades = self._normalize_plan(day, slots, snapshot, proposed)
        self.store.add_plan(day, slots, upgrades)
        return 201, {"plan": {"day": day, "slots": slots, "upgrades": upgrades}}

    # ---- planner support --------------------------------------------------------------

    def _planner_snapshot(self, day, slots):
        deployments = []
        for dep in self.store.list_deployments():
            packages = {
                ecosystem: {package: dep["packages"][ecosystem][package]
                            for package in sorted(dep["packages"][ecosystem])}
                for ecosystem in sorted(dep["packages"])
            }
            deployments.append({
                "deployment_id": dep["deployment_id"],
                "team_id": dep["team_id"],
                "criticality": dep["criticality"],
                "windows": list(dep["windows"]),
                "packages": packages,
            })
        advisories = []
        adv_map = {}
        for adv in self.store.list_advisories():
            info = {
                "advisory_id": adv["advisory_id"],
                "ecosystem": adv["ecosystem"],
                "package": adv["package"],
                "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]}
                           for r in adv["ranges"]],
                "severity": adv["severity"],
                "likelihood": adv["likelihood"],
                "published_day": adv["published_day"],
                "exploited_day": adv["exploited_day"],
                "amended_day": adv["amended_day"],
                "withdrawn_day": adv["withdrawn_day"],
            }
            advisories.append(info)
            adv_map[adv["advisory_id"]] = info
        releases = self.store.released_versions_by_package()
        accepted_by_dep = {}
        for acc in self.store.list_acceptances():
            if acc["from"] <= day <= acc["until"]:
                bucket = accepted_by_dep.setdefault(acc["deployment_id"], {})
                adv_id = acc["advisory_id"]
                previous = bucket.get(adv_id)
                if previous is None or acc["until"] > previous:
                    bucket[adv_id] = acc["until"]
        packages_by_dep = {info["deployment_id"]: info["packages"]
                           for info in deployments}
        band_by_severity = tuple(
            7 if s >= 90 else 30 if s >= 70 else 90 if s >= 40 else 180
            for s in range(101))
        exposures = []
        append_exposure = exposures.append
        for dep_id, eco, package, opened, adv_ids in \
                self.store.iter_planner_exposure_groups():
            packages = packages_by_dep.get(dep_id)
            if packages is None:
                continue
            version = packages.get(eco, {}).get(package)
            if version is None:
                continue
            dep_accepts = accepted_by_dep.get(dep_id)
            for adv_id in adv_ids.split(","):
                adv = adv_map.get(adv_id)
                if adv is None:
                    continue
                withdrawn = adv["withdrawn_day"]
                if withdrawn is not None and withdrawn <= day:
                    continue
                append_exposure({
                    "deployment_id": dep_id,
                    "advisory_id": adv_id,
                    "ecosystem": eco,
                    "package": package,
                    "version": version,
                    "opened_day": opened,
                    "fix_by": opened + band_by_severity[adv["severity"]],
                    "accepted_until": (dep_accepts.get(adv_id)
                                       if dep_accepts is not None else None),
                })
        frozen = self.store.frozen_deployments(day)
        requires = self.store.all_release_requires()
        return {"day": day, "slots": slots, "deployments": deployments,
                "advisories": advisories, "releases": releases,
                "exposures": exposures, "frozen_deployments": frozen,
                "requires": requires}

    def _normalize_plan(self, day, slots, snapshot, proposed):
        context = _PlanData(snapshot, day, slots)
        try:
            validated = context.validate_proposed(proposed)
        except Exception:
            validated = None
        if validated is not None:
            return validated
        try:
            return context.starting_policy_plan()
        except Exception:
            return []

    # ---- GET helpers ------------------------------------------------------------------

    @staticmethod
    def _query_params(query, allowed):
        raw_params = parse_qs(query, keep_blank_values=True)
        for name, values in raw_params.items():
            if name not in allowed or len(values) != 1:
                raise ApiError(422, "validation_failed", "bad query parameter")
        return raw_params

    def _parse_as_of(self, raw_params):
        if "as_of" not in raw_params:
            return None
        text = raw_params["as_of"][0]
        if re.fullmatch(r"[0-9]+", text or "") is None:
            raise ApiError(422, "validation_failed", "bad as_of")
        value = int(text)
        if value > self.store.highest_day() or value < self.store.as_of_floor():
            raise ApiError(422, "validation_failed", "as_of out of range")
        return value

    def _parse_known(self, raw_params, as_of, highest):
        if "known" not in raw_params:
            return None
        if as_of is None:
            raise ApiError(422, "validation_failed", "known requires as_of")
        text = raw_params["known"][0]
        if re.fullmatch(r"[0-9]+", text or "") is None:
            raise ApiError(422, "validation_failed", "bad known")
        value = int(text)
        if value < as_of or value > highest or value < self.store.known_floor():
            raise ApiError(422, "validation_failed", "known out of range")
        return value

    def _requires_key_index(self, cutoff=None):
        index = {}
        for ecosystem, packages in self.store.all_release_requires(cutoff).items():
            for package, by_text in packages.items():
                bucket = index.setdefault(ecosystem, {}).setdefault(package, {})
                for text, reqs in by_text.items():
                    try:
                        key = versions.parse_version(ecosystem, text)
                    except ValueError:
                        continue
                    bucket[key] = reqs
        return index

    @staticmethod
    def _via_map_for_packages(packages, requires_index):
        result = {}
        for ecosystem, entries in packages.items():
            nodes = list(entries.keys())
            node_set = set(nodes)
            edges = {name: set() for name in nodes}
            for name in nodes:
                try:
                    key = versions.parse_version(ecosystem, entries[name])
                except ValueError:
                    continue
                reqs = requires_index.get(ecosystem, {}).get(name, {}).get(key, ())
                for req in reqs:
                    target = req["package"]
                    if target in node_set and target != name:
                        edges[name].add(target)
            indegree = {name: 0 for name in nodes}
            for name in nodes:
                for target in edges[name]:
                    indegree[target] += 1
            reach = {name: set() for name in nodes}
            for top in nodes:
                if indegree[top] != 0:
                    continue
                stack = [top]
                seen = {top}
                while stack:
                    current = stack.pop()
                    reach[current].add(top)
                    for nxt in edges.get(current, ()):
                        if nxt not in seen:
                            seen.add(nxt)
                            stack.append(nxt)
            for name in nodes:
                result[(ecosystem, name)] = sorted(reach[name])
        return result

    def _advisory_state_map(self, day, cutoff):
        states = {}
        for ev in self.store.advisory_events_list(cutoff=cutoff, max_day=day):
            states[ev["advisory_id"]] = {
                "ranges": ev["ranges"], "severity": ev["severity"],
                "withdrawn": ev["withdrawn_day"] is not None,
                "withdrawn_day": ev["withdrawn_day"],
            }
        return states

    def _exploit_map(self, cutoff):
        result = {}
        for adv in self.store.list_advisories():
            seq = adv["exploit_accept_seq"]
            if seq is not None and (cutoff is None or seq < cutoff):
                result[adv["advisory_id"]] = adv["exploited_day"]
            else:
                result[adv["advisory_id"]] = None
        return result

    def _acceptance_map(self, cutoff):
        result = {}
        for acc in self.store.list_acceptances(cutoff):
            result.setdefault((acc["deployment_id"], acc["advisory_id"]), []).append(acc)
        return result

    @staticmethod
    def _accepted_until(acceptance_map, deployment_id, advisory_id, day):
        best = None
        for acc in acceptance_map.get((deployment_id, advisory_id), ()):
            if acc["from"] <= day <= acc["until"]:
                if best is None or acc["until"] > best:
                    best = acc["until"]
        return best

    def _known_replay(self, day, cutoff):
        scans = self.store.scans_until(day, cutoff)
        adv_events = self.store.advisory_events_timeline(day, cutoff)
        events = []
        for scan in scans:
            events.append((scan["day"], scan["accept_seq"], "scan", scan))
        for ev in adv_events:
            events.append((ev["day"], ev["accept_seq"], "adv", ev))
        events.sort(key=lambda item: (item[0], item[1]))
        dep_run = {}
        deps_by_pkg = {}
        open_by_dep = {}
        adv_states = {}
        pkg_advs = {}
        for ev in adv_events:
            key = (ev["ecosystem"], ev["package"])
            bucket = pkg_advs.setdefault(key, [])
            if ev["advisory_id"] not in bucket:
                bucket.append(ev["advisory_id"])
        for _d, _s, kind, payload in events:
            if kind == "scan":
                dep_id = payload["deployment_id"]
                nested = payload["packages_nested"]
                old = dep_run.get(dep_id, {})
                for eco, entries in old.items():
                    for pkg in entries:
                        bucket = deps_by_pkg.get((eco, pkg))
                        if bucket is not None:
                            bucket.discard(dep_id)
                dep_run[dep_id] = nested
                for eco, entries in nested.items():
                    for pkg in entries:
                        deps_by_pkg.setdefault((eco, pkg), set()).add(dep_id)
                matching = set()
                for eco, entries in nested.items():
                    for pkg, version in entries.items():
                        for adv_id in pkg_advs.get((eco, pkg), ()):
                            st = adv_states.get(adv_id)
                            if st and st["published"] and not st["withdrawn"] and \
                                    versions.version_in_ranges(eco, version, st["ranges"]):
                                matching.add(adv_id)
                open_d = open_by_dep.setdefault(dep_id, {})
                for adv_id in list(open_d):
                    if adv_id not in matching:
                        del open_d[adv_id]
                for adv_id in matching:
                    if adv_id not in open_d:
                        open_d[adv_id] = payload["day"]
            else:
                ev = payload
                adv_id = ev["advisory_id"]
                adv_states[adv_id] = {
                    "published": True, "withdrawn": ev["kind"] == "withdrawal",
                    "ranges": ev["ranges"], "severity": ev["severity"],
                }
                eco, pkg = ev["ecosystem"], ev["package"]
                for dep_id in deps_by_pkg.get((eco, pkg), ()):
                    version = dep_run.get(dep_id, {}).get(eco, {}).get(pkg)
                    matches = (not adv_states[adv_id]["withdrawn"]) and \
                        version is not None and \
                        versions.version_in_ranges(eco, version, adv_states[adv_id]["ranges"])
                    open_d = open_by_dep.setdefault(dep_id, {})
                    if matches:
                        if adv_id not in open_d:
                            open_d[adv_id] = ev["day"]
                    elif adv_id in open_d:
                        del open_d[adv_id]
        return {"open": open_by_dep, "packages": dep_run}

    def _handle_get_deployment(self, dep, query):
        raw_params = self._query_params(query, {"as_of"})
        as_of = self._parse_as_of(raw_params)
        if as_of is None:
            return 200, response_json({"deployment": self._deployment_obj(dep)}).encode()
        state = self.store.deployment_state_as_of(as_of, None).get(dep["deployment_id"])
        if state is None:
            state = {"criticality": dep["criticality"], "windows": dep["windows"],
                     "packages": dep["packages"], "last_scan_day": dep["last_scan_day"]}
        snapshot = {
            "deployment_id": dep["deployment_id"],
            "team_id": dep["team_id"],
            "criticality": state["criticality"],
            "windows": state["windows"],
            "packages": state["packages"],
            "last_scan_day": state["last_scan_day"],
        }
        return 200, response_json({"deployment": self._deployment_obj(snapshot)}).encode()

    def _handle_summary(self, query):
        raw_params = self._query_params(query, {"as_of", "known"})
        as_of = self._parse_as_of(raw_params)
        highest = self.store.highest_day()
        known = self._parse_known(raw_params, as_of, highest)
        day = as_of if as_of is not None else highest
        cutoff = self.store.known_cutoff(known) if known is not None else None
        if cutoff is not None:
            replay = self._known_replay(day, cutoff)
            open_rows = []
            for dep_id, adv_map in replay["open"].items():
                for adv_id, opened in adv_map.items():
                    open_rows.append((dep_id, adv_id, opened))
            states = self.store.deployment_state_as_of(day, cutoff)
            crit_by_dep = {dep_id: state["criticality"]
                           for dep_id, state in states.items()}
        else:
            if as_of is None:
                open_rows = self.store.iter_live_open_exposure_rows()
                crit_by_dep = {dep["deployment_id"]: dep["criticality"]
                               for dep in self.store.list_deployments()}
            else:
                open_rows = self.store.iter_open_exposure_rows_at(day)
                states = self.store.deployment_state_as_of(day, None)
                crit_by_dep = {dep_id: state["criticality"]
                               for dep_id, state in states.items()}
        adv_states = self._advisory_state_map(day, cutoff)
        current_advisories = {adv["advisory_id"]: adv
                              for adv in self.store.list_advisories()}
        exploit_map = self._exploit_map(cutoff)
        acceptance_map = self._acceptance_map(cutoff)
        accepted_pairs = set()
        for pair, accs in acceptance_map.items():
            for acc in accs:
                if acc["from"] <= day <= acc["until"]:
                    accepted_pairs.add(pair)
                    break
        band_by_severity = tuple(
            7 if s >= 90 else 30 if s >= 70 else 90 if s >= 40 else 180
            for s in range(101))
        adv_info = {}
        for adv_id, cur in current_advisories.items():
            st = adv_states.get(adv_id)
            severity = st["severity"] if st is not None else cur["severity"]
            exploit_day = exploit_map.get(adv_id)
            exploited = exploit_day is not None and exploit_day <= day
            adv_info[adv_id] = (severity, band_by_severity[severity], exploited)
        open_count = overdue = exploited_count = risk = 0
        for dep_id, adv_id, opened in open_rows:
            info = adv_info.get(adv_id)
            if info is None:
                continue
            severity, band, exploited = info
            accepted = (dep_id, adv_id) in accepted_pairs
            late = (not accepted) and day > opened + band
            open_count += 1
            if late:
                overdue += 1
            if exploited:
                exploited_count += 1
            criticality = crit_by_dep.get(dep_id, 1)
            weight = criticality * severity
            if exploited:
                weight *= 10
            if late:
                weight *= 5
            if accepted:
                weight = 0
            risk += weight
        payload = {"day": day, "open_exposures": open_count, "overdue": overdue,
                   "exploited_open": exploited_count, "risk": risk}
        return 200, response_json(payload).encode()

    def _handle_exposures(self, query, kind, team_id):
        allowed = {"deployment_id", "limit", "after", "ecosystem", "as_of", "known"}
        raw_params = self._query_params(query, allowed)
        limit = 100
        if "limit" in raw_params:
            text = raw_params["limit"][0]
            if not re.fullmatch(r"[0-9]+", text or ""):
                raise ApiError(422, "validation_failed", "bad limit")
            limit = int(text)
            if not (1 <= limit <= 500):
                raise ApiError(422, "validation_failed", "limit out of range")
        after = None
        if "after" in raw_params:
            text = raw_params["after"][0]
            parts = text.split("/")
            if len(parts) != 2 or not _valid_id(parts[0]) or not _valid_id(parts[1]):
                raise ApiError(422, "validation_failed", "bad after")
            after = (parts[0], parts[1])
        highest = self.store.highest_day()
        as_of = self._parse_as_of(raw_params)
        known = self._parse_known(raw_params, as_of, highest)
        ecosystem = None
        if "ecosystem" in raw_params:
            ecosystem = raw_params["ecosystem"][0]
            if not _valid_ecosystem(ecosystem):
                raise ApiError(422, "validation_failed", "bad ecosystem")
        deployment_id = None
        if "deployment_id" in raw_params:
            deployment_id = raw_params["deployment_id"][0]
            if not _valid_id(deployment_id):
                raise ApiError(422, "validation_failed", "bad deployment_id")
        if deployment_id is not None:
            dep = self.store.get_deployment(deployment_id)
            if dep is None or (kind == "team" and dep["team_id"] != team_id):
                raise ApiError(404, "not_found", "unknown deployment")
        day = as_of if as_of is not None else highest
        cutoff = self.store.known_cutoff(known) if known is not None else None
        team_filter = team_id if kind == "team" else None
        all_deployments = self.store.list_deployments()
        dep_meta = {dep["deployment_id"]: dep for dep in all_deployments}
        adv_meta = {adv["advisory_id"]: adv for adv in self.store.list_advisories()}
        states = None
        if cutoff is not None:
            replay = self._known_replay(day, cutoff)
            packages_by_dep = {dep_id: replay["packages"].get(dep_id, {})
                               for dep_id in dep_meta}
            rows = []
            for dep_id, adv_map in replay["open"].items():
                dep = dep_meta.get(dep_id)
                if dep is None:
                    continue
                if team_filter is not None and dep["team_id"] != team_filter:
                    continue
                if deployment_id is not None and dep_id != deployment_id:
                    continue
                for adv_id, opened in adv_map.items():
                    adv = adv_meta.get(adv_id)
                    if adv is None:
                        continue
                    if ecosystem is not None and adv["ecosystem"] != ecosystem:
                        continue
                    if after is not None and not ((dep_id, adv_id) > after):
                        continue
                    rows.append((dep_id, adv_id, adv["ecosystem"], adv["package"], opened))
            rows.sort(key=lambda row: (row[0], row[1]))
            selected = rows[:limit]
            has_more = len(rows) > limit
        else:
            if as_of is None:
                rows = self.store.query_open_exposures(
                    team_filter, deployment_id, after, limit, ecosystem, None)
                packages_by_dep = {dep_id: dep["packages"]
                                   for dep_id, dep in dep_meta.items()}
            else:
                rows = self.store.query_open_exposures(
                    team_filter, deployment_id, after, limit, ecosystem, day)
                states = self.store.deployment_state_as_of(day, None)
                packages_by_dep = {dep_id: state["packages"]
                                   for dep_id, state in states.items()}
            selected = rows[:limit]
            has_more = len(rows) > limit
        adv_states = self._advisory_state_map(day, cutoff)
        exploit_map = self._exploit_map(cutoff)
        acceptance_map = self._acceptance_map(cutoff)
        requires_index = self._requires_key_index(cutoff)
        via_by_dep = {}
        for row in selected:
            dep_id = row[0]
            if dep_id in via_by_dep:
                continue
            packages = packages_by_dep.get(dep_id, {})
            via_by_dep[dep_id] = self._via_map_for_packages(packages, requires_index)
        exposures = []
        for row in selected:
            dep_id, advisory_id, eco, package, opened_day = row[0], row[1], row[2], row[3], row[4]
            adv_state = adv_states.get(advisory_id)
            if adv_state is not None:
                severity = adv_state["severity"]
            else:
                adv = adv_meta.get(advisory_id)
                severity = adv["severity"] if adv is not None else 0
            fix_by = fix_by_day(opened_day, severity)
            accepted_until = self._accepted_until(acceptance_map, dep_id, advisory_id, day)
            exploit_day = exploit_map.get(advisory_id)
            exploited = exploit_day is not None and exploit_day <= day
            overdue = False if accepted_until is not None else day > fix_by
            version_text = packages_by_dep.get(dep_id, {}).get(eco, {}).get(package)
            if version_text is None:
                state = states.get(dep_id) if states is not None else None
                if state is not None:
                    version_text = state["packages"].get(eco, {}).get(package)
            if version_text is None:
                version_text = ""
            via = via_by_dep.get(dep_id, {}).get((eco, package), [])
            exposures.append({
                "deployment_id": dep_id,
                "advisory_id": advisory_id,
                "ecosystem": eco,
                "package": package,
                "version": version_text,
                "via": via,
                "opened_day": opened_day,
                "fix_by": fix_by,
                "exploited": exploited,
                "overdue": overdue,
                "accepted_until": accepted_until,
            })
        payload = {"exposures": exposures, "has_more": has_more}
        return 200, response_json(payload).encode("utf-8")

    @staticmethod
    def _deployment_obj(dep):
        packages = []
        for ecosystem in sorted(dep["packages"]):
            for package in sorted(dep["packages"][ecosystem]):
                packages.append({"ecosystem": ecosystem, "package": package,
                                 "version": dep["packages"][ecosystem][package]})
        return {
            "deployment_id": dep["deployment_id"],
            "team_id": dep["team_id"],
            "criticality": dep["criticality"],
            "windows": list(dep["windows"]),
            "packages": packages,
            "last_scan_day": dep["last_scan_day"],
        }

    @staticmethod
    def _advisory_obj(adv):
        return {
            "advisory_id": adv["advisory_id"],
            "ecosystem": adv["ecosystem"],
            "package": adv["package"],
            "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]}
                       for r in adv["ranges"]],
            "severity": adv["severity"],
            "likelihood": adv["likelihood"],
            "published_day": adv["published_day"],
            "exploited_day": adv["exploited_day"],
            "amended_day": adv.get("amended_day"),
            "withdrawn_day": adv.get("withdrawn_day"),
        }
