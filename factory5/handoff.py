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


def format_record(verb: str, stage: int, sha: str | None, handles: list[str],
                  evidence: str) -> str:
    if verb not in VERBS:
        raise HandoffError(f"unknown verb {verb}")
    first = f"{verb} stage={stage} sha={sha or 'none'}"
    if parse_first_line(first) is None:
        raise HandoffError(f"invalid record header: {first}")
    for ln in evidence.splitlines():
        if _HEADER_LINE_RE.match(ln):
            raise HandoffError("evidence contains a record header line")
    # band send refuses @[[id]]; it wants @owner/handle and stores that as @[[id]]
    mentions = " ".join(f"@{h}" for h in handles)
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


HANDOFF_LINES = ("Result:", "Units:", "Carried over:", "Selection:", "Rounds:")


def check_evidence(verb: str, evidence: str) -> None:
    """Refuse a HANDOFF that leaves out a line its reader needs to judge the search."""
    if verb != "BLOCKED" or not evidence.lstrip().startswith("HANDOFF"):
        return
    lines = [ln.strip() for ln in evidence.splitlines()]
    missing = [k for k in HANDOFF_LINES if not any(ln.startswith(k) and ln != k for ln in lines)]
    if missing:
        raise HandoffError("HANDOFF lacks " + ", ".join(f"`{k}`" for k in missing) + "; write `none` with the reason")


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
            if not isinstance(data, dict):
                raise HandoffError("band room messages returned unexpected json")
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
         handles: list[str], evidence: str, *, tries: int = 5, wait: float = 3.0) -> str:
    """Send one record, then confirm it in room history. Never resends."""
    body = format_record(verb, stage, sha, handles, evidence)
    first = body.split("\n", 1)[0]
    fd, name = tempfile.mkstemp(prefix="handoff-", suffix=".txt", dir="/tmp")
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

WAIT_TIMEOUT = 100  # seconds; the guard adds 15, so stay under the shell-tool limit (OpenCode ~120 s, unverified)


def _band(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, **kw)
    except OSError as e:
        raise HandoffError(f"{' '.join(cmd[:2])} failed: {e}")


def wait(room: str, timeout: int = WAIT_TIMEOUT, names: dict | None = None) -> str:
    """Block until a message is queued for this room or the timeout ends, then ack the queue.

    Acking matters: `band inbox --wait` returns at once while unacked messages remain. If the
    call returns early with nothing acked, sleep out the rest so a caller's loop cannot spin.
    After `WOKE n`, one line per acked message: `<sender>: <first evidence line>`."""
    import json
    if timeout < 1:
        raise HandoffError("--timeout must be at least 1 second")
    start = time.monotonic()
    try:
        _band(["band", "inbox", "--wait", "--room", room, "--timeout", str(timeout)], timeout=timeout + 15)
    except subprocess.TimeoutExpired:
        pass
    r = _band(["band", "inbox", "--room", room, "--json-lines"])
    if r.returncode != 0:
        raise HandoffError(f"band inbox failed: {r.stderr.strip() or r.stdout.strip()}")
    acked, seen = 0, []
    for ln in r.stdout.splitlines():
        try:
            m = json.loads(ln)
        except ValueError:
            continue
        mid = (m.get("id") or m.get("message_id")) if isinstance(m, dict) else None
        if mid and _band(["band", "ack", str(mid)]).returncode == 0:
            acked += 1
            lines = (m.get("content") or "").splitlines()[1:]
            ev = next((x.strip() for x in lines if x.strip() and not x.strip().startswith("@[[")), "")
            if ev:
                sender = m.get("sender_id")
                seen.append(f"{(names or {}).get(sender, sender)}: {ev}")
    if acked:
        return "\n".join([f"WOKE {acked}", *seen])
    rest = timeout - (time.monotonic() - start)
    if rest > 0:
        time.sleep(rest)
    return "TIMEOUT"


