"""SQLite-backed durable state for the Exposure service (stage 4)."""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import sqlite3

from . import versions

EXPORT_FORMAT = "exposure-export-4"
EXPORT_FORMAT_V3 = "exposure-export-3"
EXPORT_FORMAT_V2 = "exposure-export-2"
EXPORT_FORMAT_V1 = "exposure-export-1"

PACKAGE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")

BANDS = ((90, 7), (70, 30), (40, 90), (0, 180))


def fix_by_day(opened_day, severity):
    for floor, days in BANDS:
        if severity >= floor:
            return opened_day + days
    return opened_day + 180


def canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def response_json(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


def _is_int(value):
    return type(value) is int


def _is_str(value):
    return type(value) is str


def _exact(obj, keys):
    return type(obj) is dict and set(obj.keys()) == set(keys)


def _valid_package(value):
    return _is_str(value) and PACKAGE_RE.fullmatch(value) is not None


def _valid_id(value):
    return _is_str(value) and ID_RE.fullmatch(value) is not None


def _valid_windows(value):
    if type(value) is not list or not value:
        return False
    seen = set()
    for item in value:
        if not _is_int(item) or item < 0 or item > 6 or item in seen:
            return False
        seen.add(item)
    return True


def _valid_ecosystem(value):
    return _is_str(value) and value in versions.ECOSYSTEM_SET


def _valid_version_text(ecosystem, value):
    return versions.is_version(ecosystem, value)


def _valid_range(ecosystem, rng):
    if not _exact(rng, ("introduced", "fixed")):
        return False
    introduced, fixed = rng["introduced"], rng["fixed"]
    if introduced is not None and not _valid_version_text(ecosystem, introduced):
        return False
    if fixed is not None and not _valid_version_text(ecosystem, fixed):
        return False
    if introduced is not None and fixed is not None:
        if versions.parse_version(ecosystem, introduced) >= \
                versions.parse_version(ecosystem, fixed):
            return False
    return True


def _valid_ranges(ecosystem, ranges):
    if type(ranges) is not list or not (1 <= len(ranges) <= 10):
        return False
    return all(_valid_range(ecosystem, rng) for rng in ranges)


def canonical_nested_packages(packages):
    result = {}
    for ecosystem in sorted(packages):
        entries = packages[ecosystem]
        result[ecosystem] = {package: entries[package] for package in sorted(entries)}
    return result


def packages_to_entries(packages):
    return [
        {"ecosystem": ecosystem, "package": package, "version": packages[ecosystem][package]}
        for ecosystem in sorted(packages)
        for package in sorted(packages[ecosystem])
    ]


def entries_to_nested(entries):
    nested = {}
    for item in entries or ():
        nested.setdefault(item["ecosystem"], {})[item["package"]] = item["version"]
    return nested


SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS teams(
    team_id TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS tokens(
    token TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    team_id TEXT,
    current INTEGER NOT NULL,
    issued_day INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS deployments(
    deployment_id TEXT PRIMARY KEY,
    team_id TEXT NOT NULL,
    criticality INTEGER NOT NULL,
    windows TEXT NOT NULL,
    packages TEXT NOT NULL,
    last_scan_day INTEGER
);
CREATE TABLE IF NOT EXISTS releases(
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    ecosystem TEXT NOT NULL,
    package TEXT NOT NULL,
    version TEXT NOT NULL,
    day INTEGER NOT NULL,
    requires TEXT NOT NULL DEFAULT '[]',
    accept_seq INTEGER NOT NULL DEFAULT 0,
    UNIQUE(ecosystem, package, version)
);
CREATE INDEX IF NOT EXISTS releases_lookup
    ON releases(ecosystem, package);
CREATE TABLE IF NOT EXISTS baseline_deployments(
    deployment_id TEXT PRIMARY KEY,
    criticality INTEGER NOT NULL,
    windows TEXT NOT NULL,
    packages TEXT NOT NULL,
    last_scan_day INTEGER
);
CREATE TABLE IF NOT EXISTS advisories(
    advisory_id TEXT PRIMARY KEY,
    ecosystem TEXT NOT NULL,
    package TEXT NOT NULL,
    ranges TEXT NOT NULL,
    severity INTEGER NOT NULL,
    likelihood INTEGER NOT NULL,
    published_day INTEGER NOT NULL,
    exploited_day INTEGER,
    amended_day INTEGER,
    withdrawn_day INTEGER,
    published_accept_seq INTEGER NOT NULL DEFAULT 0,
    exploit_accept_seq INTEGER
);
CREATE TABLE IF NOT EXISTS advisory_events(
    accept_seq INTEGER PRIMARY KEY,
    advisory_id TEXT NOT NULL,
    day INTEGER NOT NULL,
    kind TEXT NOT NULL,
    ranges TEXT NOT NULL,
    severity INTEGER NOT NULL,
    withdrawn_day INTEGER
);
CREATE INDEX IF NOT EXISTS advisory_events_lookup
    ON advisory_events(advisory_id, day, accept_seq);
CREATE TABLE IF NOT EXISTS scans(
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    deployment_id TEXT NOT NULL,
    day INTEGER NOT NULL,
    packages TEXT NOT NULL,
    accept_seq INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS scans_lookup
    ON scans(deployment_id, day, accept_seq);
CREATE INDEX IF NOT EXISTS scans_time
    ON scans(day, accept_seq);
CREATE TABLE IF NOT EXISTS changes(
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    deployment_id TEXT NOT NULL,
    day INTEGER NOT NULL,
    criticality INTEGER,
    windows TEXT,
    accept_seq INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS exposures(
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    deployment_id TEXT NOT NULL,
    advisory_id TEXT NOT NULL,
    ecosystem TEXT NOT NULL,
    package TEXT NOT NULL,
    opened_day INTEGER NOT NULL,
    closed_day INTEGER
);
CREATE INDEX IF NOT EXISTS exposures_open_pair
    ON exposures(closed_day, deployment_id, advisory_id);
CREATE INDEX IF NOT EXISTS exposures_deployment_open
    ON exposures(deployment_id, closed_day);
CREATE INDEX IF NOT EXISTS exposures_day
    ON exposures(opened_day, closed_day);
CREATE INDEX IF NOT EXISTS exposures_planner
    ON exposures(closed_day, deployment_id, ecosystem, package, opened_day,
                 advisory_id);
CREATE TABLE IF NOT EXISTS acceptances(
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    accept_seq INTEGER NOT NULL,
    deployment_id TEXT NOT NULL,
    advisory_id TEXT NOT NULL,
    from_day INTEGER NOT NULL,
    until_day INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS acceptances_lookup
    ON acceptances(deployment_id, advisory_id);
CREATE TABLE IF NOT EXISTS plans(
    day INTEGER PRIMARY KEY,
    slots INTEGER NOT NULL,
    upgrades TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS yanks(
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    ecosystem TEXT NOT NULL,
    package TEXT NOT NULL,
    version TEXT NOT NULL,
    day INTEGER NOT NULL,
    UNIQUE(ecosystem, package, version)
);
CREATE INDEX IF NOT EXISTS yanks_lookup
    ON yanks(ecosystem, package);
CREATE TABLE IF NOT EXISTS freezes(
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    deployment_id TEXT NOT NULL,
    from_day INTEGER NOT NULL,
    until_day INTEGER NOT NULL,
    day INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS freezes_lookup
    ON freezes(deployment_id, from_day, until_day);
CREATE TABLE IF NOT EXISTS idempotency(
    caller TEXT NOT NULL,
    key TEXT NOT NULL,
    path TEXT NOT NULL,
    body TEXT NOT NULL,
    status INTEGER NOT NULL,
    response TEXT NOT NULL,
    PRIMARY KEY(caller, key)
);
CREATE TABLE IF NOT EXISTS accepted_requests(
    seq INTEGER PRIMARY KEY,
    day INTEGER NOT NULL,
    kind TEXT NOT NULL
);
"""

TABLES = (
    "idempotency",
    "accepted_requests",
    "acceptances",
    "freezes",
    "yanks",
    "plans",
    "exposures",
    "changes",
    "scans",
    "advisory_events",
    "advisories",
    "releases",
    "baseline_deployments",
    "deployments",
    "teams",
    "tokens",
    "meta",
)


def _row_deployment(row):
    return {
        "deployment_id": row[0],
        "team_id": row[1],
        "criticality": row[2],
        "windows": json.loads(row[3]),
        "packages": json.loads(row[4]),
        "last_scan_day": row[5],
    }


def _row_advisory(row):
    return {
        "advisory_id": row[0],
        "ecosystem": row[1],
        "package": row[2],
        "ranges": json.loads(row[3]),
        "severity": row[4],
        "likelihood": row[5],
        "published_day": row[6],
        "exploited_day": row[7],
        "amended_day": row[8],
        "withdrawn_day": row[9],
        "published_accept_seq": row[10],
        "exploit_accept_seq": row[11],
    }


ADV_COLS = ("advisory_id, ecosystem, package, ranges, severity, likelihood, "
            "published_day, exploited_day, amended_day, withdrawn_day, "
            "published_accept_seq, exploit_accept_seq")


class Store:
    def __init__(self, db_path):
        self.db_path = db_path
        if db_path != ":memory:":
            directory = os.path.dirname(os.path.abspath(db_path))
            os.makedirs(directory, exist_ok=True)
        self.conn = sqlite3.connect(db_path, check_same_thread=False, isolation_level=None,
                                    timeout=30.0)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=FULL")
        self.conn.execute("PRAGMA foreign_keys=OFF")
        self.conn.execute("PRAGMA busy_timeout=30000")
        self.conn.executescript(SCHEMA)
        self._migrate_columns()
        defaults = (
            ("highest_day", "0"), ("as_of_floor", "0"), ("known_floor", "0"),
            ("scan_floor", "0"), ("baseline_scan_count", "0"),
            ("baseline_change_count", "0"), ("accept_counter", "0"),
        )
        for key, value in defaults:
            self.conn.execute(
                "INSERT OR IGNORE INTO meta(key, value) VALUES(?, ?)", (key, value))

    def _migrate_columns(self):
        def add(table, column, definition):
            cols = [row[1] for row in self.conn.execute(f"PRAGMA table_info({table})")]
            if column not in cols:
                self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        add("advisories", "amended_day", "INTEGER")
        add("advisories", "withdrawn_day", "INTEGER")
        add("advisories", "published_accept_seq", "INTEGER NOT NULL DEFAULT 0")
        add("advisories", "exploit_accept_seq", "INTEGER")
        add("exposures", "version", "TEXT")
        add("exposures", "fix_by", "INTEGER")

    def close(self):
        self.conn.close()

    @contextlib.contextmanager
    def transaction(self):
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        else:
            self.conn.execute("COMMIT")

    def _clear(self):
        for table in TABLES:
            self.conn.execute(f"DELETE FROM {table}")
        try:
            self.conn.execute("DELETE FROM sqlite_sequence")
        except sqlite3.Error:
            pass

    # ---- meta -------------------------------------------------------------------------

    def highest_day(self):
        row = self.conn.execute(
            "SELECT value FROM meta WHERE key='highest_day'").fetchone()
        return int(row[0]) if row else 0

    def set_highest_day(self, day):
        self.conn.execute(
            "INSERT INTO meta(key, value) VALUES('highest_day', ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(int(day)),))

    def _get_meta(self, key, default=0):
        row = self.conn.execute(
            "SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return int(row[0]) if row else default

    def _set_meta(self, key, value):
        self.conn.execute(
            "INSERT INTO meta(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(int(value))))

    def as_of_floor(self):
        return self._get_meta("as_of_floor", 0)

    def set_as_of_floor(self, day):
        self._set_meta("as_of_floor", day)

    def known_floor(self):
        return self._get_meta("known_floor", 0)

    def scan_floor(self):
        return self._get_meta("scan_floor", 0)

    def baseline_scan_count(self):
        return self._get_meta("baseline_scan_count", 0)

    def baseline_change_count(self):
        return self._get_meta("baseline_change_count", 0)

    def set_baseline_counts(self, scan_count, change_count):
        self._set_meta("baseline_scan_count", scan_count)
        self._set_meta("baseline_change_count", change_count)

    def set_floors(self, as_of_floor, known_floor, scan_floor):
        self.set_as_of_floor(as_of_floor)
        self._set_meta("known_floor", known_floor)
        self._set_meta("scan_floor", scan_floor)

    def accept_counter(self):
        return self._get_meta("accept_counter", 0)

    def allocate_accept(self, day, kind):
        seq = self.accept_counter() + 1
        self._set_meta("accept_counter", seq)
        self.conn.execute(
            "INSERT INTO accepted_requests(seq, day, kind) VALUES(?,?,?)",
            (seq, day, kind))
        return seq

    def known_cutoff(self, known_day):
        row = self.conn.execute(
            "SELECT MIN(seq) FROM accepted_requests WHERE day > ?", (known_day,)).fetchone()
        return row[0] if row and row[0] is not None else None

    # ---- reset / import / export ------------------------------------------------------

    def reset(self, body):
        with self.transaction():
            self._clear()
            self.set_highest_day(0)
            self.set_floors(0, 0, 0)
            self.set_baseline_counts(0, 0)
            self._set_meta("accept_counter", 0)
            tokens = [
                (body["feed_token"], "feed", None, 1, 0),
                (body["scanner_token"], "scanner", None, 1, 0),
                (body["ops_token"], "ops", None, 1, 0),
            ]
            for team in body["teams"]:
                self.conn.execute("INSERT INTO teams(team_id) VALUES(?)", (team["team_id"],))
                tokens.append((team["token"], "team", team["team_id"], 1, 0))
            self.conn.executemany(
                "INSERT INTO tokens(token, kind, team_id, current, issued_day) "
                "VALUES(?,?,?,?,?)", tokens)
            self.conn.executemany(
                "INSERT INTO deployments(deployment_id, team_id, criticality, windows, "
                "packages, last_scan_day) VALUES(?,?,?,?,?,NULL)",
                [(dep["deployment_id"], dep["team_id"], dep["criticality"],
                  response_json(dep["windows"]), "{}")
                 for dep in body["deployments"]])
            self.conn.executemany(
                "INSERT INTO baseline_deployments(deployment_id, criticality, windows, "
                "packages, last_scan_day) VALUES(?,?,?,?,NULL)",
                [(dep["deployment_id"], dep["criticality"],
                  response_json(dep["windows"]), "{}")
                 for dep in body["deployments"]])

    def export_document(self):
        state = {"highest_day": self.highest_day()}
        state["history"] = {
            "as_of_floor": self.as_of_floor(),
            "known_floor": self.known_floor(),
            "scan_floor": self.scan_floor(),
            "baseline_scan_count": self.baseline_scan_count(),
            "baseline_change_count": self.baseline_change_count(),
            "accept_counter": self.accept_counter(),
        }
        state["teams"] = [
            {"team_id": row[0]}
            for row in self.conn.execute("SELECT team_id FROM teams ORDER BY team_id")]
        state["tokens"] = [
            {"token": row[0], "kind": row[1], "team_id": row[2],
             "current": bool(row[3]), "issued_day": row[4]}
            for row in self.conn.execute(
                "SELECT token, kind, team_id, current, issued_day FROM tokens ORDER BY rowid")]
        state["deployments"] = [
            {**_row_deployment(row)}
            for row in self.conn.execute(
                "SELECT deployment_id, team_id, criticality, windows, packages, last_scan_day "
                "FROM deployments ORDER BY deployment_id")]
        state["baseline_deployments"] = [
            {"deployment_id": row[0], "criticality": row[1], "windows": json.loads(row[2]),
             "packages": json.loads(row[3]), "last_scan_day": row[4]}
            for row in self.conn.execute(
                "SELECT deployment_id, criticality, windows, packages, last_scan_day "
                "FROM baseline_deployments ORDER BY deployment_id")]
        state["releases"] = [
            {"ecosystem": row[0], "package": row[1], "version": row[2], "day": row[3],
             "requires": json.loads(row[4]), "accept_seq": row[5]}
            for row in self.conn.execute(
                "SELECT ecosystem, package, version, day, requires, accept_seq "
                "FROM releases ORDER BY seq")]
        state["advisories"] = [
            _row_advisory(row)
            for row in self.conn.execute(
                f"SELECT {ADV_COLS} FROM advisories ORDER BY advisory_id")]
        state["advisory_events"] = [
            {"accept_seq": row[0], "advisory_id": row[1], "day": row[2],
             "kind": row[3], "ranges": json.loads(row[4]), "severity": row[5],
             "withdrawn_day": row[6]}
            for row in self.conn.execute(
                "SELECT accept_seq, advisory_id, day, kind, ranges, severity, withdrawn_day "
                "FROM advisory_events ORDER BY accept_seq")]
        state["scans"] = [
            {"deployment_id": row[0], "day": row[1], "packages": json.loads(row[2]),
             "accept_seq": row[3]}
            for row in self.conn.execute(
                "SELECT deployment_id, day, packages, accept_seq FROM scans ORDER BY seq")]
        state["changes"] = [
            {"deployment_id": row[0], "day": row[1], "criticality": row[2],
             "windows": None if row[3] is None else json.loads(row[3]),
             "accept_seq": row[4]}
            for row in self.conn.execute(
                "SELECT deployment_id, day, criticality, windows, accept_seq FROM changes "
                "ORDER BY seq")]
        state["exposures"] = [
            {"deployment_id": row[0], "advisory_id": row[1], "ecosystem": row[2],
             "package": row[3], "opened_day": row[4], "closed_day": row[5]}
            for row in self.conn.execute(
                "SELECT deployment_id, advisory_id, ecosystem, package, opened_day, "
                "closed_day FROM exposures ORDER BY seq")]
        state["acceptances"] = [
            {"accept_seq": row[0], "deployment_id": row[1], "advisory_id": row[2],
             "from": row[3], "until": row[4]}
            for row in self.conn.execute(
                "SELECT accept_seq, deployment_id, advisory_id, from_day, until_day "
                "FROM acceptances ORDER BY seq")]
        state["plans"] = [
            {"day": row[0], "slots": row[1], "upgrades": json.loads(row[2])}
            for row in self.conn.execute(
                "SELECT day, slots, upgrades FROM plans ORDER BY day")]
        state["yanks"] = [
            {"ecosystem": row[0], "package": row[1], "version": row[2], "day": row[3]}
            for row in self.conn.execute(
                "SELECT ecosystem, package, version, day FROM yanks ORDER BY seq")]
        state["freezes"] = [
            {"deployment_id": row[0], "from": row[1], "until": row[2], "day": row[3]}
            for row in self.conn.execute(
                "SELECT deployment_id, from_day, until_day, day FROM freezes ORDER BY seq")]
        state["idempotency"] = [
            {"caller": row[0], "key": row[1], "path": row[2], "body": row[3],
             "status": row[4], "response": row[5]}
            for row in self.conn.execute(
                "SELECT caller, key, path, body, status, response FROM idempotency "
                "ORDER BY rowid")]
        state["accepted_requests"] = [
            {"seq": row[0], "day": row[1], "kind": row[2]}
            for row in self.conn.execute(
                "SELECT seq, day, kind FROM accepted_requests ORDER BY seq")]
        checksum = hashlib.sha256(canonical_json(state).encode("utf-8")).hexdigest()
        return {"format": EXPORT_FORMAT, "checksum": checksum, "state": state}

    def import_document(self, document):
        state = _state_for_import(document)
        with self.transaction():
            self._clear()
            self._insert_state(state)
            self._set_meta("accept_counter", state["history"]["accept_counter"])

    def _insert_state(self, state):
        self.set_highest_day(state["highest_day"])
        history = state["history"]
        self.set_as_of_floor(history["as_of_floor"])
        self._set_meta("known_floor", history["known_floor"])
        self._set_meta("scan_floor", history["scan_floor"])
        self.set_baseline_counts(history["baseline_scan_count"],
                                 history["baseline_change_count"])
        self.conn.executemany(
            "INSERT INTO teams(team_id) VALUES(?)",
            [(team["team_id"],) for team in state["teams"]])
        self.conn.executemany(
            "INSERT INTO tokens(token, kind, team_id, current, issued_day) "
            "VALUES(?,?,?,?,?)",
            [(tok["token"], tok["kind"], tok["team_id"], int(tok["current"]),
              tok["issued_day"]) for tok in state["tokens"]])
        self.conn.executemany(
            "INSERT INTO deployments(deployment_id, team_id, criticality, windows, "
            "packages, last_scan_day) VALUES(?,?,?,?,?,?)",
            [(dep["deployment_id"], dep["team_id"], dep["criticality"],
              response_json(dep["windows"]), response_json(dep["packages"]),
              dep["last_scan_day"]) for dep in state["deployments"]])
        self.conn.executemany(
            "INSERT INTO baseline_deployments(deployment_id, criticality, windows, "
            "packages, last_scan_day) VALUES(?,?,?,?,?)",
            [(dep["deployment_id"], dep["criticality"], response_json(dep["windows"]),
              response_json(dep["packages"]), dep["last_scan_day"])
             for dep in state["baseline_deployments"]])
        self.conn.executemany(
            "INSERT INTO releases(ecosystem, package, version, day, requires, accept_seq) "
            "VALUES(?,?,?,?,?,?)",
            [(rel["ecosystem"], rel["package"], rel["version"], rel["day"],
              response_json(rel["requires"]), rel["accept_seq"])
             for rel in state["releases"]])
        self.conn.executemany(
            "INSERT INTO advisories(advisory_id, ecosystem, package, ranges, severity, "
            "likelihood, published_day, exploited_day, amended_day, withdrawn_day, "
            "published_accept_seq, exploit_accept_seq) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            [(adv["advisory_id"], adv["ecosystem"], adv["package"],
              response_json(adv["ranges"]), adv["severity"], adv["likelihood"],
              adv["published_day"], adv["exploited_day"], adv["amended_day"],
              adv["withdrawn_day"], adv["published_accept_seq"],
              adv["exploit_accept_seq"]) for adv in state["advisories"]])
        self.conn.executemany(
            "INSERT INTO advisory_events(accept_seq, advisory_id, day, kind, ranges, "
            "severity, withdrawn_day) VALUES(?,?,?,?,?,?,?)",
            [(ev["accept_seq"], ev["advisory_id"], ev["day"], ev["kind"],
              response_json(ev["ranges"]), ev["severity"], ev["withdrawn_day"])
             for ev in state["advisory_events"]])
        self.conn.executemany(
            "INSERT INTO scans(deployment_id, day, packages, accept_seq) VALUES(?,?,?,?)",
            [(scan["deployment_id"], scan["day"], response_json(scan["packages"]),
              scan["accept_seq"]) for scan in state["scans"]])
        self.conn.executemany(
            "INSERT INTO changes(deployment_id, day, criticality, windows, accept_seq) "
            "VALUES(?,?,?,?,?)",
            [(chg["deployment_id"], chg["day"], chg["criticality"],
              None if chg["windows"] is None else response_json(chg["windows"]),
              chg["accept_seq"]) for chg in state["changes"]])
        self.conn.executemany(
            "INSERT INTO exposures(deployment_id, advisory_id, ecosystem, package, "
            "opened_day, closed_day) VALUES(?,?,?,?,?,?)",
            [(exp["deployment_id"], exp["advisory_id"], exp["ecosystem"], exp["package"],
              exp["opened_day"], exp["closed_day"]) for exp in state["exposures"]])
        self.conn.executemany(
            "INSERT INTO acceptances(accept_seq, deployment_id, advisory_id, from_day, "
            "until_day) VALUES(?,?,?,?,?)",
            [(acc["accept_seq"], acc["deployment_id"], acc["advisory_id"],
              acc["from"], acc["until"]) for acc in state["acceptances"]])
        self.conn.executemany(
            "INSERT INTO plans(day, slots, upgrades) VALUES(?,?,?)",
            [(plan["day"], plan["slots"], response_json(plan["upgrades"]))
             for plan in state["plans"]])
        self.conn.executemany(
            "INSERT INTO yanks(ecosystem, package, version, day) VALUES(?,?,?,?)",
            [(yank["ecosystem"], yank["package"], yank["version"], yank["day"])
             for yank in state["yanks"]])
        self.conn.executemany(
            "INSERT INTO freezes(deployment_id, from_day, until_day, day) VALUES(?,?,?,?)",
            [(freeze["deployment_id"], freeze["from"], freeze["until"], freeze["day"])
             for freeze in state["freezes"]])
        self.conn.executemany(
            "INSERT INTO idempotency(caller, key, path, body, status, response) "
            "VALUES(?,?,?,?,?,?)",
            [(row["caller"], row["key"], row["path"], row["body"], row["status"],
              row["response"]) for row in state["idempotency"]])
        self.conn.executemany(
            "INSERT INTO accepted_requests(seq, day, kind) VALUES(?,?,?)",
            [(row["seq"], row["day"], row["kind"])
             for row in state["accepted_requests"]])

    # ---- tokens / teams ---------------------------------------------------------------

    def authenticate(self, token):
        row = self.conn.execute(
            "SELECT kind, team_id FROM tokens WHERE token=? AND current=1",
            (token,)).fetchone()
        return (row[0], row[1]) if row else None

    def token_exists(self, token):
        return self.conn.execute(
            "SELECT 1 FROM tokens WHERE token=?", (token,)).fetchone() is not None

    def team_exists(self, team_id):
        return self.conn.execute(
            "SELECT 1 FROM teams WHERE team_id=?", (team_id,)).fetchone() is not None

    def rotate_token(self, kind, team_id, new_token, day):
        if team_id is None:
            self.conn.execute(
                "UPDATE tokens SET current=0 WHERE kind=? AND team_id IS NULL AND current=1",
                (kind,))
        else:
            self.conn.execute(
                "UPDATE tokens SET current=0 WHERE kind=? AND team_id=? AND current=1",
                (kind, team_id))
        self.conn.execute(
            "INSERT INTO tokens(token, kind, team_id, current, issued_day) "
            "VALUES(?,?,?,1,?)", (new_token, kind, team_id, day))

    # ---- releases ---------------------------------------------------------------------

    def find_release(self, ecosystem, package, version):
        rows = self.conn.execute(
            "SELECT ecosystem, package, version, day, requires FROM releases "
            "WHERE ecosystem=? AND package=?", (ecosystem, package)).fetchall()
        for row in rows:
            if versions.version_same(ecosystem, row[2], version):
                return {"ecosystem": row[0], "package": row[1], "version": row[2],
                        "day": row[3], "requires": json.loads(row[4])}
        return None

    def release_exists(self, ecosystem, package, version):
        return self.find_release(ecosystem, package, version) is not None

    def add_release(self, ecosystem, package, version, day, requires=None, accept_seq=0):
        self.conn.execute(
            "INSERT INTO releases(ecosystem, package, version, day, requires, accept_seq) "
            "VALUES(?,?,?,?,?,?)",
            (ecosystem, package, version, day, response_json(requires or []), accept_seq))

    def list_releases(self):
        return [
            {"ecosystem": row[0], "package": row[1], "version": row[2], "day": row[3],
             "requires": json.loads(row[4]), "accept_seq": row[5]}
            for row in self.conn.execute(
                "SELECT ecosystem, package, version, day, requires, accept_seq "
                "FROM releases ORDER BY seq")]

    def all_release_requires(self, cutoff=None):
        result = {}
        for row in self.conn.execute(
                "SELECT ecosystem, package, version, requires, accept_seq FROM releases"):
            if cutoff is not None and row[4] >= cutoff:
                continue
            result.setdefault(row[0], {}).setdefault(row[1], {})[row[2]] = \
                json.loads(row[3])
        return result

    def released_versions_by_package(self):
        yanked_keys = {}
        for eco, pkg, ver in self.conn.execute(
                "SELECT ecosystem, package, version FROM yanks"):
            yanked_keys.setdefault((eco, pkg), set()).add(
                versions.parse_version(eco, ver))
        grouped = {}
        for eco, pkg, ver in self.conn.execute(
                "SELECT ecosystem, package, version FROM releases"):
            key = versions.parse_version(eco, ver)
            if key in yanked_keys.get((eco, pkg), ()):
                continue
            grouped.setdefault(eco, {}).setdefault(pkg, []).append(ver)
        result = {}
        for eco in sorted(grouped):
            result[eco] = {}
            for pkg in sorted(grouped[eco]):
                result[eco][pkg] = sorted(
                    grouped[eco][pkg], key=lambda text, e=eco: versions.parse_version(e, text))
        return result

    # ---- yanks ------------------------------------------------------------------------

    def find_yank(self, ecosystem, package, version):
        rows = self.conn.execute(
            "SELECT ecosystem, package, version, day FROM yanks "
            "WHERE ecosystem=? AND package=?", (ecosystem, package)).fetchall()
        for row in rows:
            if versions.version_same(ecosystem, row[2], version):
                return {"ecosystem": row[0], "package": row[1], "version": row[2],
                        "day": row[3]}
        return None

    def add_yank(self, ecosystem, package, version, day):
        self.conn.execute(
            "INSERT INTO yanks(ecosystem, package, version, day) VALUES(?,?,?,?)",
            (ecosystem, package, version, day))

    # ---- freezes ----------------------------------------------------------------------

    def add_freeze(self, deployment_id, from_day, until_day, day):
        self.conn.execute(
            "INSERT INTO freezes(deployment_id, from_day, until_day, day) VALUES(?,?,?,?)",
            (deployment_id, from_day, until_day, day))

    def frozen_deployments(self, day):
        return [
            row[0]
            for row in self.conn.execute(
                "SELECT DISTINCT deployment_id FROM freezes "
                "WHERE from_day <= ? AND until_day >= ? ORDER BY deployment_id",
                (day, day))]

    # ---- advisories -------------------------------------------------------------------

    def advisory_exists(self, advisory_id):
        return self.conn.execute(
            "SELECT 1 FROM advisories WHERE advisory_id=?", (advisory_id,)).fetchone() is not None

    def add_advisory(self, advisory_id, ecosystem, package, ranges, severity, likelihood,
                     day, accept_seq):
        self.conn.execute(
            "INSERT INTO advisories(advisory_id, ecosystem, package, ranges, severity, "
            "likelihood, published_day, exploited_day, amended_day, withdrawn_day, "
            "published_accept_seq, exploit_accept_seq) VALUES(?,?,?,?,?,?,?,NULL,NULL,NULL,?,NULL)",
            (advisory_id, ecosystem, package, response_json(ranges), severity, likelihood,
             day, accept_seq))
        self.conn.execute(
            "INSERT INTO advisory_events(accept_seq, advisory_id, day, kind, ranges, "
            "severity, withdrawn_day) VALUES(?,?,?,?,?,?,NULL)",
            (accept_seq, advisory_id, day, "publish", response_json(ranges), severity))

    def amend_advisory(self, advisory_id, day, ranges, severity, accept_seq):
        self.conn.execute(
            "UPDATE advisories SET ranges=?, severity=?, amended_day=? WHERE advisory_id=?",
            (response_json(ranges), severity, day, advisory_id))
        self.conn.execute(
            "INSERT INTO advisory_events(accept_seq, advisory_id, day, kind, ranges, "
            "severity, withdrawn_day) VALUES(?,?,?,?,?,?,NULL)",
            (accept_seq, advisory_id, day, "amendment", response_json(ranges), severity))

    def withdraw_advisory(self, advisory_id, day, accept_seq):
        adv = self.get_advisory(advisory_id)
        self.conn.execute(
            "UPDATE advisories SET withdrawn_day=? WHERE advisory_id=?", (day, advisory_id))
        self.conn.execute(
            "INSERT INTO advisory_events(accept_seq, advisory_id, day, kind, ranges, "
            "severity, withdrawn_day) VALUES(?,?,?,?,?,?,?)",
            (accept_seq, advisory_id, day, "withdrawal", response_json(adv["ranges"]),
             adv["severity"], day))

    def get_advisory(self, advisory_id):
        row = self.conn.execute(
            f"SELECT {ADV_COLS} FROM advisories WHERE advisory_id=?",
            (advisory_id,)).fetchone()
        return _row_advisory(row) if row else None

    def list_advisories(self):
        return [
            _row_advisory(row)
            for row in self.conn.execute(
                f"SELECT {ADV_COLS} FROM advisories ORDER BY advisory_id")]

    def set_exploited(self, advisory_id, exploited_day, accept_seq):
        self.conn.execute(
            "UPDATE advisories SET exploited_day=?, exploit_accept_seq=? "
            "WHERE advisory_id=?", (exploited_day, accept_seq, advisory_id))

    def advisories_for_packages(self, package_keys):
        wanted = set(package_keys)
        if not wanted:
            return []
        result = []
        for adv in self.list_advisories():
            if (adv["ecosystem"], adv["package"]) in wanted:
                result.append(adv)
        return result

    def advisory_events_list(self, cutoff=None, max_day=None):
        rows = self.conn.execute(
            "SELECT accept_seq, advisory_id, day, kind, ranges, severity, withdrawn_day "
            "FROM advisory_events ORDER BY day, accept_seq")
        result = []
        for row in rows:
            if cutoff is not None and row[0] >= cutoff:
                continue
            if max_day is not None and row[2] > max_day:
                continue
            result.append({"accept_seq": row[0], "advisory_id": row[1], "day": row[2],
                           "kind": row[3], "ranges": json.loads(row[4]),
                           "severity": row[5], "withdrawn_day": row[6]})
        return result

    def advisory_events_for_ids(self, advisory_ids):
        wanted = set(advisory_ids)
        if not wanted:
            return []
        return [ev for ev in self.advisory_events_list() if ev["advisory_id"] in wanted]

    # ---- deployments / scans / changes ------------------------------------------------

    def deployment_exists(self, deployment_id):
        return self.conn.execute(
            "SELECT 1 FROM deployments WHERE deployment_id=?",
            (deployment_id,)).fetchone() is not None

    def get_deployment(self, deployment_id):
        row = self.conn.execute(
            "SELECT deployment_id, team_id, criticality, windows, packages, last_scan_day "
            "FROM deployments WHERE deployment_id=?", (deployment_id,)).fetchone()
        return _row_deployment(row) if row else None

    def list_deployments(self):
        return [
            _row_deployment(row)
            for row in self.conn.execute(
                "SELECT deployment_id, team_id, criticality, windows, packages, last_scan_day "
                "FROM deployments ORDER BY deployment_id")]

    def apply_change(self, deployment_id, day, criticality, windows):
        if criticality is not None and windows is not None:
            self.conn.execute(
                "UPDATE deployments SET criticality=?, windows=? WHERE deployment_id=?",
                (criticality, response_json(windows), deployment_id))
        elif criticality is not None:
            self.conn.execute(
                "UPDATE deployments SET criticality=? WHERE deployment_id=?",
                (criticality, deployment_id))
        elif windows is not None:
            self.conn.execute(
                "UPDATE deployments SET windows=? WHERE deployment_id=?",
                (response_json(windows), deployment_id))

    def add_scan(self, deployment_id, day, entries, accept_seq=0):
        ordered = sorted(entries, key=lambda item: (item["ecosystem"], item["package"]))
        self.conn.execute(
            "INSERT INTO scans(deployment_id, day, packages, accept_seq) "
            "VALUES(?,?,?,?)",
            (deployment_id, day, response_json(ordered), accept_seq))
        latest = self.conn.execute(
            "SELECT day, packages FROM scans WHERE deployment_id=? "
            "ORDER BY day DESC, accept_seq DESC LIMIT 1", (deployment_id,)).fetchone()
        last = self.conn.execute(
            "SELECT MAX(day) FROM scans WHERE deployment_id=?", (deployment_id,)).fetchone()
        packages_nested = canonical_nested_packages(entries_to_nested(json.loads(latest[1])))
        self.conn.execute(
            "UPDATE deployments SET packages=?, last_scan_day=? WHERE deployment_id=?",
            (response_json(packages_nested), last[0], deployment_id))

    def add_change(self, deployment_id, day, criticality, windows, accept_seq=0):
        self.conn.execute(
            "INSERT INTO changes(deployment_id, day, criticality, windows, accept_seq) "
            "VALUES(?,?,?,?,?)",
            (deployment_id, day, criticality,
             None if windows is None else response_json(windows), accept_seq))

    def deployment_state_as_of(self, day, cutoff=None):
        """Reconstruct each deployment as it stood at the end of day `day`."""
        scan_cut = self.baseline_scan_count()
        change_cut = self.baseline_change_count()
        states = {}
        for row in self.conn.execute(
                "SELECT deployment_id, criticality, windows, packages, last_scan_day "
                "FROM baseline_deployments ORDER BY deployment_id"):
            states[row[0]] = {
                "criticality": row[1],
                "windows": json.loads(row[2]),
                "packages": json.loads(row[3]),
                "last_scan_day": row[4],
            }
        for row in self.conn.execute(
                "SELECT deployment_id, day, criticality, windows, accept_seq, seq "
                "FROM changes ORDER BY day, accept_seq, seq"):
            if row[5] <= change_cut or row[1] > day:
                continue
            if cutoff is not None and row[4] >= cutoff:
                continue
            state = states.get(row[0])
            if state is None:
                continue
            if row[2] is not None:
                state["criticality"] = row[2]
            if row[3] is not None:
                state["windows"] = json.loads(row[3])
        for row in self.conn.execute(
                "SELECT deployment_id, day, packages, accept_seq, seq FROM scans "
                "ORDER BY day, accept_seq, seq"):
            if row[4] <= scan_cut or row[1] > day:
                continue
            if cutoff is not None and row[3] >= cutoff:
                continue
            state = states.get(row[0])
            if state is None:
                continue
            state["packages"] = entries_to_nested(json.loads(row[2]))
            state["last_scan_day"] = row[1]
        return states

    def scans_for_deployment(self, deployment_id):
        return [
            {"day": row[1], "packages": json.loads(row[2]), "accept_seq": row[3]}
            for row in self.conn.execute(
                "SELECT deployment_id, day, packages, accept_seq FROM scans "
                "WHERE deployment_id=? ORDER BY day, accept_seq", (deployment_id,))]

    # ---- exposures --------------------------------------------------------------------

    def exposure_exists_open(self, deployment_id, advisory_id):
        return self.conn.execute(
            "SELECT 1 FROM exposures WHERE deployment_id=? AND advisory_id=? "
            "AND closed_day IS NULL", (deployment_id, advisory_id)).fetchone() is not None

    def open_exposures_for_deployment(self, deployment_id):
        return [
            {"seq": row[0], "deployment_id": row[1], "advisory_id": row[2],
             "ecosystem": row[3], "package": row[4], "opened_day": row[5],
             "closed_day": None}
            for row in self.conn.execute(
                "SELECT seq, deployment_id, advisory_id, ecosystem, package, opened_day, "
                "closed_day FROM exposures WHERE deployment_id=? AND closed_day IS NULL "
                "ORDER BY advisory_id", (deployment_id,))]

    def open_exposures_for_advisory(self, advisory_id):
        return [
            {"seq": row[0], "deployment_id": row[1], "advisory_id": row[2],
             "ecosystem": row[3], "package": row[4], "opened_day": row[5],
             "closed_day": None}
            for row in self.conn.execute(
                "SELECT seq, deployment_id, advisory_id, ecosystem, package, opened_day, "
                "closed_day FROM exposures WHERE advisory_id=? AND closed_day IS NULL",
                (advisory_id,))]

    def exposure_rows_for_deployment(self, deployment_id):
        return [
            {"deployment_id": row[0], "advisory_id": row[1], "ecosystem": row[2],
             "package": row[3], "opened_day": row[4], "closed_day": row[5]}
            for row in self.conn.execute(
                "SELECT deployment_id, advisory_id, ecosystem, package, opened_day, "
                "closed_day FROM exposures WHERE deployment_id=? ORDER BY seq",
                (deployment_id,))]

    def replace_deployment_exposures(self, deployment_id, rows):
        self.conn.execute("DELETE FROM exposures WHERE deployment_id=?", (deployment_id,))
        self.conn.executemany(
            "INSERT INTO exposures(deployment_id, advisory_id, ecosystem, package, "
            "opened_day, closed_day) VALUES(?,?,?,?,?,?)",
            [(deployment_id, row["advisory_id"], row["ecosystem"], row["package"],
              row["opened_day"], row.get("closed_day")) for row in rows])

    def open_exposure_rows_live(self):
        return [
            {"deployment_id": row[0], "advisory_id": row[1], "ecosystem": row[2],
             "package": row[3], "opened_day": row[4]}
            for row in self.conn.execute(
                "SELECT deployment_id, advisory_id, ecosystem, package, opened_day "
                "FROM exposures WHERE closed_day IS NULL ORDER BY deployment_id, advisory_id")]

    def iter_live_open_exposure_rows(self):
        return self.conn.execute(
            "SELECT deployment_id, advisory_id, opened_day FROM exposures "
            "WHERE closed_day IS NULL ORDER BY deployment_id, advisory_id")

    def iter_open_exposure_rows_at(self, day):
        return self.conn.execute(
            "SELECT deployment_id, advisory_id, opened_day FROM exposures "
            "WHERE opened_day <= ? AND (closed_day IS NULL OR closed_day > ?) "
            "ORDER BY deployment_id, advisory_id", (day, day))

    def iter_planner_exposures(self, day):
        return self.conn.execute(
            "SELECT e.deployment_id, e.advisory_id, e.ecosystem, e.package, "
            "e.opened_day, a.severity FROM exposures e "
            "JOIN advisories a ON a.advisory_id = e.advisory_id "
            "WHERE e.closed_day IS NULL AND "
            "(a.withdrawn_day IS NULL OR a.withdrawn_day > ?)", (day,))

    def iter_planner_exposure_groups(self):
        return self.conn.execute(
            "SELECT deployment_id, ecosystem, package, opened_day, "
            "group_concat(advisory_id, ',') FROM exposures "
            "WHERE closed_day IS NULL "
            "GROUP BY deployment_id, ecosystem, package, opened_day")

    def open_exposure_rows_at(self, day, cutoff=None):
        return [
            {"deployment_id": row[0], "advisory_id": row[1], "ecosystem": row[2],
             "package": row[3], "opened_day": row[4]}
            for row in self.conn.execute(
                "SELECT deployment_id, advisory_id, ecosystem, package, opened_day "
                "FROM exposures WHERE opened_day <= ? AND "
                "(closed_day IS NULL OR closed_day > ?) "
                "ORDER BY deployment_id, advisory_id", (day, day))]

    def add_exposure(self, deployment_id, advisory_id, ecosystem, package,
                     opened_day, closed_day=None):
        self.conn.execute(
            "INSERT INTO exposures(deployment_id, advisory_id, ecosystem, package, "
            "opened_day, closed_day) VALUES(?,?,?,?,?,?)",
            (deployment_id, advisory_id, ecosystem, package, opened_day, closed_day))

    def close_exposure(self, seq, day):
        self.conn.execute("UPDATE exposures SET closed_day=? WHERE seq=?", (day, seq))

    def query_open_exposures(self, team_id, deployment_id, after, limit, ecosystem=None,
                             as_of=None):
        where = []
        params = []
        if as_of is None:
            where.append("e.closed_day IS NULL")
        else:
            where.append("e.opened_day <= ?")
            where.append("(e.closed_day IS NULL OR e.closed_day > ?)")
            params.extend([as_of, as_of])
        if team_id is not None:
            where.append("d.team_id = ?")
            params.append(team_id)
        if deployment_id is not None:
            where.append("e.deployment_id = ?")
            params.append(deployment_id)
        if ecosystem is not None:
            where.append("e.ecosystem = ?")
            params.append(ecosystem)
        if after is not None:
            where.append("(e.deployment_id > ? OR (e.deployment_id = ? AND e.advisory_id > ?))")
            params.extend([after[0], after[0], after[1]])
        sql = (
            "SELECT e.deployment_id, e.advisory_id, e.ecosystem, e.package, e.opened_day "
            "FROM exposures e JOIN deployments d ON d.deployment_id = e.deployment_id "
            "WHERE " + " AND ".join(where) +
            " ORDER BY e.deployment_id, e.advisory_id LIMIT ?")
        params.append(limit + 1)
        return self.conn.execute(sql, tuple(params)).fetchall()

    # ---- acceptances ------------------------------------------------------------------

    def add_acceptance(self, accept_seq, deployment_id, advisory_id, from_day, until_day):
        self.conn.execute(
            "INSERT INTO acceptances(accept_seq, deployment_id, advisory_id, from_day, "
            "until_day) VALUES(?,?,?,?,?)",
            (accept_seq, deployment_id, advisory_id, from_day, until_day))

    def list_acceptances(self, cutoff=None):
        rows = self.conn.execute(
            "SELECT accept_seq, deployment_id, advisory_id, from_day, until_day "
            "FROM acceptances ORDER BY seq")
        result = []
        for row in rows:
            if cutoff is not None and row[0] >= cutoff:
                continue
            result.append({"accept_seq": row[0], "deployment_id": row[1],
                           "advisory_id": row[2], "from": row[3], "until": row[4]})
        return result

    # ---- plans ------------------------------------------------------------------------

    def plan_exists(self, day):
        return self.conn.execute(
            "SELECT 1 FROM plans WHERE day=?", (day,)).fetchone() is not None

    def add_plan(self, day, slots, upgrades):
        self.conn.execute(
            "INSERT INTO plans(day, slots, upgrades) VALUES(?,?,?)",
            (day, slots, response_json(upgrades)))

    # ---- idempotency ------------------------------------------------------------------

    def get_idempotency(self, caller, key):
        row = self.conn.execute(
            "SELECT path, body, status, response FROM idempotency WHERE caller=? AND key=?",
            (caller, key)).fetchone()
        if not row:
            return None
        return {"path": row[0], "body": row[1], "status": row[2], "response": row[3]}

    def put_idempotency(self, caller, key, path, canonical_body, status, response_text):
        self.conn.execute(
            "INSERT OR REPLACE INTO idempotency(caller, key, path, body, status, response) "
            "VALUES(?,?,?,?,?,?)",
            (caller, key, path, canonical_body, status, response_text))


    # ---- event queries -----------------------------------------------------------------

    def scans_until(self, day, cutoff):
        result = []
        for row in self.conn.execute(
                "SELECT deployment_id, day, packages, accept_seq FROM scans "
                "WHERE day <= ? AND accept_seq < ? ORDER BY day, accept_seq",
                (day, cutoff)):
            result.append({
                "deployment_id": row[0], "day": row[1],
                "packages": json.loads(row[2]),
                "packages_nested": entries_to_nested(json.loads(row[2])),
                "accept_seq": row[3],
            })
        return result

    def advisory_events_timeline(self, day, cutoff):
        result = []
        for row in self.conn.execute(
                "SELECT ev.accept_seq, ev.advisory_id, ev.day, ev.kind, ev.ranges, "
                "ev.severity, ev.withdrawn_day, a.ecosystem, a.package "
                "FROM advisory_events ev JOIN advisories a "
                "ON a.advisory_id = ev.advisory_id "
                "WHERE ev.day <= ? AND ev.accept_seq < ? "
                "ORDER BY ev.day, ev.accept_seq", (day, cutoff)):
            result.append({
                "accept_seq": row[0], "advisory_id": row[1], "day": row[2],
                "kind": row[3], "ranges": json.loads(row[4]), "severity": row[5],
                "withdrawn_day": row[6], "ecosystem": row[7], "package": row[8],
            })
        return result


# ---- export document validation -------------------------------------------------------

def _is_hex64(value):
    return _is_str(value) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _state_for_import(document):
    if not _exact(document, ("format", "checksum", "state")):
        raise ValueError("bad document shape")
    if not _is_hex64(document["checksum"]):
        raise ValueError("bad checksum")
    state = document["state"]
    if type(state) is not dict:
        raise ValueError("bad state")
    expected = hashlib.sha256(canonical_json(state).encode("utf-8")).hexdigest()
    if document["checksum"] != expected:
        raise ValueError("checksum mismatch")
    document_format = document["format"]
    if document_format == EXPORT_FORMAT:
        _validate_state_v4(state)
        return state
    if document_format == EXPORT_FORMAT_V3:
        _validate_state_v3(state)
        converted = _convert_v3_to_v4(state)
        _validate_state_v4(converted)
        return converted
    if document_format == EXPORT_FORMAT_V2:
        _validate_state_v2(state)
        v3 = _convert_v2_to_v3(state)
        _validate_state_v3(v3)
        converted = _convert_v3_to_v4(v3)
        _validate_state_v4(converted)
        return converted
    if document_format == EXPORT_FORMAT_V1:
        _validate_state_v1(state)
        v2 = _convert_v1_to_v2(state)
        _validate_state_v2(v2)
        v3 = _convert_v2_to_v3(v2)
        _validate_state_v3(v3)
        converted = _convert_v3_to_v4(v3)
        _validate_state_v4(converted)
        return converted
    raise ValueError("unknown format")


def _validate_tokens_and_teams(state):
    team_ids = set()
    for team in state["teams"]:
        if not _exact(team, ("team_id",)) or not _valid_id(team["team_id"]):
            raise ValueError("bad team")
        if team["team_id"] in team_ids:
            raise ValueError("duplicate team")
        team_ids.add(team["team_id"])

    token_set = set()
    current_callers = {}
    for tok in state["tokens"]:
        if not _exact(tok, ("token", "kind", "team_id", "current", "issued_day")):
            raise ValueError("bad token")
        if not _is_str(tok["token"]) or not tok["token"]:
            raise ValueError("bad token value")
        if tok["token"] in token_set:
            raise ValueError("duplicate token")
        token_set.add(tok["token"])
        if tok["kind"] not in ("feed", "scanner", "ops", "team"):
            raise ValueError("bad token kind")
        if not _is_int(tok["issued_day"]) or tok["issued_day"] < 0:
            raise ValueError("bad issued_day")
        if type(tok["current"]) is not bool:
            raise ValueError("bad current")
        if tok["kind"] == "team":
            if not _valid_id(tok["team_id"]) or tok["team_id"] not in team_ids:
                raise ValueError("bad token team")
            caller = "team:" + tok["team_id"]
        else:
            if tok["team_id"] is not None:
                raise ValueError("bad token team")
            caller = tok["kind"]
        if tok["current"]:
            if caller in current_callers:
                raise ValueError("duplicate current token")
            current_callers[caller] = tok["token"]
    if state["tokens"]:
        wanted = {"feed", "scanner", "ops"} | {"team:" + t for t in team_ids}
        if set(current_callers) != wanted:
            raise ValueError("missing current token")
    return current_callers


def _validate_idempotency(state, current_callers):
    idem_keys = set()
    for row in state["idempotency"]:
        if not _exact(row, ("caller", "key", "path", "body", "status", "response")):
            raise ValueError("bad idempotency row")
        if not _is_str(row["caller"]) or not _is_str(row["key"]) or not row["key"]:
            raise ValueError("bad idempotency key")
        if row["caller"] not in current_callers:
            raise ValueError("bad idempotency caller")
        if not _is_str(row["path"]) or not _is_str(row["body"]) or not _is_str(row["response"]):
            raise ValueError("bad idempotency strings")
        if not _is_int(row["status"]):
            raise ValueError("bad idempotency status")
        try:
            json.loads(row["body"])
            json.loads(row["response"])
        except (ValueError, TypeError):
            raise ValueError("bad idempotency json") from None
        pair = (row["caller"], row["key"])
        if pair in idem_keys:
            raise ValueError("duplicate idempotency")
        idem_keys.add(pair)


def _valid_requires(ecosystem, requires, own_package):
    if type(requires) is not list or len(requires) > 10:
        return False
    seen = set()
    for req in requires:
        if not _exact(req, ("package", "range")):
            return False
        package = req["package"]
        if not _valid_package(package) or package == own_package or package in seen:
            return False
        seen.add(package)
        rng = req["range"]
        if not _exact(rng, ("introduced", "fixed")):
            return False
        introduced, fixed = rng["introduced"], rng["fixed"]
        if introduced is not None and not _valid_version_text(ecosystem, introduced):
            return False
        if fixed is not None and not _valid_version_text(ecosystem, fixed):
            return False
        if introduced is not None and fixed is not None:
            if versions.parse_version(ecosystem, introduced) >= \
                    versions.parse_version(ecosystem, fixed):
                return False
    return True


V2_STATE_KEYS = ("highest_day", "teams", "tokens", "deployments", "releases",
                 "advisories", "scans", "changes", "exposures", "plans", "yanks",
                 "freezes", "idempotency")
V3_STATE_KEYS = V2_STATE_KEYS + ("baseline_deployments", "history")
V4_STATE_KEYS = ("highest_day", "history", "teams", "tokens", "deployments",
                 "baseline_deployments", "releases", "advisories", "advisory_events",
                 "scans", "changes", "exposures", "acceptances", "plans", "yanks",
                 "freezes", "idempotency", "accepted_requests")


def _validate_state_v4(state):
    if type(state) is not dict or set(state.keys()) != set(V4_STATE_KEYS):
        raise ValueError("bad state keys")
    history = state["history"]
    if not _exact(history, ("as_of_floor", "known_floor", "scan_floor",
                            "baseline_scan_count", "baseline_change_count",
                            "accept_counter")):
        raise ValueError("bad history")
    for name in history:
        if not _is_int(history[name]) or history[name] < 0:
            raise ValueError("bad history value")
    if not _is_int(state["highest_day"]) or state["highest_day"] < 0:
        raise ValueError("bad highest_day")
    for floor in ("as_of_floor", "known_floor", "scan_floor"):
        if history[floor] > state["highest_day"]:
            raise ValueError("bad floor")
    for name in ("scans", "changes", "releases", "baseline_deployments", "deployments",
                 "advisories", "advisory_events", "exposures", "acceptances", "plans",
                 "yanks", "freezes", "teams", "tokens", "idempotency",
                 "accepted_requests"):
        if type(state[name]) is not list:
            raise ValueError("bad lists")
    if history["baseline_scan_count"] > len(state["scans"]):
        raise ValueError("bad baseline_scan_count")
    if history["baseline_change_count"] > len(state["changes"]):
        raise ValueError("bad baseline_change_count")

    current_callers = _validate_tokens_and_teams(state)
    team_ids = {team["team_id"] for team in state["teams"]}

    release_by_package = {}
    release_seqs = set()
    for rel in state["releases"]:
        if not _exact(rel, ("ecosystem", "package", "version", "day", "requires",
                            "accept_seq")):
            raise ValueError("bad release")
        eco = rel["ecosystem"]
        if not _valid_ecosystem(eco) or not _valid_package(rel["package"]):
            raise ValueError("bad release value")
        if not _valid_requires(eco, rel["requires"], rel["package"]):
            raise ValueError("bad release requires")
        if not _valid_version_text(eco, rel["version"]):
            raise ValueError("bad release version")
        if not _is_int(rel["day"]) or rel["day"] < 0:
            raise ValueError("bad release day")
        if not _is_int(rel["accept_seq"]) or rel["accept_seq"] < 1:
            raise ValueError("bad release accept_seq")
        key = versions.parse_version(eco, rel["version"])
        bucket = release_by_package.setdefault((eco, rel["package"]), {})
        if key in bucket:
            raise ValueError("duplicate release")
        bucket[key] = rel["version"]

    deployment_ids = {}
    for dep in state["deployments"]:
        if not _exact(dep, ("deployment_id", "team_id", "criticality", "windows",
                            "packages", "last_scan_day")):
            raise ValueError("bad deployment")
        if not _valid_id(dep["deployment_id"]) or dep["deployment_id"] in deployment_ids:
            raise ValueError("bad deployment id")
        if not _valid_id(dep["team_id"]) or dep["team_id"] not in team_ids:
            raise ValueError("bad deployment team")
        if not _is_int(dep["criticality"]) or not (1 <= dep["criticality"] <= 5):
            raise ValueError("bad deployment criticality")
        if not _valid_windows(dep["windows"]):
            raise ValueError("bad deployment windows")
        if type(dep["packages"]) is not dict:
            raise ValueError("bad deployment packages")
        for eco, packages in dep["packages"].items():
            if not _valid_ecosystem(eco) or type(packages) is not dict or not packages:
                raise ValueError("bad deployment packages ecosystem")
            for package, version in packages.items():
                if not _valid_package(package) or not _valid_version_text(eco, version):
                    raise ValueError("bad deployment package")
                key = versions.parse_version(eco, version)
                if key not in release_by_package.get((eco, package), {}):
                    raise ValueError("unreleased deployment package")
        last = dep["last_scan_day"]
        if last is not None and (not _is_int(last) or last < 0):
            raise ValueError("bad last_scan_day")
        if dep["packages"] and last is None:
            raise ValueError("packages without scan")
        deployment_ids[dep["deployment_id"]] = dep["team_id"]

    baseline_ids = set()
    for dep in state["baseline_deployments"]:
        if not _exact(dep, ("deployment_id", "criticality", "windows", "packages",
                            "last_scan_day")):
            raise ValueError("bad baseline deployment")
        if not _valid_id(dep["deployment_id"]) or dep["deployment_id"] in baseline_ids:
            raise ValueError("bad baseline deployment id")
        if dep["deployment_id"] not in deployment_ids:
            raise ValueError("baseline deployment not in deployments")
        baseline_ids.add(dep["deployment_id"])
        if not _is_int(dep["criticality"]) or not (1 <= dep["criticality"] <= 5):
            raise ValueError("bad baseline criticality")
        if not _valid_windows(dep["windows"]):
            raise ValueError("bad baseline windows")
        if type(dep["packages"]) is not dict:
            raise ValueError("bad baseline packages")
        for eco, packages in dep["packages"].items():
            if not _valid_ecosystem(eco) or type(packages) is not dict or not packages:
                raise ValueError("bad baseline packages ecosystem")
            for package, version in packages.items():
                if not _valid_package(package) or not _valid_version_text(eco, version):
                    raise ValueError("bad baseline package")
                if versions.parse_version(eco, version) not in \
                        release_by_package.get((eco, package), set()):
                    raise ValueError("unreleased baseline package")
        last = dep["last_scan_day"]
        if last is not None and (not _is_int(last) or last < 0):
            raise ValueError("bad baseline last_scan_day")
        if dep["packages"] and last is None:
            raise ValueError("baseline packages without scan")
    if baseline_ids != set(deployment_ids):
        raise ValueError("missing baseline deployment")

    advisory_by_id = {}
    for adv in state["advisories"]:
        if not _exact(adv, ("advisory_id", "ecosystem", "package", "ranges", "severity",
                            "likelihood", "published_day", "exploited_day",
                            "amended_day", "withdrawn_day", "published_accept_seq",
                            "exploit_accept_seq")):
            raise ValueError("bad advisory")
        if not _valid_id(adv["advisory_id"]) or adv["advisory_id"] in advisory_by_id:
            raise ValueError("bad advisory id")
        eco = adv["ecosystem"]
        if not _valid_ecosystem(eco) or not _valid_package(adv["package"]):
            raise ValueError("bad advisory package")
        if not _valid_ranges(eco, adv["ranges"]):
            raise ValueError("bad advisory ranges")
        if not _is_int(adv["severity"]) or not (0 <= adv["severity"] <= 100):
            raise ValueError("bad severity")
        if not _is_int(adv["likelihood"]) or not (0 <= adv["likelihood"] <= 1000):
            raise ValueError("bad likelihood")
        if not _is_int(adv["published_day"]) or adv["published_day"] < 0:
            raise ValueError("bad published_day")
        if adv["exploited_day"] is not None and (
                not _is_int(adv["exploited_day"]) or adv["exploited_day"] < 0):
            raise ValueError("bad exploited_day")
        for name in ("amended_day", "withdrawn_day"):
            if adv[name] is not None and (not _is_int(adv[name]) or adv[name] < 0):
                raise ValueError("bad " + name)
        if adv["withdrawn_day"] is not None and adv["amended_day"] is not None and \
                adv["amended_day"] > adv["withdrawn_day"]:
            raise ValueError("amendment after withdrawal")
        if not _is_int(adv["published_accept_seq"]) or adv["published_accept_seq"] < 1:
            raise ValueError("bad published_accept_seq")
        if adv["exploit_accept_seq"] is not None and (
                not _is_int(adv["exploit_accept_seq"]) or adv["exploit_accept_seq"] < 1):
            raise ValueError("bad exploit_accept_seq")
        if (adv["exploited_day"] is None) != (adv["exploit_accept_seq"] is None):
            raise ValueError("exploit fields mismatch")
        advisory_by_id[adv["advisory_id"]] = adv

    event_seqs = set()
    publish_seen = set()
    for ev in state["advisory_events"]:
        if not _exact(ev, ("accept_seq", "advisory_id", "day", "kind", "ranges",
                           "severity", "withdrawn_day")):
            raise ValueError("bad advisory event")
        if not _is_int(ev["accept_seq"]) or ev["accept_seq"] < 1 or \
                ev["accept_seq"] in event_seqs:
            raise ValueError("bad advisory event seq")
        event_seqs.add(ev["accept_seq"])
        adv = advisory_by_id.get(ev["advisory_id"])
        if adv is None:
            raise ValueError("bad advisory event advisory")
        if ev["kind"] not in ("publish", "amendment", "withdrawal"):
            raise ValueError("bad advisory event kind")
        if not _is_int(ev["day"]) or ev["day"] < 0:
            raise ValueError("bad advisory event day")
        if not _valid_ranges(adv["ecosystem"], ev["ranges"]):
            raise ValueError("bad advisory event ranges")
        if not _is_int(ev["severity"]) or not (0 <= ev["severity"] <= 100):
            raise ValueError("bad advisory event severity")
        if ev["kind"] == "publish":
            if ev["day"] != adv["published_day"] or ev["accept_seq"] != \
                    adv["published_accept_seq"] or ev["withdrawn_day"] is not None:
                raise ValueError("bad publish event")
            if ev["advisory_id"] in publish_seen:
                raise ValueError("duplicate publish")
            publish_seen.add(ev["advisory_id"])
        elif ev["kind"] == "amendment":
            if ev["withdrawn_day"] is not None:
                raise ValueError("bad amendment event")
        else:
            if ev["withdrawn_day"] is None or ev["withdrawn_day"] != adv["withdrawn_day"]:
                raise ValueError("bad withdrawal event")
    if publish_seen != set(advisory_by_id):
        raise ValueError("missing publish event")
    events_by_adv = {}
    for ev in state["advisory_events"]:
        events_by_adv.setdefault(ev["advisory_id"], []).append(ev)
    for adv_id, adv in advisory_by_id.items():
        evs = sorted(events_by_adv.get(adv_id, ()), key=lambda e: e["accept_seq"])
        if not evs or evs[0]["kind"] != "publish":
            raise ValueError("bad advisory history")
        if evs[0]["accept_seq"] != adv["published_accept_seq"] or \
                evs[0]["day"] != adv["published_day"]:
            raise ValueError("bad advisory publish history")
        prev_day = evs[0]["day"]
        saw_withdrawal = False
        last_amendment = None
        for ev in evs:
            if ev["day"] < prev_day:
                raise ValueError("non-chronological advisory history")
            prev_day = ev["day"]
            if ev["kind"] == "amendment":
                if saw_withdrawal:
                    raise ValueError("amendment after withdrawal")
                last_amendment = ev["day"]
            if ev["kind"] == "withdrawal":
                if saw_withdrawal:
                    raise ValueError("duplicate withdrawal")
                saw_withdrawal = True
        last = evs[-1]
        if last["ranges"] != adv["ranges"] or last["severity"] != adv["severity"]:
            raise ValueError("advisory history state mismatch")
        if last["withdrawn_day"] != adv["withdrawn_day"]:
            raise ValueError("advisory withdrawal mismatch")
        if last_amendment != adv["amended_day"]:
            raise ValueError("advisory amendment day mismatch")
        if adv["withdrawn_day"] is not None and last["kind"] != "withdrawal":
            raise ValueError("missing withdrawal event")
        if adv["withdrawn_day"] is None and last["kind"] == "withdrawal":
            raise ValueError("unexpected withdrawal event")

    scan_seqs = set()
    for scan in state["scans"]:
        if not _exact(scan, ("deployment_id", "day", "packages", "accept_seq")):
            raise ValueError("bad scan")
        if not _valid_id(scan["deployment_id"]) or scan["deployment_id"] not in deployment_ids:
            raise ValueError("bad scan deployment")
        if not _is_int(scan["day"]) or scan["day"] < 0:
            raise ValueError("bad scan day")
        if not _is_int(scan["accept_seq"]) or scan["accept_seq"] < 1 or \
                scan["accept_seq"] in scan_seqs:
            raise ValueError("bad scan accept_seq")
        scan_seqs.add(scan["accept_seq"])
        if type(scan["packages"]) is not list:
            raise ValueError("bad scan packages")
        seen_packages = set()
        for item in scan["packages"]:
            if not _exact(item, ("ecosystem", "package", "version")):
                raise ValueError("bad scan package")
            eco = item["ecosystem"]
            if not _valid_ecosystem(eco) or not _valid_package(item["package"]):
                raise ValueError("bad scan package value")
            if not _valid_version_text(eco, item["version"]):
                raise ValueError("bad scan version value")
            pair = (eco, item["package"])
            if pair in seen_packages:
                raise ValueError("duplicate scan package")
            seen_packages.add(pair)
            key = versions.parse_version(eco, item["version"])
            if key not in release_by_package.get(pair, {}):
                raise ValueError("unreleased scan package")

    change_seqs = set()
    for chg in state["changes"]:
        if not _exact(chg, ("deployment_id", "day", "criticality", "windows",
                            "accept_seq")):
            raise ValueError("bad change")
        if not _valid_id(chg["deployment_id"]) or chg["deployment_id"] not in deployment_ids:
            raise ValueError("bad change deployment")
        if not _is_int(chg["day"]) or chg["day"] < 0:
            raise ValueError("bad change day")
        if not _is_int(chg["accept_seq"]) or chg["accept_seq"] < 1 or \
                chg["accept_seq"] in change_seqs:
            raise ValueError("bad change accept_seq")
        change_seqs.add(chg["accept_seq"])
        if chg["criticality"] is None and chg["windows"] is None:
            raise ValueError("empty change")
        if chg["criticality"] is not None and (
                not _is_int(chg["criticality"]) or not (1 <= chg["criticality"] <= 5)):
            raise ValueError("bad change criticality")
        if chg["windows"] is not None and not _valid_windows(chg["windows"]):
            raise ValueError("bad change windows")

    open_pairs = set()
    for exp in state["exposures"]:
        if not _exact(exp, ("deployment_id", "advisory_id", "ecosystem", "package",
                            "opened_day", "closed_day")):
            raise ValueError("bad exposure")
        if not _valid_id(exp["deployment_id"]) or exp["deployment_id"] not in deployment_ids:
            raise ValueError("bad exposure deployment")
        adv = advisory_by_id.get(exp["advisory_id"])
        if adv is None or not _valid_id(exp["advisory_id"]):
            raise ValueError("bad exposure advisory")
        eco = adv["ecosystem"]
        if exp["ecosystem"] != eco or exp["package"] != adv["package"]:
            raise ValueError("bad exposure package or ecosystem")
        if not _is_int(exp["opened_day"]) or exp["opened_day"] < 0:
            raise ValueError("bad opened_day")
        if exp["closed_day"] is not None and (
                not _is_int(exp["closed_day"]) or exp["closed_day"] < exp["opened_day"]):
            raise ValueError("bad closed_day")
        if exp["closed_day"] is None:
            pair = (exp["deployment_id"], exp["advisory_id"])
            if pair in open_pairs:
                raise ValueError("duplicate open exposure")
            open_pairs.add(pair)

    acc_seqs = set()
    for acc in state["acceptances"]:
        if not _exact(acc, ("accept_seq", "deployment_id", "advisory_id", "from",
                            "until")):
            raise ValueError("bad acceptance")
        if not _is_int(acc["accept_seq"]) or acc["accept_seq"] < 1 or \
                acc["accept_seq"] in acc_seqs:
            raise ValueError("bad acceptance seq")
        acc_seqs.add(acc["accept_seq"])
        if not _valid_id(acc["deployment_id"]) or \
                acc["deployment_id"] not in deployment_ids:
            raise ValueError("bad acceptance deployment")
        if not _valid_id(acc["advisory_id"]) or acc["advisory_id"] not in advisory_by_id:
            raise ValueError("bad acceptance advisory")
        if not _is_int(acc["from"]) or acc["from"] < 0 or not _is_int(acc["until"]):
            raise ValueError("bad acceptance days")
        if acc["until"] < acc["from"]:
            raise ValueError("bad acceptance range")

    plan_days = set()
    for plan in state["plans"]:
        if not _exact(plan, ("day", "slots", "upgrades")):
            raise ValueError("bad plan")
        if not _is_int(plan["day"]) or plan["day"] < 0 or plan["day"] in plan_days:
            raise ValueError("bad plan day")
        plan_days.add(plan["day"])
        if not _is_int(plan["slots"]) or not (0 <= plan["slots"] <= 1000):
            raise ValueError("bad plan slots")
        if type(plan["upgrades"]) is not list:
            raise ValueError("bad plan upgrades")
        seen_upgrade = set()
        for upg in plan["upgrades"]:
            if not _exact(upg, ("deployment_id", "ecosystem", "package", "version")):
                raise ValueError("bad upgrade")
            if not _valid_id(upg["deployment_id"]) or upg["deployment_id"] not in deployment_ids:
                raise ValueError("bad upgrade deployment")
            eco = upg["ecosystem"]
            if not _valid_ecosystem(eco) or not _valid_package(upg["package"]):
                raise ValueError("bad upgrade value")
            if not _valid_version_text(eco, upg["version"]):
                raise ValueError("bad upgrade version")
            bucket = release_by_package.get((eco, upg["package"]), {})
            key = versions.parse_version(eco, upg["version"])
            if bucket.get(key) != upg["version"]:
                raise ValueError("unreleased upgrade")
            pair = (upg["deployment_id"], eco, upg["package"])
            if pair in seen_upgrade:
                raise ValueError("duplicate upgrade")
            seen_upgrade.add(pair)

    seen_yanks = set()
    for yank in state["yanks"]:
        if not _exact(yank, ("ecosystem", "package", "version", "day")):
            raise ValueError("bad yank")
        eco = yank["ecosystem"]
        if not _valid_ecosystem(eco) or not _valid_package(yank["package"]):
            raise ValueError("bad yank value")
        if not _valid_version_text(eco, yank["version"]):
            raise ValueError("bad yank version")
        if not _is_int(yank["day"]) or yank["day"] < 0:
            raise ValueError("bad yank day")
        bucket = release_by_package.get((eco, yank["package"]), {})
        key = versions.parse_version(eco, yank["version"])
        if bucket.get(key) != yank["version"]:
            raise ValueError("yank is not a released version")
        pair = (eco, yank["package"], key)
        if pair in seen_yanks:
            raise ValueError("duplicate yank")
        seen_yanks.add(pair)

    for freeze in state["freezes"]:
        if not _exact(freeze, ("deployment_id", "from", "until", "day")):
            raise ValueError("bad freeze")
        if not _valid_id(freeze["deployment_id"]) or \
                freeze["deployment_id"] not in deployment_ids:
            raise ValueError("bad freeze deployment")
        for name in ("from", "until", "day"):
            if not _is_int(freeze[name]) or freeze[name] < 0:
                raise ValueError("bad freeze day")
        if freeze["from"] < freeze["day"] or freeze["until"] < freeze["from"]:
            raise ValueError("bad freeze range")

    req_seqs = set()
    for row in state["accepted_requests"]:
        if not _exact(row, ("seq", "day", "kind")):
            raise ValueError("bad accepted request")
        if not _is_int(row["seq"]) or row["seq"] < 1 or row["seq"] in req_seqs:
            raise ValueError("bad accepted request seq")
        req_seqs.add(row["seq"])
        if not _is_int(row["day"]) or row["day"] < 0:
            raise ValueError("bad accepted request day")
        if not _is_str(row["kind"]) or not row["kind"]:
            raise ValueError("bad accepted request kind")
    max_seq = 0
    for seq in (event_seqs | set(r["seq"] for r in state["accepted_requests"]) |
                set(r["accept_seq"] for r in state["scans"]) |
                set(r["accept_seq"] for r in state["changes"]) |
                set(r["accept_seq"] for r in state["releases"]) |
                acc_seqs):
        if seq > max_seq:
            max_seq = seq
    if history["accept_counter"] < max_seq:
        raise ValueError("bad accept_counter")
    _validate_idempotency(state, current_callers)


# ---- legacy state validation (stages 1-3) ---------------------------------------------

def _validate_state_v3(state):
    if type(state) is not dict or set(state.keys()) != set(V3_STATE_KEYS):
        raise ValueError("bad state keys")
    history = state["history"]
    if not _exact(history, ("as_of_floor", "baseline_scan_count",
                            "baseline_change_count")):
        raise ValueError("bad history")
    for name in ("as_of_floor", "baseline_scan_count", "baseline_change_count"):
        if not _is_int(history[name]) or history[name] < 0:
            raise ValueError("bad history value")
    if not _is_int(state["highest_day"]) or state["highest_day"] < 0:
        raise ValueError("bad highest_day")
    if history["as_of_floor"] > state["highest_day"]:
        raise ValueError("bad as_of_floor")
    if type(state["scans"]) is not list or type(state["changes"]) is not list or \
            type(state["releases"]) is not list or \
            type(state["baseline_deployments"]) is not list or \
            type(state["deployments"]) is not list:
        raise ValueError("bad lists")
    if history["baseline_scan_count"] > len(state["scans"]):
        raise ValueError("bad baseline_scan_count")
    if history["baseline_change_count"] > len(state["changes"]):
        raise ValueError("bad baseline_change_count")

    stripped_releases = []
    for rel in state["releases"]:
        if not _exact(rel, ("ecosystem", "package", "version", "day", "requires")):
            raise ValueError("bad release")
        if not _valid_requires(rel["ecosystem"], rel["requires"], rel["package"]):
            raise ValueError("bad release requires")
        stripped_releases.append(
            {k: rel[k] for k in ("ecosystem", "package", "version", "day")})
    core = {k: state[k] for k in V2_STATE_KEYS}
    core["releases"] = stripped_releases
    _validate_state_v2(core)

    release_keys = {}
    for rel in state["releases"]:
        key = versions.parse_version(rel["ecosystem"], rel["version"])
        release_keys.setdefault((rel["ecosystem"], rel["package"]), set()).add(key)
    deployment_ids = {dep["deployment_id"] for dep in state["deployments"]}
    baseline_ids = set()
    for dep in state["baseline_deployments"]:
        if not _exact(dep, ("deployment_id", "criticality", "windows", "packages",
                            "last_scan_day")):
            raise ValueError("bad baseline deployment")
        if not _valid_id(dep["deployment_id"]) or dep["deployment_id"] in baseline_ids:
            raise ValueError("bad baseline deployment id")
        if dep["deployment_id"] not in deployment_ids:
            raise ValueError("baseline deployment not in deployments")
        baseline_ids.add(dep["deployment_id"])
        if not _is_int(dep["criticality"]) or not (1 <= dep["criticality"] <= 5):
            raise ValueError("bad baseline criticality")
        if not _valid_windows(dep["windows"]):
            raise ValueError("bad baseline windows")
        if type(dep["packages"]) is not dict:
            raise ValueError("bad baseline packages")
        for eco, packages in dep["packages"].items():
            if not _valid_ecosystem(eco) or type(packages) is not dict or not packages:
                raise ValueError("bad baseline packages ecosystem")
            for package, version in packages.items():
                if not _valid_package(package) or not _valid_version_text(eco, version):
                    raise ValueError("bad baseline package")
                if versions.parse_version(eco, version) not in \
                        release_keys.get((eco, package), set()):
                    raise ValueError("unreleased baseline package")
        last = dep["last_scan_day"]
        if last is not None and (not _is_int(last) or last < 0):
            raise ValueError("bad baseline last_scan_day")
        if dep["packages"] and last is None:
            raise ValueError("baseline packages without scan")
    if baseline_ids != deployment_ids:
        raise ValueError("missing baseline deployment")


def _convert_v2_to_v3(state):
    return {
        "highest_day": state["highest_day"],
        "history": {
            "as_of_floor": state["highest_day"],
            "baseline_scan_count": len(state["scans"]),
            "baseline_change_count": len(state["changes"]),
        },
        "teams": state["teams"],
        "tokens": state["tokens"],
        "deployments": state["deployments"],
        "baseline_deployments": [
            {"deployment_id": dep["deployment_id"],
             "criticality": dep["criticality"],
             "windows": list(dep["windows"]),
             "packages": {eco: dict(packages)
                          for eco, packages in dep["packages"].items()},
             "last_scan_day": dep["last_scan_day"]}
            for dep in state["deployments"]],
        "releases": [
            {"ecosystem": rel["ecosystem"], "package": rel["package"],
             "version": rel["version"], "day": rel["day"], "requires": []}
            for rel in state["releases"]],
        "advisories": state["advisories"],
        "scans": state["scans"],
        "changes": state["changes"],
        "exposures": state["exposures"],
        "plans": state["plans"],
        "yanks": state["yanks"],
        "freezes": state["freezes"],
        "idempotency": state["idempotency"],
    }


def _convert_v3_to_v4(state):
    seq = 0

    def next_seq():
        nonlocal seq
        seq += 1
        return seq

    releases = []
    for rel in state["releases"]:
        releases.append({
            "ecosystem": rel["ecosystem"], "package": rel["package"],
            "version": rel["version"], "day": rel["day"],
            "requires": rel["requires"], "accept_seq": next_seq(),
        })
    scans = []
    for scan in state["scans"]:
        scans.append({
            "deployment_id": scan["deployment_id"], "day": scan["day"],
            "packages": scan["packages"], "accept_seq": next_seq(),
        })
    changes = []
    for chg in state["changes"]:
        changes.append({
            "deployment_id": chg["deployment_id"], "day": chg["day"],
            "criticality": chg["criticality"], "windows": chg["windows"],
            "accept_seq": next_seq(),
        })
    advisories = []
    advisory_events = []
    for adv in state["advisories"]:
        pub_seq = next_seq()
        exploit_seq = next_seq() if adv["exploited_day"] is not None else None
        advisories.append({
            "advisory_id": adv["advisory_id"], "ecosystem": adv["ecosystem"],
            "package": adv["package"], "ranges": adv["ranges"],
            "severity": adv["severity"], "likelihood": adv["likelihood"],
            "published_day": adv["published_day"],
            "exploited_day": adv["exploited_day"],
            "amended_day": None, "withdrawn_day": None,
            "published_accept_seq": pub_seq,
            "exploit_accept_seq": exploit_seq,
        })
        advisory_events.append({
            "accept_seq": pub_seq, "advisory_id": adv["advisory_id"],
            "day": adv["published_day"], "kind": "publish",
            "ranges": adv["ranges"], "severity": adv["severity"],
            "withdrawn_day": None,
        })
    exposures = [
        {"deployment_id": exp["deployment_id"], "advisory_id": exp["advisory_id"],
         "ecosystem": exp["ecosystem"], "package": exp["package"],
         "opened_day": exp["opened_day"], "closed_day": exp["closed_day"]}
        for exp in state["exposures"]]
    highest = state["highest_day"]
    history = state["history"]
    return {
        "highest_day": highest,
        "history": {
            "as_of_floor": history["as_of_floor"],
            "known_floor": highest,
            "scan_floor": highest,
            "baseline_scan_count": history["baseline_scan_count"],
            "baseline_change_count": history["baseline_change_count"],
            "accept_counter": seq,
        },
        "teams": state["teams"],
        "tokens": state["tokens"],
        "deployments": state["deployments"],
        "baseline_deployments": state["baseline_deployments"],
        "releases": releases,
        "advisories": advisories,
        "advisory_events": advisory_events,
        "scans": scans,
        "changes": changes,
        "exposures": exposures,
        "acceptances": [],
        "plans": state["plans"],
        "yanks": state["yanks"],
        "freezes": state["freezes"],
        "idempotency": state["idempotency"],
        "accepted_requests": [],
    }


def _validate_state_v2(state):
    keys = V2_STATE_KEYS
    if set(state.keys()) != set(keys):
        raise ValueError("bad state keys")
    if not _is_int(state["highest_day"]) or state["highest_day"] < 0:
        raise ValueError("bad highest_day")
    if any(type(state[k]) is not list for k in keys if k != "highest_day"):
        raise ValueError("bad lists")

    current_callers = _validate_tokens_and_teams(state)
    team_ids = {team["team_id"] for team in state["teams"]}

    release_by_package = {}
    for rel in state["releases"]:
        if not _exact(rel, ("ecosystem", "package", "version", "day")):
            raise ValueError("bad release")
        eco = rel["ecosystem"]
        if not _valid_ecosystem(eco) or not _valid_package(rel["package"]):
            raise ValueError("bad release value")
        if not _valid_version_text(eco, rel["version"]):
            raise ValueError("bad release version")
        if not _is_int(rel["day"]) or rel["day"] < 0:
            raise ValueError("bad release day")
        key = versions.parse_version(eco, rel["version"])
        bucket = release_by_package.setdefault((eco, rel["package"]), {})
        if key in bucket:
            raise ValueError("duplicate release")
        bucket[key] = rel["version"]

    deployment_ids = set()
    for dep in state["deployments"]:
        if not _exact(dep, ("deployment_id", "team_id", "criticality", "windows",
                            "packages", "last_scan_day")):
            raise ValueError("bad deployment")
        if not _valid_id(dep["deployment_id"]) or dep["deployment_id"] in deployment_ids:
            raise ValueError("bad deployment id")
        deployment_ids.add(dep["deployment_id"])
        if not _valid_id(dep["team_id"]) or dep["team_id"] not in team_ids:
            raise ValueError("bad deployment team")
        if not _is_int(dep["criticality"]) or not (1 <= dep["criticality"] <= 5):
            raise ValueError("bad deployment criticality")
        if not _valid_windows(dep["windows"]):
            raise ValueError("bad deployment windows")
        if type(dep["packages"]) is not dict:
            raise ValueError("bad deployment packages")
        for eco, packages in dep["packages"].items():
            if not _valid_ecosystem(eco) or type(packages) is not dict or not packages:
                raise ValueError("bad deployment packages ecosystem")
            for package, version in packages.items():
                if not _valid_package(package) or not _valid_version_text(eco, version):
                    raise ValueError("bad deployment package")
                key = versions.parse_version(eco, version)
                if key not in release_by_package.get((eco, package), {}):
                    raise ValueError("unreleased deployment package")
        last = dep["last_scan_day"]
        if last is not None and (not _is_int(last) or last < 0):
            raise ValueError("bad last_scan_day")
        if dep["packages"] and last is None:
            raise ValueError("packages without scan")

    advisory_by_id = {}
    for adv in state["advisories"]:
        if not _exact(adv, ("advisory_id", "ecosystem", "package", "ranges", "severity",
                            "likelihood", "published_day", "exploited_day")):
            raise ValueError("bad advisory")
        if not _valid_id(adv["advisory_id"]) or adv["advisory_id"] in advisory_by_id:
            raise ValueError("bad advisory id")
        eco = adv["ecosystem"]
        if not _valid_ecosystem(eco) or not _valid_package(adv["package"]):
            raise ValueError("bad advisory package")
        if not _valid_ranges(eco, adv["ranges"]):
            raise ValueError("bad advisory ranges")
        if not _is_int(adv["severity"]) or not (0 <= adv["severity"] <= 100):
            raise ValueError("bad severity")
        if not _is_int(adv["likelihood"]) or not (0 <= adv["likelihood"] <= 1000):
            raise ValueError("bad likelihood")
        if not _is_int(adv["published_day"]) or adv["published_day"] < 0:
            raise ValueError("bad published_day")
        if adv["exploited_day"] is not None and (
                not _is_int(adv["exploited_day"]) or adv["exploited_day"] < 0):
            raise ValueError("bad exploited_day")
        advisory_by_id[adv["advisory_id"]] = adv

    for scan in state["scans"]:
        if not _exact(scan, ("deployment_id", "day", "packages")):
            raise ValueError("bad scan")
        if not _valid_id(scan["deployment_id"]) or scan["deployment_id"] not in deployment_ids:
            raise ValueError("bad scan deployment")
        if not _is_int(scan["day"]) or scan["day"] < 0:
            raise ValueError("bad scan day")
        if type(scan["packages"]) is not list:
            raise ValueError("bad scan packages")
        seen_packages = set()
        for item in scan["packages"]:
            if not _exact(item, ("ecosystem", "package", "version")):
                raise ValueError("bad scan package")
            eco = item["ecosystem"]
            if not _valid_ecosystem(eco) or not _valid_package(item["package"]):
                raise ValueError("bad scan package value")
            if not _valid_version_text(eco, item["version"]):
                raise ValueError("bad scan version value")
            pair = (eco, item["package"])
            if pair in seen_packages:
                raise ValueError("duplicate scan package")
            seen_packages.add(pair)
            key = versions.parse_version(eco, item["version"])
            if key not in release_by_package.get(pair, {}):
                raise ValueError("unreleased scan package")

    for chg in state["changes"]:
        if not _exact(chg, ("deployment_id", "day", "criticality", "windows")):
            raise ValueError("bad change")
        if not _valid_id(chg["deployment_id"]) or chg["deployment_id"] not in deployment_ids:
            raise ValueError("bad change deployment")
        if not _is_int(chg["day"]) or chg["day"] < 0:
            raise ValueError("bad change day")
        if chg["criticality"] is None and chg["windows"] is None:
            raise ValueError("empty change")
        if chg["criticality"] is not None and (
                not _is_int(chg["criticality"]) or not (1 <= chg["criticality"] <= 5)):
            raise ValueError("bad change criticality")
        if chg["windows"] is not None and not _valid_windows(chg["windows"]):
            raise ValueError("bad change windows")

    open_pairs = set()
    for exp in state["exposures"]:
        if not _exact(exp, ("deployment_id", "advisory_id", "ecosystem", "package",
                            "version", "opened_day", "fix_by", "closed_day")):
            raise ValueError("bad exposure")
        if not _valid_id(exp["deployment_id"]) or exp["deployment_id"] not in deployment_ids:
            raise ValueError("bad exposure deployment")
        if not _valid_id(exp["advisory_id"]) or exp["advisory_id"] not in advisory_by_id:
            raise ValueError("bad exposure advisory")
        adv = advisory_by_id[exp["advisory_id"]]
        eco = adv["ecosystem"]
        if exp["ecosystem"] != eco or exp["package"] != adv["package"]:
            raise ValueError("bad exposure package or ecosystem")
        if not _valid_version_text(eco, exp["version"]):
            raise ValueError("bad exposure version")
        if not _is_int(exp["opened_day"]) or exp["opened_day"] < 0:
            raise ValueError("bad opened_day")
        if not _is_int(exp["fix_by"]) or exp["fix_by"] != fix_by_day(
                exp["opened_day"], adv["severity"]):
            raise ValueError("bad fix_by")
        if exp["closed_day"] is not None and (
                not _is_int(exp["closed_day"]) or exp["closed_day"] < exp["opened_day"]):
            raise ValueError("bad closed_day")
        if exp["closed_day"] is None:
            pair = (exp["deployment_id"], exp["advisory_id"])
            if pair in open_pairs:
                raise ValueError("duplicate open exposure")
            open_pairs.add(pair)

    plan_days = set()
    for plan in state["plans"]:
        if not _exact(plan, ("day", "slots", "upgrades")):
            raise ValueError("bad plan")
        if not _is_int(plan["day"]) or plan["day"] < 0 or plan["day"] in plan_days:
            raise ValueError("bad plan day")
        plan_days.add(plan["day"])
        if not _is_int(plan["slots"]) or not (0 <= plan["slots"] <= 1000):
            raise ValueError("bad plan slots")
        if type(plan["upgrades"]) is not list:
            raise ValueError("bad plan upgrades")
        seen_upgrade = set()
        for upg in plan["upgrades"]:
            if not _exact(upg, ("deployment_id", "ecosystem", "package", "version")):
                raise ValueError("bad upgrade")
            if not _valid_id(upg["deployment_id"]) or upg["deployment_id"] not in deployment_ids:
                raise ValueError("bad upgrade deployment")
            eco = upg["ecosystem"]
            if not _valid_ecosystem(eco) or not _valid_package(upg["package"]):
                raise ValueError("bad upgrade value")
            if not _valid_version_text(eco, upg["version"]):
                raise ValueError("bad upgrade version")
            bucket = release_by_package.get((eco, upg["package"]), {})
            key = versions.parse_version(eco, upg["version"])
            if bucket.get(key) != upg["version"]:
                raise ValueError("unreleased upgrade")
            pair = (upg["deployment_id"], eco, upg["package"])
            if pair in seen_upgrade:
                raise ValueError("duplicate upgrade")
            seen_upgrade.add(pair)

    seen_yanks = set()
    for yank in state["yanks"]:
        if not _exact(yank, ("ecosystem", "package", "version", "day")):
            raise ValueError("bad yank")
        eco = yank["ecosystem"]
        if not _valid_ecosystem(eco) or not _valid_package(yank["package"]):
            raise ValueError("bad yank value")
        if not _valid_version_text(eco, yank["version"]):
            raise ValueError("bad yank version")
        if not _is_int(yank["day"]) or yank["day"] < 0:
            raise ValueError("bad yank day")
        bucket = release_by_package.get((eco, yank["package"]), {})
        key = versions.parse_version(eco, yank["version"])
        if bucket.get(key) != yank["version"]:
            raise ValueError("yank is not a released version")
        pair = (eco, yank["package"], key)
        if pair in seen_yanks:
            raise ValueError("duplicate yank")
        seen_yanks.add(pair)

    for freeze in state["freezes"]:
        if not _exact(freeze, ("deployment_id", "from", "until", "day")):
            raise ValueError("bad freeze")
        if not _valid_id(freeze["deployment_id"]) or \
                freeze["deployment_id"] not in deployment_ids:
            raise ValueError("bad freeze deployment")
        for name in ("from", "until", "day"):
            if not _is_int(freeze[name]) or freeze[name] < 0:
                raise ValueError("bad freeze day")
        if freeze["from"] < freeze["day"] or freeze["until"] < freeze["from"]:
            raise ValueError("bad freeze range")

    _validate_idempotency(state, current_callers)


# ---- stage-1 export document acceptance ----------------------------------------------

def _valid_range_v1(rng):
    if not _exact(rng, ("introduced", "fixed")):
        return False
    introduced, fixed = rng["introduced"], rng["fixed"]
    if introduced is not None and not _valid_version_text("plain", introduced):
        return False
    if fixed is not None and not _valid_version_text("plain", fixed):
        return False
    if introduced is not None and fixed is not None:
        if versions.parse_version("plain", introduced) >= \
                versions.parse_version("plain", fixed):
            return False
    return True


def _valid_ranges_v1(ranges):
    if type(ranges) is not list or not (1 <= len(ranges) <= 10):
        return False
    return all(_valid_range_v1(rng) for rng in ranges)


def _validate_state_v1(state):
    keys = ("highest_day", "teams", "tokens", "deployments", "releases", "advisories",
            "scans", "changes", "exposures", "plans", "idempotency")
    if set(state.keys()) != set(keys):
        raise ValueError("bad state keys")
    if not _is_int(state["highest_day"]) or state["highest_day"] < 0:
        raise ValueError("bad highest_day")
    if any(type(state[k]) is not list for k in keys if k != "highest_day"):
        raise ValueError("bad lists")

    team_ids = set()
    for team in state["teams"]:
        if not _exact(team, ("team_id",)) or not _valid_id(team["team_id"]):
            raise ValueError("bad team")
        if team["team_id"] in team_ids:
            raise ValueError("duplicate team")
        team_ids.add(team["team_id"])

    token_set = set()
    current_callers = {}
    for tok in state["tokens"]:
        if not _exact(tok, ("token", "kind", "team_id", "current", "issued_day")):
            raise ValueError("bad token")
        if not _is_str(tok["token"]) or not tok["token"]:
            raise ValueError("bad token value")
        if tok["token"] in token_set:
            raise ValueError("duplicate token")
        token_set.add(tok["token"])
        if tok["kind"] not in ("feed", "scanner", "ops", "team"):
            raise ValueError("bad token kind")
        if not _is_int(tok["issued_day"]) or tok["issued_day"] < 0:
            raise ValueError("bad issued_day")
        if type(tok["current"]) is not bool:
            raise ValueError("bad current")
        if tok["kind"] == "team":
            if not _valid_id(tok["team_id"]) or tok["team_id"] not in team_ids:
                raise ValueError("bad token team")
            caller = "team:" + tok["team_id"]
        else:
            if tok["team_id"] is not None:
                raise ValueError("bad token team")
            caller = tok["kind"]
        if tok["current"]:
            if caller in current_callers:
                raise ValueError("duplicate current token")
            current_callers[caller] = tok["token"]
    if state["tokens"]:
        wanted = {"feed", "scanner", "ops"} | {"team:" + t for t in team_ids}
        if set(current_callers) != wanted:
            raise ValueError("missing current token")

    release_set = set()
    for rel in state["releases"]:
        if not _exact(rel, ("package", "version", "day")):
            raise ValueError("bad release")
        if not _valid_package(rel["package"]) or \
                not _valid_version_text("plain", rel["version"]):
            raise ValueError("bad release value")
        if not _is_int(rel["day"]) or rel["day"] < 0:
            raise ValueError("bad release day")
        key = (rel["package"], rel["version"])
        if key in release_set:
            raise ValueError("duplicate release")
        release_set.add(key)

    deployment_ids = set()
    for dep in state["deployments"]:
        if not _exact(dep, ("deployment_id", "team_id", "criticality", "windows",
                            "packages", "last_scan_day")):
            raise ValueError("bad deployment")
        if not _valid_id(dep["deployment_id"]) or dep["deployment_id"] in deployment_ids:
            raise ValueError("bad deployment id")
        deployment_ids.add(dep["deployment_id"])
        if not _valid_id(dep["team_id"]) or dep["team_id"] not in team_ids:
            raise ValueError("bad deployment team")
        if not _is_int(dep["criticality"]) or not (1 <= dep["criticality"] <= 5):
            raise ValueError("bad deployment criticality")
        if not _valid_windows(dep["windows"]):
            raise ValueError("bad deployment windows")
        if type(dep["packages"]) is not dict:
            raise ValueError("bad deployment packages")
        for package, version in dep["packages"].items():
            if not _valid_package(package) or not _valid_version_text("plain", version):
                raise ValueError("bad deployment package")
            if (package, version) not in release_set:
                raise ValueError("unreleased deployment package")
        last = dep["last_scan_day"]
        if last is not None and (not _is_int(last) or last < 0):
            raise ValueError("bad last_scan_day")
        if dep["packages"] and last is None:
            raise ValueError("packages without scan")

    advisory_by_id = {}
    for adv in state["advisories"]:
        if not _exact(adv, ("advisory_id", "package", "ranges", "severity", "likelihood",
                            "published_day", "exploited_day")):
            raise ValueError("bad advisory")
        if not _valid_id(adv["advisory_id"]) or adv["advisory_id"] in advisory_by_id:
            raise ValueError("bad advisory id")
        if not _valid_package(adv["package"]) or not _valid_ranges_v1(adv["ranges"]):
            raise ValueError("bad advisory package or ranges")
        if not _is_int(adv["severity"]) or not (0 <= adv["severity"] <= 100):
            raise ValueError("bad severity")
        if not _is_int(adv["likelihood"]) or not (0 <= adv["likelihood"] <= 1000):
            raise ValueError("bad likelihood")
        if not _is_int(adv["published_day"]) or adv["published_day"] < 0:
            raise ValueError("bad published_day")
        if adv["exploited_day"] is not None and (
                not _is_int(adv["exploited_day"]) or adv["exploited_day"] < 0):
            raise ValueError("bad exploited_day")
        advisory_by_id[adv["advisory_id"]] = adv

    for scan in state["scans"]:
        if not _exact(scan, ("deployment_id", "day", "packages")):
            raise ValueError("bad scan")
        if not _valid_id(scan["deployment_id"]) or scan["deployment_id"] not in deployment_ids:
            raise ValueError("bad scan deployment")
        if not _is_int(scan["day"]) or scan["day"] < 0:
            raise ValueError("bad scan day")
        if type(scan["packages"]) is not list:
            raise ValueError("bad scan packages")
        seen_packages = set()
        for item in scan["packages"]:
            if not _exact(item, ("package", "version")):
                raise ValueError("bad scan package")
            if not _valid_package(item["package"]) or \
                    not _valid_version_text("plain", item["version"]):
                raise ValueError("bad scan package value")
            if item["package"] in seen_packages:
                raise ValueError("duplicate scan package")
            seen_packages.add(item["package"])
            if (item["package"], item["version"]) not in release_set:
                raise ValueError("unreleased scan package")

    for chg in state["changes"]:
        if not _exact(chg, ("deployment_id", "day", "criticality", "windows")):
            raise ValueError("bad change")
        if not _valid_id(chg["deployment_id"]) or chg["deployment_id"] not in deployment_ids:
            raise ValueError("bad change deployment")
        if not _is_int(chg["day"]) or chg["day"] < 0:
            raise ValueError("bad change day")
        if chg["criticality"] is None and chg["windows"] is None:
            raise ValueError("empty change")
        if chg["criticality"] is not None and (
                not _is_int(chg["criticality"]) or not (1 <= chg["criticality"] <= 5)):
            raise ValueError("bad change criticality")
        if chg["windows"] is not None and not _valid_windows(chg["windows"]):
            raise ValueError("bad change windows")

    open_pairs = set()
    for exp in state["exposures"]:
        if not _exact(exp, ("deployment_id", "advisory_id", "package", "version",
                            "opened_day", "fix_by", "closed_day")):
            raise ValueError("bad exposure")
        if not _valid_id(exp["deployment_id"]) or exp["deployment_id"] not in deployment_ids:
            raise ValueError("bad exposure deployment")
        if not _valid_id(exp["advisory_id"]) or exp["advisory_id"] not in advisory_by_id:
            raise ValueError("bad exposure advisory")
        adv = advisory_by_id[exp["advisory_id"]]
        if exp["package"] != adv["package"] or \
                not _valid_version_text("plain", exp["version"]):
            raise ValueError("bad exposure package or version")
        if not _is_int(exp["opened_day"]) or exp["opened_day"] < 0:
            raise ValueError("bad opened_day")
        if not _is_int(exp["fix_by"]) or exp["fix_by"] != fix_by_day(
                exp["opened_day"], adv["severity"]):
            raise ValueError("bad fix_by")
        if exp["closed_day"] is not None and (
                not _is_int(exp["closed_day"]) or exp["closed_day"] < exp["opened_day"]):
            raise ValueError("bad closed_day")
        if exp["closed_day"] is None:
            pair = (exp["deployment_id"], exp["advisory_id"])
            if pair in open_pairs:
                raise ValueError("duplicate open exposure")
            open_pairs.add(pair)

    plan_days = set()
    for plan in state["plans"]:
        if not _exact(plan, ("day", "slots", "upgrades")):
            raise ValueError("bad plan")
        if not _is_int(plan["day"]) or plan["day"] < 0 or plan["day"] in plan_days:
            raise ValueError("bad plan day")
        plan_days.add(plan["day"])
        if not _is_int(plan["slots"]) or not (0 <= plan["slots"] <= 1000):
            raise ValueError("bad plan slots")
        if type(plan["upgrades"]) is not list:
            raise ValueError("bad plan upgrades")
        seen_upgrade = set()
        for upg in plan["upgrades"]:
            if not _exact(upg, ("deployment_id", "package", "version")):
                raise ValueError("bad upgrade")
            if not _valid_id(upg["deployment_id"]) or upg["deployment_id"] not in deployment_ids:
                raise ValueError("bad upgrade deployment")
            if not _valid_package(upg["package"]) or \
                    not _valid_version_text("plain", upg["version"]):
                raise ValueError("bad upgrade value")
            if (upg["package"], upg["version"]) not in release_set:
                raise ValueError("unreleased upgrade")
            pair = (upg["deployment_id"], upg["package"])
            if pair in seen_upgrade:
                raise ValueError("duplicate upgrade")
            seen_upgrade.add(pair)

    _validate_idempotency(state, current_callers)


def _convert_v1_to_v2(state):
    return {
        "highest_day": state["highest_day"],
        "teams": [{"team_id": team["team_id"]} for team in state["teams"]],
        "tokens": [
            {"token": tok["token"], "kind": tok["kind"], "team_id": tok["team_id"],
             "current": tok["current"], "issued_day": tok["issued_day"]}
            for tok in state["tokens"]],
        "deployments": [
            {"deployment_id": dep["deployment_id"], "team_id": dep["team_id"],
             "criticality": dep["criticality"], "windows": list(dep["windows"]),
             "packages": ({"plain": {package: dep["packages"][package]
                                     for package in sorted(dep["packages"])}}
                          if dep["packages"] else {}),
             "last_scan_day": dep["last_scan_day"]}
            for dep in state["deployments"]],
        "releases": [
            {"ecosystem": "plain", "package": rel["package"], "version": rel["version"],
             "day": rel["day"]}
            for rel in state["releases"]],
        "advisories": [
            {"advisory_id": adv["advisory_id"], "ecosystem": "plain",
             "package": adv["package"],
             "ranges": [{"introduced": rng["introduced"], "fixed": rng["fixed"]}
                        for rng in adv["ranges"]],
             "severity": adv["severity"], "likelihood": adv["likelihood"],
             "published_day": adv["published_day"], "exploited_day": adv["exploited_day"]}
            for adv in state["advisories"]],
        "scans": [
            {"deployment_id": scan["deployment_id"], "day": scan["day"],
             "packages": [
                 {"ecosystem": "plain", "package": item["package"],
                  "version": item["version"]}
                 for item in scan["packages"]]}
            for scan in state["scans"]],
        "changes": [
            {"deployment_id": chg["deployment_id"], "day": chg["day"],
             "criticality": chg["criticality"],
             "windows": None if chg["windows"] is None else list(chg["windows"])}
            for chg in state["changes"]],
        "exposures": [
            {"deployment_id": exp["deployment_id"], "advisory_id": exp["advisory_id"],
             "ecosystem": "plain", "package": exp["package"], "version": exp["version"],
             "opened_day": exp["opened_day"], "fix_by": exp["fix_by"],
             "closed_day": exp["closed_day"]}
            for exp in state["exposures"]],
        "plans": [
            {"day": plan["day"], "slots": plan["slots"],
             "upgrades": [
                 {"deployment_id": upg["deployment_id"], "ecosystem": "plain",
                  "package": upg["package"], "version": upg["version"]}
                 for upg in plan["upgrades"]]}
            for plan in state["plans"]],
        "yanks": [],
        "freezes": [],
        "idempotency": [
            {"caller": row["caller"], "key": row["key"], "path": row["path"],
             "body": row["body"], "status": row["status"], "response": row["response"]}
            for row in state["idempotency"]],
    }
