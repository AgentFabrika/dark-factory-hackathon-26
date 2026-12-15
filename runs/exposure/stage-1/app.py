import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, unquote, urlsplit

import planning  # noqa: F401  (validates the planning module is present)

from exposure.state import ExposureState, canonical_json
from exposure.storage import Storage
from exposure.validate import (
    parse_json,
    validate_advisory_body,
    validate_change_body,
    validate_exploited_body,
    validate_exposure_list_query,
    validate_plan_body,
    validate_release_body,
    validate_reset_body,
    validate_scan_body,
    validate_token_body,
)


class ApiError(Exception):
    def __init__(self, status, code, message=None):
        super().__init__(message or code)
        self.status = status
        self.payload = {"error": {"code": code, "message": message or code}}


def _err(status, code, message=None):
    raise ApiError(status, code, message)


class ExposureHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "ExposureStage1"
    sys_version = ""
    disable_nagle_algorithm = True

    def log_message(self, format, *args):  # noqa: A002
        return

    @property
    def state(self):
        return self.server.exposure_state

    def _read_body(self):
        header = self.headers.get("Content-Length")
        if header is None:
            return b""
        try:
            length = int(header)
        except ValueError:
            return b""
        if length <= 0:
            return b""
        chunks = []
        remaining = length
        while remaining > 0:
            chunk = self.rfile.read(min(remaining, 65536))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def _send(self, status, payload):
        try:
            if status == 204:
                self.send_response(status)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if payload is None:
                payload = {}
            if isinstance(payload, (bytes, bytearray)):
                data = bytes(payload)
            else:
                data = canonical_json(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        self._serve("GET", b"")

    def do_POST(self):
        raw = self._read_body()
        self._serve("POST", raw)

    def do_PUT(self):
        self._serve("PUT", b"")

    def do_DELETE(self):
        self._serve("DELETE", b"")

    def do_PATCH(self):
        self._serve("PATCH", b"")

    def do_OPTIONS(self):
        self._serve("OPTIONS", b"")

    def do_HEAD(self):
        self._serve("HEAD", b"")

    def _serve(self, method, raw_body):
        try:
            status, payload = self._dispatch(method, raw_body)
        except ApiError as exc:
            status, payload = exc.status, exc.payload
        except Exception:
            status, payload = 500, {"error": {"code": "internal_error",
                                              "message": "internal error"}}
        self._send(status, payload)

    def _path_and_query(self):
        split = urlsplit(self.path)
        raw_segments = split.path.split("/")
        segments = [unquote(part) for part in raw_segments]
        query = {}
        for key, value in parse_qsl(split.query, keep_blank_values=True):
            query[key] = value
        return segments, query, split.path

    def _dispatch(self, method, raw_body):
        segments, query, path = self._path_and_query()
        if method == "GET":
            if segments == ["", "health"]:
                return 200, {"status": "ok"}
            if segments == ["", "_test", "export"]:
                with self.state.lock:
                    return 200, self.state.export_bytes()
            if len(segments) == 3 and segments[1] == "advisories":
                return self._get_advisory(segments[2])
            if len(segments) == 3 and segments[1] == "deployments":
                return self._get_deployment(segments[2])
            if segments == ["", "exposures"]:
                return self._get_exposures(query)
            if segments == ["", "summary"]:
                return self._get_summary()
            _err(404, "not_found", "route not found")
        if method == "POST":
            if segments == ["", "_test", "reset"]:
                return self._post_reset(raw_body)
            if segments == ["", "_test", "import"]:
                return self._post_import(raw_body)
            if segments == ["", "tokens"]:
                return self._post_tokens(raw_body, path)
            if segments == ["", "releases"]:
                return self._post_release(raw_body, path)
            if segments == ["", "advisories"]:
                return self._post_advisory(raw_body, path)
            if len(segments) == 4 and segments[1] == "advisories" \
                    and segments[3] == "exploited":
                return self._post_exploited(segments[2], raw_body, path)
            if len(segments) == 4 and segments[1] == "deployments" \
                    and segments[3] == "scans":
                return self._post_scan(segments[2], raw_body, path)
            if len(segments) == 4 and segments[1] == "deployments" \
                    and segments[3] == "changes":
                return self._post_change(segments[2], raw_body, path)
            if segments == ["", "plans"]:
                return self._post_plan(raw_body, path)
            _err(404, "not_found", "route not found")
        _err(404, "not_found", "route not found")

    def _auth(self):
        header = self.headers.get("Authorization")
        if header is None or not header.lower().startswith("bearer "):
            _err(401, "unauthenticated", "missing or malformed bearer token")
        token = header[7:]
        if token == "":
            _err(401, "unauthenticated", "missing bearer token")
        caller = self.state.authenticate(token)
        if caller is None:
            _err(401, "unauthenticated", "unknown token")
        return caller

    @staticmethod
    def _require_role(caller, role):
        if caller != ("role", role):
            _err(403, "forbidden", "caller may not perform this operation")

    @staticmethod
    def _require_ops_or_team(caller):
        if caller[0] != "team" and caller != ("role", "ops"):
            _err(403, "forbidden", "caller may not perform this operation")

    def _parse(self, raw_body, validator):
        try:
            parsed = parse_json(raw_body)
            normalized = validator(parsed)
        except (ValueError, TypeError, KeyError) as exc:
            _err(422, "validation_failed", str(exc)[:200] or "validation failed")
        return parsed, normalized

    def _require_key(self):
        key = self.headers.get("Idempotency-Key")
        if key is None or not 1 <= len(key) <= 200:
            _err(422, "validation_failed", "Idempotency-Key header is missing or invalid")
        return key

    def _check_idem(self, caller, path, key, parsed):
        canonical = canonical_json(parsed)
        record = self.state.lookup_idem(caller, key)
        if record is not None:
            if record["path"] != path or record["body"] != canonical:
                _err(409, "idempotency_key_reuse",
                     "idempotency key was used with a different request")
            return canonical, (record["status"], record["response"])
        return canonical, None

    def _refuse_after_key(self, caller, path, key, canonical, status, code, message):
        payload = {"error": {"code": code, "message": message}}
        record = self.state.make_idem(caller, key, path, canonical, status, payload)
        self.state.commit_outcome(None, record)
        return status, payload

    def _accept(self, action, status, payload, caller, path, key, canonical):
        record = self.state.make_idem(caller, key, path, canonical, status, payload)
        self.state.commit_outcome(action, record)
        return status, payload

    def _post_reset(self, raw_body):
        with self.state.lock:
            try:
                parsed = parse_json(raw_body)
                normalized = validate_reset_body(parsed)
            except (ValueError, TypeError, KeyError) as exc:
                _err(422, "validation_failed", str(exc)[:200] or "validation failed")
            self.state.request_reset(normalized)
            return 204, None

    def _post_import(self, raw_body):
        with self.state.lock:
            try:
                doc = parse_json(raw_body)
                self.state.import_doc(doc)
            except (ValueError, TypeError, KeyError) as exc:
                _err(422, "validation_failed", str(exc)[:200] or "validation failed")
            return 204, None

    def _post_release(self, raw_body, path):
        with self.state.lock:
            caller = self._auth()
            self._require_role(caller, "feed")
            parsed, body = self._parse(raw_body, validate_release_body)
            key = self._require_key()
            canonical, replay = self._check_idem(caller, path, key, parsed)
            if replay is not None:
                return replay
            if body["day"] < self.state.highest_day:
                return self._refuse_after_key(caller, path, key, canonical, 409,
                                              "stale_time", "day is earlier than accepted time")
            package = body["package"]
            version = body["version"]
            if version in self.state.releases.get(package, {}):
                return self._refuse_after_key(caller, path, key, canonical, 409,
                                              "already_released", "release already exists")
            response = {"release": {"package": package, "version": version,
                                    "day": body["day"]}}
            action = {"t": "release", "package": package, "version": version,
                      "day": body["day"]}
            return self._accept(action, 201, response, caller, path, key, canonical)

    def _post_advisory(self, raw_body, path):
        with self.state.lock:
            caller = self._auth()
            self._require_role(caller, "feed")
            parsed, body = self._parse(raw_body, validate_advisory_body)
            key = self._require_key()
            canonical, replay = self._check_idem(caller, path, key, parsed)
            if replay is not None:
                return replay
            if body["day"] < self.state.highest_day:
                return self._refuse_after_key(caller, path, key, canonical, 409,
                                              "stale_time", "day is earlier than accepted time")
            aid = body["advisory_id"]
            if aid in self.state.advisories:
                return self._refuse_after_key(caller, path, key, canonical, 409,
                                              "already_exists", "advisory already exists")
            response = {"advisory": {
                "advisory_id": aid, "package": body["package"], "ranges": body["ranges"],
                "severity": body["severity"], "likelihood": body["likelihood"],
                "published_day": body["day"], "exploited_day": None,
            }}
            action = {"t": "advisory", "advisory_id": aid, "package": body["package"],
                      "ranges": body["ranges"], "severity": body["severity"],
                      "likelihood": body["likelihood"], "day": body["day"]}
            return self._accept(action, 201, response, caller, path, key, canonical)

    def _post_exploited(self, advisory_id, raw_body, path):
        with self.state.lock:
            caller = self._auth()
            self._require_role(caller, "feed")
            if advisory_id not in self.state.advisories:
                _err(404, "not_found", "advisory not found")
            parsed, body = self._parse(raw_body, validate_exploited_body)
            key = self._require_key()
            canonical, replay = self._check_idem(caller, path, key, parsed)
            if replay is not None:
                return replay
            if body["day"] < self.state.highest_day:
                return self._refuse_after_key(caller, path, key, canonical, 409,
                                              "stale_time", "day is earlier than accepted time")
            if self.state.advisories[advisory_id]["exploited_day"] is not None:
                return self._refuse_after_key(caller, path, key, canonical, 409,
                                              "already_exploited",
                                              "advisory is already flagged")
            view = self.state.advisory_view(advisory_id)
            view["exploited_day"] = body["day"]
            response = {"advisory": view}
            action = {"t": "exploited", "advisory_id": advisory_id, "day": body["day"]}
            return self._accept(action, 200, response, caller, path, key, canonical)

    def _post_scan(self, deployment_id, raw_body, path):
        with self.state.lock:
            caller = self._auth()
            self._require_role(caller, "scanner")
            if deployment_id not in self.state.deployments:
                _err(404, "not_found", "deployment not found")
            parsed, body = self._parse(raw_body, validate_scan_body)
            key = self._require_key()
            canonical, replay = self._check_idem(caller, path, key, parsed)
            if replay is not None:
                return replay
            if body["day"] < self.state.highest_day:
                return self._refuse_after_key(caller, path, key, canonical, 409,
                                              "stale_time", "day is earlier than accepted time")
            for entry in body["packages"]:
                if entry["version"] not in self.state.releases.get(entry["package"], {}):
                    return self._refuse_after_key(caller, path, key, canonical, 409,
                                                  "unknown_release",
                                                  "package version is not released")
            ordered = sorted(body["packages"], key=lambda entry: entry["package"])
            packages_map = {entry["package"]: entry["version"] for entry in ordered}
            response = {"deployment": self.state.deployment_view(
                deployment_id, packages=packages_map, last_scan_day=body["day"])}
            action = {"t": "scan", "deployment_id": deployment_id, "day": body["day"],
                      "packages": [{"package": entry["package"],
                                    "version": entry["version"]} for entry in ordered]}
            return self._accept(action, 200, response, caller, path, key, canonical)

    def _post_change(self, deployment_id, raw_body, path):
        with self.state.lock:
            caller = self._auth()
            self._require_role(caller, "ops")
            if deployment_id not in self.state.deployments:
                _err(404, "not_found", "deployment not found")
            parsed, body = self._parse(raw_body, validate_change_body)
            key = self._require_key()
            canonical, replay = self._check_idem(caller, path, key, parsed)
            if replay is not None:
                return replay
            if body["day"] < self.state.highest_day:
                return self._refuse_after_key(caller, path, key, canonical, 409,
                                              "stale_time", "day is earlier than accepted time")
            dep = self.state.deployments[deployment_id]
            new_criticality = body.get("criticality", dep["criticality"])
            new_windows = body.get("windows", dep["windows"])
            response = {"deployment": self.state.deployment_view(
                deployment_id, criticality=new_criticality, windows=new_windows)}
            action = {"t": "change", "deployment_id": deployment_id, "day": body["day"]}
            if "criticality" in body:
                action["criticality"] = body["criticality"]
            if "windows" in body:
                action["windows"] = body["windows"]
            return self._accept(action, 200, response, caller, path, key, canonical)

    def _post_tokens(self, raw_body, path):
        with self.state.lock:
            caller = self._auth()
            self._require_role(caller, "ops")
            parsed, body = self._parse(raw_body, validate_token_body)
            key = self._require_key()
            canonical, replay = self._check_idem(caller, path, key, parsed)
            if replay is not None:
                return replay
            if body["day"] < self.state.highest_day:
                return self._refuse_after_key(caller, path, key, canonical, 409,
                                              "stale_time", "day is earlier than accepted time")
            if body["target"] == "team":
                team_id = body["team_id"]
                if team_id not in self.state.teams:
                    return self._refuse_after_key(caller, path, key, canonical, 404,
                                                  "not_found", "team not found")
                if body["token"] in self.state.used_tokens:
                    return self._refuse_after_key(caller, path, key, canonical, 409,
                                                  "token_taken", "token was already used")
                response = {"token": {"team_id": team_id, "day": body["day"]}}
                action = {"t": "token", "team_id": team_id, "token": body["token"],
                          "day": body["day"]}
            else:
                role = body["role"]
                if body["token"] in self.state.used_tokens:
                    return self._refuse_after_key(caller, path, key, canonical, 409,
                                                  "token_taken", "token was already used")
                response = {"token": {"role": role, "day": body["day"]}}
                action = {"t": "token", "role": role, "token": body["token"],
                          "day": body["day"]}
            return self._accept(action, 200, response, caller, path, key, canonical)

    def _post_plan(self, raw_body, path):
        with self.state.lock:
            caller = self._auth()
            self._require_role(caller, "ops")
            parsed, body = self._parse(raw_body, validate_plan_body)
            key = self._require_key()
            canonical, replay = self._check_idem(caller, path, key, parsed)
            if replay is not None:
                return replay
            if body["day"] < self.state.highest_day:
                return self._refuse_after_key(caller, path, key, canonical, 409,
                                              "stale_time", "day is earlier than accepted time")
            day = body["day"]
            slots = body["slots"]
            if day in self.state.plans:
                return self._refuse_after_key(caller, path, key, canonical, 409,
                                              "already_planned", "day already planned")
            upgrades = self.state.select_upgrades(day, slots)
            response = {"plan": {"day": day, "slots": slots, "upgrades": upgrades}}
            action = {"t": "plan", "day": day, "slots": slots, "upgrades": upgrades}
            return self._accept(action, 201, response, caller, path, key, canonical)

    def _get_advisory(self, advisory_id):
        with self.state.lock:
            caller = self._auth()
            self._require_role(caller, "ops")
            if advisory_id not in self.state.advisories:
                _err(404, "not_found", "advisory not found")
            return 200, {"advisory": self.state.advisory_view(advisory_id)}

    def _get_deployment(self, deployment_id):
        with self.state.lock:
            caller = self._auth()
            self._require_ops_or_team(caller)
            if deployment_id not in self.state.deployments:
                _err(404, "not_found", "deployment not found")
            if caller[0] == "team" and \
                    self.state.deployments[deployment_id]["team_id"] != caller[1]:
                _err(404, "not_found", "deployment not found")
            return 200, {"deployment": self.state.deployment_view(deployment_id)}

    def _get_exposures(self, query):
        with self.state.lock:
            caller = self._auth()
            self._require_ops_or_team(caller)
            try:
                limit, after = validate_exposure_list_query(query.get("limit"),
                                                            query.get("after"))
            except (ValueError, TypeError) as exc:
                _err(422, "validation_failed", str(exc)[:200] or "validation failed")
            deployment_filter = query.get("deployment_id")
            if deployment_filter is not None:
                if deployment_filter not in self.state.deployments:
                    _err(404, "not_found", "deployment not found")
                if caller[0] == "team" and self.state.deployments[
                        deployment_filter]["team_id"] != caller[1]:
                    _err(404, "not_found", "deployment not found")
            return 200, self.state.exposures_page(caller, deployment_filter, limit, after)

    def _get_summary(self):
        with self.state.lock:
            caller = self._auth()
            self._require_role(caller, "ops")
            return 200, self.state.summary()


class ExposureServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 256


def make_server(port=None, data_dir=None):
    if port is None:
        port = int(os.environ.get("PORT", "8080"))
    if data_dir is None:
        data_dir = os.environ.get("DATA_DIR", "/tmp/exposure-data")
    storage = Storage(data_dir)
    state = ExposureState(storage)
    server = ExposureServer(("0.0.0.0", int(port)), ExposureHandler)
    server.exposure_state = state
    return server


def main():
    server = make_server()
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
