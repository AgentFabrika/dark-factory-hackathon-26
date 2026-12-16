"""Typed handoff records for the five-seat factory, with sha checks and confirmed posting."""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol

VERBS = ("ASSIGN", "CONTRACT", "BUILD", "ACCEPT", "REJECT", "PASS", "FAIL", "CLOSE", "BLOCKED")

_RECORD_RE = re.compile(
    r"^(ASSIGN|CONTRACT|BUILD|ACCEPT|REJECT|PASS|FAIL|CLOSE|BLOCKED) "
    r"stage=([1-9][0-9]?) sha=([0-9a-f]{40}|none)$"
)
_HEADER_LINE_RE = re.compile(r"^(" + "|".join(VERBS) + r") stage=")


class HandoffError(Exception):
    pass


@dataclass(frozen=True)
class Record:
    verb: str
    stage: int
    sha: str | None
    body: str
    sender_id: str
    at: str


def parse_first_line(line: str) -> tuple[str, int, str | None] | None:
    m = _RECORD_RE.match(line)
    if not m:
        return None
    sha = m.group(3)
    return m.group(1), int(m.group(2)), None if sha == "none" else sha


def format_record(verb: str, stage: int, sha: str | None, mention_ids: list[str],
                  evidence: str) -> str:
    if verb not in VERBS:
        raise HandoffError(f"unknown verb {verb}")
    first = f"{verb} stage={stage} sha={sha or 'none'}"
    if parse_first_line(first) is None:
        raise HandoffError(f"invalid record header: {first}")
    for ln in evidence.splitlines():
        if _HEADER_LINE_RE.match(ln):
            raise HandoffError("evidence contains a record header line")
    mentions = " ".join(f"@[[{i}]]" for i in mention_ids)
    return f"{first}\n{mentions}\n\n{evidence}"


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)


def check_sha(repo: Path, sha: str) -> str:
    """Return the full sha, or raise HandoffError if unknown, ambiguous, not on HEAD, or dirty."""
    repo = Path(repo)
    if not re.fullmatch(r"[0-9a-fA-F]{4,40}", sha or ""):
        raise HandoffError(f"bad sha {sha!r}")
    r = _git(repo, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}")
    if r.returncode != 0 or not r.stdout.strip():
        raise HandoffError(f"unknown or ambiguous sha {sha}")
    full = r.stdout.strip()
    if _git(repo, "merge-base", "--is-ancestor", full, "HEAD").returncode != 0:
        raise HandoffError(f"sha {sha} is not an ancestor of HEAD")
    st = _git(repo, "status", "--porcelain")
    if st.returncode != 0:
        raise HandoffError("git status failed")
    if st.stdout.strip():
        raise HandoffError("dirty tree")
    return full


class Transport(Protocol):
    def send(self, room: str, body_file: Path) -> None: ...
    def history(self, room: str) -> list[dict]: ...


class BandTransport:
    def send(self, room: str, body_file: Path) -> None:
        r = subprocess.run(["band", "send", room, "--body-file", str(body_file)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise HandoffError(f"band send failed: {r.stderr.strip() or r.stdout.strip()}")

    def history(self, room: str) -> list[dict]:
        import json
        out: list[dict] = []
        cursor = None
        while True:
            cmd = ["band", "room", "messages", room, "--type", "text", "--json"]
            if cursor:
                cmd += ["--cursor", cursor]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0:
                raise HandoffError(f"band room messages failed: {r.stderr.strip()}")
            try:
                data = json.loads(r.stdout)
            except ValueError as e:
                raise HandoffError(f"band room messages returned bad json: {e}")
            if isinstance(data, list):
                out.extend(data)
                break
            out.extend(data.get("messages") or data.get("data") or [])
            cursor = data.get("next_cursor") or data.get("cursor")
            if not data.get("has_more") or not cursor:
                break
        return out


def _parse_time(s: str) -> datetime | None:
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def post(transport, room: str, verb: str, stage: int, sha: str | None,
         mention_ids: list[str], evidence: str, *, tries: int = 5, wait: float = 3.0) -> str:
    """Send one record, then confirm it in room history. Never resends."""
    body = format_record(verb, stage, sha, mention_ids, evidence)
    first = body.split("\n", 1)[0]
    fd, name = tempfile.mkstemp(prefix="handoff-", suffix=".txt")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(body)
        sent_at = datetime.now(timezone.utc)
        transport.send(room, Path(name))
    finally:
        try:
            os.unlink(name)
        except OSError:
            pass
    floor = sent_at - timedelta(seconds=5)
    for i in range(tries):
        try:
            msgs = transport.history(room)
        except (HandoffError, ValueError, OSError):
            msgs = []  # a failed read is a miss, never a refusal: the message is already sent
        for m in msgs:
            content = m.get("content") or ""
            at = _parse_time(m.get("inserted_at", ""))
            if content.startswith(first) and at is not None and at >= floor:
                return "RECORDED"
        if i < tries - 1 and wait:
            time.sleep(wait)
    return "UNCONFIRMED"


def _seats_path() -> Path:
    return Path(os.environ.get("FACTORY5_SEATS") or Path(__file__).resolve().parent / "seats.json")


def _load_seats(path: Path) -> dict:
    import json
    try:
        return json.loads(path.read_text())["seats"]
    except (OSError, ValueError, KeyError) as e:
        raise HandoffError(f"cannot read seats file {path}: {e}")


def main(argv: list[str] | None = None, transport=None) -> int:
    import argparse
    import sys
    ap = argparse.ArgumentParser(prog="handoff.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("post")
    p.add_argument("--room", required=True)
    p.add_argument("--verb", required=True, choices=VERBS)
    p.add_argument("--stage", required=True, type=int)
    p.add_argument("--sha")
    p.add_argument("--to", required=True)
    p.add_argument("--seats", help="seats.json path (default: env FACTORY5_SEATS or factory5/seats.json)")
    a = ap.parse_args(argv)
    try:
        seats = _load_seats(Path(a.seats) if a.seats else _seats_path())
        ids = []
        for name in a.to.split(","):
            if name not in seats:
                raise HandoffError(f"unknown seat {name}")
            ids.append(seats[name]["id"])
        sha = a.sha
        if a.verb == "ASSIGN":
            sha = None
        elif a.verb == "BLOCKED" and not sha:
            sha = None
        elif not sha:
            raise HandoffError(f"{a.verb} requires --sha")
        if sha:
            sha = check_sha(Path.cwd(), sha)
        status = post(transport or BandTransport(), a.room, a.verb, a.stage, sha, ids,
                      sys.stdin.read())
    except HandoffError as e:
        print(f"refused: {e}".replace("\n", " "), file=sys.stderr)
        return 2
    print(status)
    return 0 if status == "RECORDED" else 3


if __name__ == "__main__":
    raise SystemExit(main())