CONTRACT_SEATS = ("Builder", "Optimizer", "Verifier", "Evaluator")
STALL = timedelta(minutes=15)
FIRST_BUILD = timedelta(minutes=45)  # from the Builder's CONTRACT: its first BUILD is due
OPTIMIZATION = timedelta(minutes=75)
HANDOFF_GRACE = timedelta(minutes=10)
STAGE_BUDGET = timedelta(hours=6)  # stops new fix rounds only; never cuts a pending one
SILENCE = timedelta(hours=1)  # past the budget, pending work ends only if no seat posts a record for this long


def records(messages: list[dict], seat_ids: dict[str, str]) -> list[Record]:
    """Parse first lines of messages from known seats; sender_id becomes the seat name."""
    by_id = {v: k for k, v in seat_ids.items()}
    out: list[tuple[datetime, int, Record]] = []
    for i, m in enumerate(messages):
        seat = by_id.get(m.get("sender_id"))
        content = m.get("content") or ""
        at = _parse_time(m.get("inserted_at", ""))
        if seat is None or at is None:
            continue
        parsed = parse_first_line(content.split("\n", 1)[0])
        if parsed is None:
            continue
        verb, stage, sha = parsed
        body = content.split("\n", 1)[1] if "\n" in content else ""
        out.append((at, i, Record(verb, stage, sha, body, seat, m["inserted_at"])))
    out.sort(key=lambda t: (t[0], t[1]))
    return [r for _, _, r in out]


def _first_evidence(r: Record) -> str:
    """First evidence line of a record body: the mention line and blank lines are skipped."""
    for ln in r.body.splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("@[["):
            return ln
    return ""


def _nudged_seat(r: Record) -> str | None:
    if r.verb != "BLOCKED" or r.sender_id != "Conductor":
        return None
    m = re.match(r"NUDGED (\w+)", _first_evidence(r))
    return m.group(1) if m else None


_ROLES = {"ASSIGN": ("Conductor",), "CLOSE": ("Conductor",), "BUILD": ("Builder",),
          "ACCEPT": ("Verifier",), "REJECT": ("Verifier",), "PASS": ("Evaluator",),
          "FAIL": ("Evaluator",), "CONTRACT": CONTRACT_SEATS}


def _role_ok(r: Record) -> bool:
    allowed = _ROLES.get(r.verb)
    return allowed is None or r.sender_id in allowed


