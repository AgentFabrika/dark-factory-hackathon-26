"""HTTP request handling and domain behaviour for Exposure stage 2."""
from __future__ import annotations

import json
import re
import threading
from bisect import bisect_right
from urllib.parse import parse_qs, urlsplit

from . import versions
from .dashboard import DASHBOARD_HTML
from .store import (ID_RE, PACKAGE_RE, Store, canonical_json, fix_by_day,
                    packages_to_entries, response_json)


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
    ("POST", re.compile(r"^/advisories/([^/]+)/exploited$"), "exploited"),
    ("GET", re.compile(r"^/advisories/([^/]+)$"), "get_advisory"),
    ("POST", re.compile(r"^/deployments/([^/]+)/scans$"), "scans"),
    ("GET", re.compile(r"^/deployments/([^/]+)$"), "get_deployment"),
    ("POST", re.compile(r"^/deployments/([^/]+)/changes$"), "changes"),
    ("GET", re.compile(r"^/exposures$"), "exposures"),
    ("POST", re.compile(r"^/plans$"), "plans"),
    ("POST", re.compile(r"^/yanks$"), "yanks"),
    ("POST", re.compile(r"^/freezes$"), "freezes"),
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
            "exploited": ("feed",),
            "get_advisory": ("ops",),
            "scans": ("scanner",),
            "get_deployment": ("ops", "team"),
            "changes": ("ops",),
            "exposures": ("ops", "team"),
            "plans": ("ops",),
            "yanks": ("feed",),
            "freezes": ("ops", "team"),
            "summary": ("ops",),
        }[endpoint]
        if kind not in allowed:
            raise ApiError(403, "forbidden", "caller may not make this request")

        if endpoint in ("exploited", "get_advisory"):
            if not self.store.advisory_exists(path_id):
                raise ApiError(404, "not_found", "unknown advisory")
        if endpoint in ("scans", "get_deployment", "changes"):
            dep = self.store.get_deployment(path_id)
            if dep is None:
                raise ApiError(404, "not_found", "unknown deployment")
            if endpoint == "get_deployment" and kind == "team" and dep["team_id"] != team_id:
                raise ApiError(404, "not_found", "unknown deployment")

        if endpoint == "get_deployment":
            dep = self.store.get_deployment(path_id)
            return 200, response_json({"deployment": self._deployment_obj(dep)}).encode()

        if endpoint == "get_advisory":
            adv = self.store.get_advisory(path_id)
            return 200, response_json({"advisory": self._advisory_obj(adv)}).encode()

        if endpoint == "summary":
            day = self.store.highest_day()
            stats = self.store.summary_counts(day)
            payload = {"day": day, **stats}
            return 200, response_json(payload).encode()

        if endpoint == "exposures":
            return self._handle_exposures(query, kind, team_id)

        idem_required = endpoint in ("tokens", "releases", "advisories", "exploited",
                                     "scans", "changes", "plans", "yanks", "freezes")
        if idem_required:
            body = parse_json(body_bytes)
            key = headers.get("Idempotency-Key")
            if key is None or not (1 <= len(key) <= 200):
                raise ApiError(422, "validation_failed", "invalid or missing Idempotency-Key")
            validator = {
                "tokens": self._validate_tokens,
                "releases": self._validate_release,
                "advisories": self._validate_advisory,
                "exploited": self._validate_exploited,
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
        if not _optional_exact(body, ("package", "version", "day"), ("ecosystem",)):
            raise ApiError(422, "validation_failed", "release body has wrong fields")
        ecosystem = self._ecosystem(body)
        if not _valid_package(body["package"]):
            raise ApiError(422, "validation_failed", "bad package name")
        if not _valid_version(ecosystem, body["version"]):
            raise ApiError(422, "validation_failed", "bad version")
        if not _is_int(body["day"]) or body["day"] < 0:
            raise ApiError(422, "validation_failed", "bad day")
        return {"ecosystem": ecosystem, "package": body["package"],
                "version": body["version"], "day": body["day"]}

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

    def _validate_exploited(self, body):
        if not _exact(body, ("day",)):
            raise ApiError(422, "validation_failed", "exploited body has wrong fields")
        if not _is_int(body["day"]) or body["day"] < 0:
            raise ApiError(422, "validation_failed", "bad day")
        return {"day": body["day"]}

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
        if day < highest:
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
            "exploited": self._perform_exploited,
            "scans": self._perform_scan,
            "changes": self._perform_change,
            "plans": self._perform_plan,
            "yanks": self._perform_yank,
            "freezes": self._perform_freeze,
        }[endpoint]
        try:
            with self.store.transaction():
                status, obj = perform(path_id, data, kind, team_id)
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

    def _perform_token(self, path_id, data, kind, team_id):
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

    def _perform_release(self, path_id, data, kind, team_id):
        ecosystem = data["ecosystem"]
        package, version, day = data["package"], data["version"], data["day"]
        if self.store.find_release(ecosystem, package, version) is not None:
            raise ApiError(409, "already_released", "package version already released")
        self.store.add_release(ecosystem, package, version, day)
        return 201, {"release": {"ecosystem": ecosystem, "package": package,
                                 "version": version, "day": day}}

    def _perform_advisory(self, path_id, data, kind, team_id):
        advisory_id = data["advisory_id"]
        if self.store.advisory_exists(advisory_id):
            raise ApiError(409, "already_exists", "advisory already exists")
        day = data["day"]
        ecosystem, package, ranges = data["ecosystem"], data["package"], data["ranges"]
        self.store.add_advisory(advisory_id, ecosystem, package, ranges,
                                data["severity"], data["likelihood"], day)
        for dep in self.store.list_deployments():
            running = dep["packages"].get(ecosystem, {}).get(package)
            if running is not None and \
                    versions.version_in_ranges(ecosystem, running, ranges):
                self.store.add_exposure(dep["deployment_id"], advisory_id, ecosystem,
                                        package, running, day,
                                        fix_by_day(day, data["severity"]))
        adv = self.store.get_advisory(advisory_id)
        return 201, {"advisory": self._advisory_obj(adv)}

    def _perform_exploited(self, path_id, data, kind, team_id):
        day = data["day"]
        adv = self.store.get_advisory(path_id)
        if adv is None:
            raise ApiError(404, "not_found", "unknown advisory")
        if adv["exploited_day"] is not None:
            raise ApiError(409, "already_exploited", "advisory already exploited")
        self.store.set_exploited(path_id, day)
        return 200, {"advisory": self._advisory_obj(self.store.get_advisory(path_id))}

    def _perform_scan(self, path_id, data, kind, team_id):
        day = data["day"]
        packages = data["packages"]
        if self.store.get_deployment(path_id) is None:
            raise ApiError(404, "not_found", "unknown deployment")
        for (ecosystem, package), version in packages.items():
            if self.store.find_release(ecosystem, package, version) is None:
                raise ApiError(409, "unknown_release",
                               f"{ecosystem} {package} {version} has not been released")
        nested = {}
        for (ecosystem, package), version in packages.items():
            nested.setdefault(ecosystem, {})[package] = version
        entries = [{"ecosystem": ecosystem, "package": package,
                    "version": packages[(ecosystem, package)]}
                   for (ecosystem, package) in sorted(packages)]
        self.store.set_deployment_packages(path_id, nested, day)
        self.store.add_scan(path_id, day, entries)
        open_by_advisory = {exp["advisory_id"]: exp
                            for exp in self.store.open_exposures_for_deployment(path_id)}
        matching = {}
        for adv in self.store.advisories_for_packages(packages.keys()):
            ecosystem = adv["ecosystem"]
            version = packages.get((ecosystem, adv["package"]))
            if version is not None and \
                    versions.version_in_ranges(ecosystem, version, adv["ranges"]):
                matching[adv["advisory_id"]] = (adv, version)
        for advisory_id, exp in open_by_advisory.items():
            if advisory_id in matching:
                _, version = matching[advisory_id]
                if exp["version"] != version:
                    self.store.update_exposure_version(exp["seq"], version)
            else:
                self.store.close_exposure(exp["seq"], day)
        for advisory_id, (adv, version) in matching.items():
            if advisory_id not in open_by_advisory:
                self.store.add_exposure(
                    path_id, advisory_id, adv["ecosystem"], adv["package"], version, day,
                    fix_by_day(day, adv["severity"]))
        dep = self.store.get_deployment(path_id)
        return 200, {"deployment": self._deployment_obj(dep)}

    def _perform_change(self, path_id, data, kind, team_id):
        day = data["day"]
        criticality = data["criticality"] if data["has_criticality"] else None
        windows = data["windows"] if data["has_windows"] else None
        if self.store.get_deployment(path_id) is None:
            raise ApiError(404, "not_found", "unknown deployment")
        self.store.apply_change(path_id, day, criticality, windows)
        self.store.add_change(path_id, day, criticality, windows)
        dep = self.store.get_deployment(path_id)
        return 200, {"deployment": self._deployment_obj(dep)}

    def _perform_yank(self, path_id, data, kind, team_id):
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

    def _perform_freeze(self, path_id, data, kind, team_id):
        dep = self.store.get_deployment(data["deployment_id"])
        if dep is None or (kind == "team" and dep["team_id"] != team_id):
            raise ApiError(404, "not_found", "unknown deployment")
        self.store.add_freeze(data["deployment_id"], data["from"], data["until"], data["day"])
        return 201, {"freeze": {"deployment_id": data["deployment_id"],
                                "from": data["from"], "until": data["until"],
                                "day": data["day"]}}

    def _perform_plan(self, path_id, data, kind, team_id):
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
        for adv in self.store.list_advisories():
            advisories.append({
                "advisory_id": adv["advisory_id"],
                "ecosystem": adv["ecosystem"],
                "package": adv["package"],
                "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]}
                           for r in adv["ranges"]],
                "severity": adv["severity"],
                "likelihood": adv["likelihood"],
                "published_day": adv["published_day"],
                "exploited_day": adv["exploited_day"],
            })
        releases = self.store.released_versions_by_package()
        exposures = self.store.planner_open_exposures()
        frozen = self.store.frozen_deployments(day)
        return {"day": day, "slots": slots, "deployments": deployments,
                "advisories": advisories, "releases": releases,
                "exposures": exposures, "frozen_deployments": frozen}

    def _normalize_plan(self, day, slots, snapshot, proposed):
        deployments = {d["deployment_id"]: d for d in snapshot.get("deployments", ())}
        advisories = {a["advisory_id"]: a for a in snapshot.get("advisories", ())}
        frozen = set(snapshot.get("frozen_deployments", ()))
        day_mod = day % 7

        release_data = {}
        for ecosystem, packages in snapshot.get("releases", {}).items():
            for package, raw_texts in packages.items():
                ordered = sorted(
                    ((versions.parse_version(ecosystem, text), text)
                     for text in raw_texts), key=lambda row: row[0])
                texts = [row[1] for row in ordered]
                keys = [row[0] for row in ordered]
                release_data[(ecosystem, package)] = (texts, keys, set(texts))

        def is_active(dep):
            return dep["deployment_id"] not in frozen and day_mod in dep["windows"]

        def upgrade_allowed(dep, ecosystem, package, version):
            if not is_active(dep):
                return False
            running = dep["packages"].get(ecosystem, {}).get(package)
            if running is None:
                return False
            data = release_data.get((ecosystem, package))
            if data is None or version not in data[2]:
                return False
            try:
                return versions.version_newer(ecosystem, version, running)
            except ValueError:
                return False

        proposed_valid = isinstance(proposed, list)
        result = []
        done = set()
        slot_keys = set()
        plain_seq = 0
        if proposed_valid:
            for item in proposed:
                if type(item) is not dict:
                    proposed_valid = False
                    break
                dep_id = item.get("deployment_id")
                ecosystem = item.get("ecosystem")
                package = item.get("package")
                version = item.get("version")
                if not (_is_str(dep_id) and _is_str(ecosystem) and
                        _is_str(package) and _is_str(version)):
                    proposed_valid = False
                    break
                dep = deployments.get(dep_id)
                if dep is None or not upgrade_allowed(dep, ecosystem, package, version):
                    proposed_valid = False
                    break
                pair = (dep_id, ecosystem, package)
                if pair in done:
                    proposed_valid = False
                    break
                if ecosystem == "plain":
                    if len(slot_keys) + 1 > slots:
                        proposed_valid = False
                        break
                    new_slot = ("plain", plain_seq)
                    plain_seq += 1
                else:
                    new_slot = (ecosystem, package,
                                versions.parse_version(ecosystem, version))
                    if new_slot not in slot_keys and len(slot_keys) + 1 > slots:
                        proposed_valid = False
                        break
                done.add(pair)
                slot_keys.add(new_slot)
                result.append({"deployment_id": dep_id, "ecosystem": ecosystem,
                               "package": package, "version": version})
        if not proposed_valid:
            result = []

        not_full_cache = {}
        full_cache = {}

        def oldest_closing(ecosystem, package, running, adv):
            cache_key = (ecosystem, package, running, adv["advisory_id"])
            if cache_key in not_full_cache:
                return not_full_cache[cache_key]
            target = None
            data = release_data.get((ecosystem, package))
            if data is not None:
                texts, keys, _ = data
                try:
                    start = bisect_right(
                        keys, versions.parse_version(ecosystem, running))
                except ValueError:
                    start = len(texts)
                ranges = adv["ranges"]
                for index in range(start, len(texts)):
                    text = texts[index]
                    if not versions.version_in_ranges(ecosystem, text, ranges):
                        target = text
                        break
            not_full_cache[cache_key] = target
            return target

        def oldest_fitting(ecosystem, package, running, adv, used_slots):
            if len(used_slots) < slots:
                return oldest_closing(ecosystem, package, running, adv)
            if ecosystem == "plain":
                return None
            cache_key = (ecosystem, package, running, adv["advisory_id"])
            if cache_key in full_cache:
                return full_cache[cache_key]
            target = None
            data = release_data.get((ecosystem, package))
            if data is not None:
                texts, keys, _ = data
                try:
                    start = bisect_right(
                        keys, versions.parse_version(ecosystem, running))
                except ValueError:
                    start = len(texts)
                ranges = adv["ranges"]
                for index in range(start, len(texts)):
                    text = texts[index]
                    if versions.version_in_ranges(ecosystem, text, ranges):
                        continue
                    if (ecosystem, package, keys[index]) in used_slots:
                        target = text
                        break
            full_cache[cache_key] = target
            return target

        if proposed_valid and len(slot_keys) < slots:
            for exp in snapshot.get("exposures", ()):
                dep_id = exp["deployment_id"]
                dep = deployments.get(dep_id)
                if dep is None or not is_active(dep):
                    continue
                ecosystem = exp["ecosystem"]
                package = exp["package"]
                if (dep_id, ecosystem, package) in done:
                    continue
                running = dep["packages"].get(ecosystem, {}).get(package)
                if running is None:
                    continue
                adv = advisories.get(exp["advisory_id"])
                if adv is None:
                    continue
                if oldest_closing(ecosystem, package, running, adv) is not None:
                    proposed_valid = False
                    result = []
                    break
        if proposed_valid:
            return result

        # Starting-policy fallback: rank open exposures by weight, then ids, and add
        # upgrades while the slot budget allows.
        candidates = []
        for exp in snapshot.get("exposures", ()):
            dep_id = exp["deployment_id"]
            dep = deployments.get(dep_id)
            if dep is None or not is_active(dep):
                continue
            ecosystem = exp["ecosystem"]
            package = exp["package"]
            running = dep["packages"].get(ecosystem, {}).get(package)
            if running is None:
                continue
            adv = advisories.get(exp["advisory_id"])
            if adv is None:
                continue
            if oldest_closing(ecosystem, package, running, adv) is None:
                continue
            weight = dep["criticality"] * adv["severity"]
            if adv["exploited_day"] is not None and adv["exploited_day"] <= day:
                weight *= 10
            if day > exp["fix_by"]:
                weight *= 5
            candidates.append((-weight, dep_id, exp["advisory_id"], ecosystem, package,
                               running, adv))
        candidates.sort(key=lambda row: (row[0], row[1], row[2]))

        result = []
        done = set()
        used_slots = set()
        plain_seq = 0
        for _, dep_id, _adv_id, ecosystem, package, running, adv in candidates:
            pair = (dep_id, ecosystem, package)
            if pair in done:
                continue
            if ecosystem == "plain" and len(used_slots) + 1 > slots:
                continue
            target = oldest_fitting(ecosystem, package, running, adv, used_slots)
            if target is None:
                continue
            if ecosystem == "plain":
                used_slots.add(("plain", plain_seq))
                plain_seq += 1
            else:
                used_slots.add(
                    (ecosystem, package, versions.parse_version(ecosystem, target)))
            done.add(pair)
            result.append({"deployment_id": dep_id, "ecosystem": ecosystem,
                           "package": package, "version": target})
        return result

    # ---- GET helpers ------------------------------------------------------------------

    def _handle_exposures(self, query, kind, team_id):
        allowed = {"deployment_id", "limit", "after", "ecosystem"}
        raw_params = parse_qs(query, keep_blank_values=True)
        for name, values in raw_params.items():
            if name not in allowed or len(values) != 1:
                raise ApiError(422, "validation_failed", "bad query parameter")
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
        highest = self.store.highest_day()
        team_filter = team_id if kind == "team" else None
        rows = self.store.query_open_exposures(
            team_filter, deployment_id, after, limit, ecosystem)
        has_more = len(rows) > limit
        exposures = []
        for row in rows[:limit]:
            exposures.append({
                "deployment_id": row[0],
                "advisory_id": row[1],
                "ecosystem": row[2],
                "package": row[3],
                "version": row[4],
                "opened_day": row[5],
                "fix_by": row[6],
                "exploited": bool(row[7]),
                "overdue": highest > row[6],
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
        }