def next_action(recs: list[Record], stage: int, now: datetime,
                started: datetime) -> tuple[str, str]:
    """Conductor decision rules."""
    rs = [r for r in recs if r.stage == stage and _role_ok(r)]
    progress = [r for r in rs if _nudged_seat(r) is None]
    builds = [r for r in progress if r.verb == "BUILD" and r.sha]

    if any(r.verb == "CLOSE" for r in progress):
        return "NEXT_STAGE", "CLOSE recorded"

    def verdicts(sha, upto=None):
        v = {}
        for r in progress[:upto]:
            if r.sha == sha:
                if r.sender_id == "Verifier" and r.verb in ("ACCEPT", "REJECT"):
                    v["Verifier"] = r.verb
                elif r.sender_id == "Evaluator" and r.verb in ("PASS", "FAIL"):
                    v["Evaluator"] = r.verb
        return v

    def is_failed(v):
        return v.get("Verifier") == "REJECT" or v.get("Evaluator") == "FAIL"

    # A build is a fix round only if the previous distinct sha had a failing final verdict when it was posted.
    shas: list[str] = []
    fix_rounds = 0
    for i, r in enumerate(progress):
        if r.verb == "BUILD" and r.sha and r.sha not in shas:
            if shas and is_failed(verdicts(shas[-1], i)):
                fix_rounds += 1
            shas.append(r.sha)
    over_budget = now - started > STAGE_BUDGET
    latest = shas[-1] if shas else None

    def objective_only(sha):
        """The final Evaluator verdict on sha is a FAIL on the objective alone, with latency measured."""
        last = [r for r in progress if r.sha == sha and r.sender_id == "Evaluator" and r.verb in ("PASS", "FAIL")]
        return (bool(last) and last[-1].verb == "FAIL"
                and re.search(r"^Failed: objective\s*$", last[-1].body, re.M) is not None
                and re.search(r"^Latency at max volume: p50 \d", last[-1].body, re.M) is not None)

    def ship_best(why):
        final = {sha: verdicts(sha) for sha in shas}
        best = [s for s in shas if final[s].get("Verifier") == "ACCEPT" and final[s].get("Evaluator") == "PASS"]
        # Next best: measured, within the time limit, only no better than the reference. Then a build nobody measured.
        best = best or [s for s in shas if final[s].get("Verifier") == "ACCEPT" and objective_only(s)]
        best = best or [s for s in shas if final[s].get("Verifier") == "ACCEPT" and "Evaluator" not in final[s]]
        return (f"SHIP_BEST:{best[-1] if best else 'none'}", why)

    # Objective stage: the Optimizer's module may still be on its way. The box runs from its CONTRACT.
    objective = any(r.verb == "ASSIGN" and "Objective: yes" in r.body.splitlines() for r in progress)
    opt_contract = min((_parse_time(r.at) for r in progress
                        if r.verb == "CONTRACT" and r.sender_id == "Optimizer"), default=None)
    box_open = objective and opt_contract is not None and now - opt_contract <= OPTIMIZATION
    handoffs = [r for r in progress if r.verb == "BLOCKED" and r.sender_id == "Optimizer"
                and _first_evidence(r).startswith("HANDOFF")]
    handoff = handoffs[-1] if handoffs else None
    handoff_at = _parse_time(handoff.at) if handoff else None
    optimization_pending = False
    if objective and not over_budget:
        if handoff is None:
            optimization_pending = (opt_contract is not None
                                    and now - opt_contract <= OPTIMIZATION + HANDOFF_GRACE)
        elif handoff_at is not None and handoff.sha:
            taken = bool(builds) and handoff.sha in builds[-1].body
            optimization_pending = not taken and now - handoff_at <= 2 * STALL

    v = verdicts(latest) if latest else {}
    failed = latest is not None and is_failed(v)
    if latest and v.get("Verifier") == "ACCEPT" and v.get("Evaluator") == "PASS":
        if optimization_pending:
            if handoff is None:
                return "WAIT_BUILD", "waiting for the Optimizer's HANDOFF before closing"
            since = rs[rs.index(handoff) + 1:]
            if now - handoff_at > STALL and not any(_nudged_seat(r) == "Builder" for r in since):
                return "NUDGE:Builder", f"Builder has not taken the HANDOFF on {handoff.sha} for over 15 min"
            return "WAIT_BUILD", f"waiting for the Builder to take the HANDOFF on {handoff.sha}"
        return f"CLOSE:{latest}", "ACCEPT and PASS on the latest BUILD"
    in_review = latest is not None and not failed and not {"Verifier", "Evaluator"} <= v.keys()
    # Time never decides a verdict: a FIX sent within the budget, or a build in review, still finishes.
    fix_sent = failed and any(
        r.verb == "BLOCKED" and r.sender_id == "Conductor" and r.sha == latest
        and _first_evidence(r).startswith("FIX") and _parse_time(r.at) is not None
        and _parse_time(r.at) - started <= STAGE_BUDGET for r in rs)
    last_at = max((_parse_time(r.at) for r in progress if _parse_time(r.at) is not None), default=started)
    if over_budget and not ((in_review or fix_sent) and now - last_at <= SILENCE):
        return ship_best("stage budget of 6h exceeded" if not (in_review or fix_sent)
                         else "stage budget of 6h exceeded and no record for 1h")
    if failed:
        # Ladder step 2: a FIX with no new BUILD for 15 min goes back to the Builder once.
        # Measured from the first failing verdict, or from a later Optimizer HANDOFF.
        first_fail = next(r for r in progress if r.sha == latest and r.verb in ("REJECT", "FAIL"))
        late = [h for h in handoffs if rs.index(h) > rs.index(first_fail)]
        # In fix round 1, while the box is open, an Evaluator-only failure belongs to the Optimizer: do not nudge
        # the Builder. From round 2 on the Builder owns it.
        optimizer_owns = box_open and fix_rounds == 0 and v.get("Verifier") != "REJECT" and not late
        base = late[-1] if late else first_fail
        base_at = _parse_time(base.at)
        since = rs[rs.index(base) + 1:]
        if (not optimizer_owns and base_at is not None and now - base_at > STALL
                and not any(_nudged_seat(r) == "Builder" for r in since)):
            return "NUDGE:Builder", f"no BUILD for over 15 min after the failing verdict or HANDOFF on {latest}"
        reason = f"rejected or failed; fix round {fix_rounds + 1}"
        if objective:
            reason += f"; optimization box {'open' if box_open else 'closed'}"
        return f"FIX:{latest}", reason

    if latest is None:
        have = {r.sender_id for r in progress if r.verb == "CONTRACT"}
        missing = [s for s in CONTRACT_SEATS if s not in have]
        builder_contract_at = min((_parse_time(r.at) for r in progress
                                   if r.verb == "CONTRACT" and r.sender_id == "Builder"), default=None)
        if builder_contract_at is not None and now - builder_contract_at > FIRST_BUILD:
            missing = []  # the Builder's first BUILD is due, whoever is silent
        if missing:
            action, expected, reason = "WAIT_CONTRACTS", missing[0], "waiting for CONTRACT from " + ", ".join(missing)
        else:
            action, expected, reason = "WAIT_BUILD", "Builder", "waiting for the first BUILD"
    else:
        missing = [s for s in ("Verifier", "Evaluator") if s not in v]
        action, expected = "WAIT_VERDICTS", missing[0]
        reason = f"waiting for verdicts on {latest} from " + ", ".join(missing)

    # The first BUILD is due as soon as the reference passes its checks, so the usual stall nudge applies (ADR-036).
    last_idx = max((i for i, r in enumerate(rs) if _nudged_seat(r) is None), default=None)
    if last_idx is not None:
        last_at = _parse_time(rs[last_idx].at)
        nudged = any(_nudged_seat(r) == expected for r in rs[last_idx + 1:])
        if last_at is not None and now - last_at > STALL and not nudged:
            return f"NUDGE:{expected}", f"no record from {expected} for over 15 min"
    return action, reason


def fresh(room: str, seats: dict, names: list[str], run=_band) -> list[str]:
    """Start a new provider conversation for each named seat's runtime session in this room.

    One line per seat: `<Seat>: fresh` or `<Seat>: failed: <reason>`. Never raises for one
    seat's failure: the caller logs it and goes on."""
    import json
    lines = []
    for name in names:
        handle = seats[name]["handle"]
        try:
            r = run(["band", "sessions", "--as", handle, "--json"], timeout=60)
            if r.returncode != 0:
                raise HandoffError(f"band sessions: {(r.stderr or r.stdout).strip()[:200]}")
            try:
                rows = json.loads(r.stdout)
            except ValueError:
                raise HandoffError("band sessions returned bad json")
            ids = [x.get("runtime_session_id") for x in rows if isinstance(x, dict)
                   and x.get("room") == room and x.get("runtime_session_id")] if isinstance(rows, list) else []
            if len(ids) != 1:
                raise HandoffError(f"{len(ids)} runtime sessions in room {room}")
            r = run(["band", "runtime", "new-conversation", "--as", handle, "--runtime-session", ids[0],
                     "--confirm-new-conversation"], timeout=120)
            if r.returncode != 0:
                raise HandoffError((r.stderr or r.stdout).strip()[:200] or f"exit {r.returncode}")
            lines.append(f"{name}: fresh")
        except (HandoffError, subprocess.TimeoutExpired) as e:
            lines.append(f"{name}: failed: {str(e).replace(chr(10), ' ')}")
    return lines


def _seats_path() -> Path:
    return Path(os.environ.get("FACTORY5_SEATS") or Path(__file__).resolve().parent / "seats.json")


def _load_seats(path: Path) -> dict:
    import json
    try:
        return json.loads(path.read_text())["seats"]
    except (OSError, ValueError, KeyError) as e:
        raise HandoffError(f"cannot read seats file {path}: {e}")


def main(argv: list[str] | None = None, transport=None, band_run=None) -> int:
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
    n = sub.add_parser("next")
    n.add_argument("--room", required=True)
    n.add_argument("--stage", required=True, type=int)
    n.add_argument("--started", required=True, help="stage start, ISO 8601")
    n.add_argument("--now", help="override current time, ISO 8601")
    n.add_argument("--seats", help="seats.json path (default: env FACTORY5_SEATS or factory5/seats.json)")
    w = sub.add_parser("wait")
    w.add_argument("--room", required=True)
    w.add_argument("--seats", help="seats.json path, to name senders (default: env FACTORY5_SEATS or factory5/seats.json)")
    w.add_argument("--timeout", type=int, default=WAIT_TIMEOUT, help="seconds (default %(default)s)")
    f = sub.add_parser("fresh")
    f.add_argument("--room", required=True)
    f.add_argument("--to", default=",".join(CONTRACT_SEATS))
    f.add_argument("--seats", help="seats.json path (default: env FACTORY5_SEATS or factory5/seats.json)")
    a = ap.parse_args(argv)
    if a.cmd == "fresh":
        try:
            seats = _load_seats(Path(a.seats) if a.seats else _seats_path())
            names = a.to.split(",")
            for n in names:
                if n not in seats:
                    raise HandoffError(f"unknown seat {n}")
        except HandoffError as e:
            print(f"refused: {e}".replace("\n", " "), file=sys.stderr)
            return 2
        lines = fresh(a.room, seats, names, run=band_run or _band)
        print("\n".join(lines))
        return 0 if all(ln.endswith(": fresh") for ln in lines) else 4
    if a.cmd == "wait":
        try:
            try:
                names = {v["id"]: k for k, v in _load_seats(Path(a.seats) if a.seats else _seats_path()).items()}
            except (HandoffError, KeyError, TypeError):
                names = {}
            print(wait(a.room, a.timeout, names))
        except HandoffError as e:
            print(f"refused: {e}".replace("\n", " "), file=sys.stderr)
            return 2
        return 0
    if a.cmd == "next":
        try:
            seats = _load_seats(Path(a.seats) if a.seats else _seats_path())
            started = _parse_time(a.started)
            now = _parse_time(a.now) if a.now else datetime.now(timezone.utc)
            if started is None or now is None:
                raise HandoffError("bad --started or --now timestamp")
            ids = {k: v["id"] for k, v in seats.items()}
            recs = records((transport or BandTransport()).history(a.room), ids)
        except (HandoffError, KeyError, TypeError) as e:
            print(f"refused: {e if isinstance(e, HandoffError) else 'malformed seats file: ' + repr(e)}".replace("\n", " "), file=sys.stderr)
            return 2
        action, reason = next_action(recs, a.stage, now, started)
        print(f"{action} {reason}")
        return 0
    try:
        seats = _load_seats(Path(a.seats) if a.seats else _seats_path())
        handles = []
        for name in a.to.split(","):
            if name not in seats:
                raise HandoffError(f"unknown seat {name}")
            handles.append(seats[name]["handle"])
        sha = a.sha
        if a.verb == "ASSIGN":
            sha = None
        elif a.verb == "BLOCKED" and not sha:
            sha = None
        elif not sha:
            raise HandoffError(f"{a.verb} requires --sha")
        if sha:
            sha = check_sha(Path.cwd(), sha)
        evidence = sys.stdin.read()
        check_evidence(a.verb, evidence)
        status = post(transport or BandTransport(), a.room, a.verb, a.stage, sha, handles, evidence)
    except (HandoffError, KeyError, TypeError) as e:
        print(f"refused: {e if isinstance(e, HandoffError) else 'malformed seats file: ' + repr(e)}".replace("\n", " "), file=sys.stderr)
        return 2
    print(status)
    return 0 if status == "RECORDED" else 3


if __name__ == "__main__":
    raise SystemExit(main())
