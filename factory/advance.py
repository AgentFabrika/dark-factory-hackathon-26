"""Foreground assignment and role-owned receipt tool. Default is read-only."""

import argparse
import fcntl
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROLES = ("MLFlow", "MLCore", "MLTune", "MLProof")
AUTHORS = dict(
    BASELINE="MLCore",
    BUILD="MLCore",
    MEASURE="MLTune",
    REPAIR="MLTune",
    ACCEPT="MLProof",
    REJECT="MLProof",
    CLOSE="MLFlow",
    PART="MLFlow",
    STOP="MLFlow",
)
SHA = r"[0-9a-f]{40}"
MARK = re.compile(
    r"^V3 (BASELINE|BUILD|MEASURE|REPAIR|ACCEPT|REJECT|CLOSE|STOP) ([1-4]) (" + SHA + r")$"
)
PART = re.compile(r"^V3 PART ([1-4]) ([1-9][0-9]*)/([1-9][0-9]*) ([0-9a-f]{64})$")
TAG = re.compile(r"@\[\[[0-9a-f-]+\]\]")


def need(ok, why):
    if not ok:
        raise ValueError(why)


def command(*args, cwd=None):
    p = subprocess.run(
        args,
        cwd=cwd,
        capture_output=True,
        timeout=30,
        env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
    )
    if p.returncode and args[:2] == ("band", "send"):
        # Never expose raw transport output or attempt an ambiguous resend.
        raise ValueError("BAND send failed, reconcile the pending intent before continuing")
    need(p.returncode == 0, f"{args[0]} read failed")
    return p.stdout.decode().strip()


def digest(body):
    return hashlib.sha256(body.encode()).hexdigest()


def check_measurement(text, track):
    """Validate the receipt, leaving the actual comparison to the independent seat."""
    header, _, detail = text.partition("\n")
    match = re.fullmatch(
        r"complete=yes calls=([1-9][0-9]*) wrong=0 over=0 "
        r"peak_ms=([0-9]+(?:\.[0-9]+)?) pairs=([0-9]+)"
        r"(?: control=([0-9]+(?:\.[0-9]+)?) candidate=([0-9]+(?:\.[0-9]+)?))?", header
    )
    need(match and detail.strip(), "incomplete measurement or failed checks, withhold MEASURE")
    need(0 < float(match[2]) < float("inf"), "invalid peak")
    if int(match[3]):
        need(int(match[3]) <= int(match[1]) and match[4] is not None
             and all(math.isfinite(float(x)) for x in (match[4], match[5])),
             "need comparable totals and call count")
    else:
        need(match[4] is None, "unpaired totals")
    if track == "exposure":
        need(int(match[3]) > 0, "missing paired measurement")
        need(float(match[2]) <= 1000, "request exceeded the track deadline, use REPAIR")


def check_report(r, n, sha, track="exposure"):
    # The organizer CLI serializes stage identifiers as strings.
    need(
        (r["revision"], r["claimed_stage"], r["mode"], r["state"])
        == (sha, str(n), "isolated", "completed")
        and track in ("exposure", "toy") and r.get("track") == track
        and r.get("schema_version") == 2,
        "report identity or state mismatch",
    )
    need(
        r["implementation_stage"] == str(n)
        and r["overshoot"] is None
        and r.get("share") == 1.0
        and r.get("highest_contiguous", n) == n
        and set(r["stages"]) == set(r["checks"]) == {str(j) for j in range(1, n+1)},
        "unexpected coverage",
    )
    for i in range(1, n + 1):
        c = r["checks"][str(i)]
        need(
            r["stages"][str(i)] == "pass"
            and type(c["collected"]) is type(c["passed"]) is int
            and c["collected"] > 0
            and c["passed"] == c["collected"]
            and all(
                c.get(k) == 0
                for k in (
                    "failed",
                    "errors",
                    "skipped",
                    "leaks",
                    "fabrications",
                    "xfailed",
                    "deselected",
                )
            ),
            "required suite incomplete",
        )
    # A higher probe isn't a required suite.


def proof(reports, n, sha, track="exposure"):
    p = reports / f"{n}-{sha}" / "report.json"
    need(
        p.resolve().is_relative_to(reports.resolve()) and not p.is_symlink(),
        "unsafe report",
    )
    check_report(json.loads(p.read_text()), n, sha, track)


def check_tree(repo, n, sha, frozen):
    def git(*args):
        return command("git", *args, cwd=repo)

    need(
        git("rev-parse", "HEAD") == sha
        and not git("status", "--porcelain", "--untracked-files=all"),
        "working tree moved or dirty",
    )
    for i, old in frozen.items():
        git("merge-base", "--is-ancestor", old, sha)
        need(
            git("rev-parse", f"{old}:stage-{i}")
            == git("rev-parse", f"{sha}:stage-{i}"),
            "earlier tree changed",
        )
    need(git("cat-file", "-t", f"{sha}:stage-{n}") == "tree", "no current tree")
    need(
        not any((repo / f"stage-{j}").exists() for j in range(n + 1, 5)),
        "later folder already present",
    )


def check_lineage(repo, starter, n, head, events):
    """Keep the Git trail behind each published build and every frozen stage."""
    def git(*args):
        return command("git", *args, cwd=repo)

    start = starter
    published = {starter}
    for kind, i, revision in events:
        if kind in ("BASELINE", "BUILD", "CLOSE") and i <= n:
            published.add(revision)
        if kind == "CLOSE" and i == n - 1:
            start = revision
    try:
        for revision in sorted(published - {head}):
            git("merge-base", "--is-ancestor", revision, head)
    except ValueError as exc:
        raise ValueError("starter or published build missing from Git history") from exc
    protected = ["mandates", *(f"stage-{j}" for j in range(1, 5) if j != n)]
    need(not git("rev-list", "--full-history", "-1", start+".."+head, "--", *protected),
         "a commit touched a protected path during this stage")
    files = git("ls-tree", "-r", head, "--", f"stage-{n}").splitlines()
    need(files and all(row.startswith(("100644 blob ", "100755 blob ")) for row in files),
         "empty stage, symlink or nested repository link")


def check_package(repo, n, head):
    folder = f"stage-{n}"
    names = set(command("git", "ls-tree", "-r", "--name-only", head, "--", folder,
                        cwd=repo).splitlines())
    docs = {f"{folder}/RUN.md", f"{folder}/Dockerfile"}
    need(docs < names and all((repo / name).stat().st_size > 0 for name in docs),
         "missing package, launch instructions or source")


def build_record(repo, reports, n, head):
    """Pin Proof's small independent script without executing any seat code."""
    check_package(repo, n, head)
    probe = reports.parent / "probe" / f"{n}.py"
    need(probe.is_file() and not probe.is_symlink()
         and probe.resolve().is_relative_to(reports.parent.resolve())
         and 0 < probe.stat().st_size <= 65536, "missing independent probe or unsafe path")
    data = probe.read_bytes()
    try:
        compile(data, "<probe>", "exec")
    except (SyntaxError, ValueError):
        raise ValueError("independent probe did not compile") from None
    return "probe_sha256=" + hashlib.sha256(data).hexdigest()


def verify_build(messages, cfg, repo, reports, n, head):
    pin = build_record(repo, reports, n, head)
    prefix = f"V3 BUILD {n} {head}\n"
    records = {m["content"].strip() for m in messages if m.get("message_type") == "text"
               and m["sender_id"] == cfg["ids"]["MLCore"]
               and m["content"].strip().startswith(prefix)}
    need(len(records) == 1 and next(iter(records)).splitlines()[2:3] == [pin],
         "missing BUILD pin or changed independent probe")


def gate(repo, reports, n, sha, frozen, track="exposure"):
    check_tree(repo, n, sha, frozen)
    proof(reports, n, sha, track)


def index(messages, cfg):
    """Only first-line, role-bound records count. Prose and quoted receipts cannot advance."""
    ids = cfg["ids"]
    by_id = {ids[r]: r for r in ROLES}
    need(len(by_id) == 4 and all(by_id), "distinct agent IDs required")
    events = []
    humans = []
    seen = {}
    for m in sorted(messages, key=lambda x: x["inserted_at"]):
        need(m["chat_id"] == cfg["room"], "foreign room")
        signature = tuple(m.get(k) for k in (
            "inserted_at", "sender_type", "sender_id", "message_type", "content", "mention_names"
        ))
        if m["id"] in seen:
            need(seen[m["id"]] == signature, "conflicting copies of a message")
            continue
        seen[m["id"]] = signature
        if m["message_type"] != "text":
            continue
        if m["sender_type"].lower() == "user":
            humans.append(m)
            continue
        need(
            m["sender_type"].lower() == "agent" and m["sender_id"] in by_id,
            "unbound sender",
        )
        role = by_id[m["sender_id"]]
        body = m["content"].strip()
        if not body:
            continue
        first = body.splitlines()[0]
        match = MARK.fullmatch(first) or PART.fullmatch(first)
        if not match:
            need(not first.startswith("V3 "), "malformed receipt")
            continue
        kind = "PART" if first.startswith("V3 PART ") else match[1]
        need(AUTHORS[kind] == role, "wrong receipt owner")
        recipients = set(m.get("mention_names") or {})
        if kind == "PART":
            need(recipients == {ids[r] for r in ROLES[1:]}, "missing recipient")
            events.append((kind, int(match[1]), body))
        else:
            if kind != "STOP":
                need(recipients == {ids[r] for r in ROLES if r != role},
                     "missing or unexpected receipt recipient")
                need(bool(TAG.sub("", body.partition("\n")[2]).strip()), "missing evidence")
            if kind == "MEASURE":
                check_measurement(TAG.sub("", body.partition("\n")[2]).strip(),
                                  cfg.get("track", "exposure"))
            events.append((kind, int(match[2]), match[3]))
    need(
        len(humans) == 1 and humans[0]["sender_id"] not in by_id,
        "require exactly one owner dispatch",
    )
    original = humans[0]["content"].strip()
    need(
        humans[0]["inserted_at"] == min(m["inserted_at"] for m in messages if m["message_type"] == "text")
        and (not cfg.get("owner") or humans[0]["sender_id"] == cfg["owner"])
        and original.startswith("@[[" + ids["MLFlow"] + "]]")
        and TAG.sub("", original, count=1).strip() == cfg["task"],
        "wrong dispatch",
    )
    return events


def recipients(cfg, roles=ROLES[1:]):
    return " ".join("@[[" + cfg["ids"][r] + "]]" for r in roles)


def parts(cfg, n, read_spec):
    task = cfg["task"] + "\n\n" + read_spec(n)
    chunks = [task[i : i + 7200] for i in range(0, len(task), 7200)]
    names = recipients(cfg)
    return [
        f"V3 PART {n} {i}/{len(chunks)} {digest(task)}\n{names}\n---\n{chunk}\n--- END"
        for i, chunk in enumerate(chunks, 1)
    ]


def next_step(cfg, messages, head, verify, read_spec, verify_closed=None, *,
              verify_parts=None, through=4):
    events = index(messages, cfg)
    current = 1
    for verb, stage, _ in events:
        need(stage == current, "receipt outside the open stage")
        if verb == "CLOSE":
            current += 1
        elif verb == "STOP":
            return "STOP", None
    if verify_parts is not None:
        need(verify_parts == current, "assignment is not the open stage")
        if not any(k == "PART" and i == current for k, i, _ in events):
            return "INCOMPLETE", None
    frozen = {}
    for n in range(1, 5):
        # Never even open the next file until the prior close is visible.
        if n > 1 and not any(i == n and k == "PART" for k, i, _ in events):
            verify(n - 1, frozen[n - 1], {i: v for i, v in frozen.items() if i < n - 1})
        expected = parts(cfg, n, read_spec)
        sent = {}
        # A late record about another commit cannot erase a newer vote.
        votes = {}
        closed = latest = baseline = None
        for kind, i, data in events:
            if i != n:
                continue
            if kind == "PART":
                need(not closed and not votes, "late assignment")
                k = int(PART.fullmatch(data.splitlines()[0])[2])
                need(
                    k == len(sent) + 1
                    and k <= len(expected)
                    and expected[k - 1] == data,
                    "duplicate or altered part",
                )
                sent[k] = data
                continue
            need(len(sent) == len(expected), "work before complete assignment")
            need(not closed, "receipt after freeze")
            record = votes.setdefault(data, set())
            if kind == "BASELINE":
                need(not latest and not baseline, "duplicate or late baseline")
                baseline = data
            if kind == "BUILD":
                latest = data
            if kind in ("MEASURE", "REPAIR", "REJECT"):
                need("BUILD" in record, "decision before BUILD")
            if kind == "CLOSE":
                need(
                    data == latest and {"BUILD", "MEASURE", "ACCEPT"} <= record
                    and not record.intersection({"REJECT", "REPAIR"}),
                    "unsupported close",
                )
                if verify_closed:
                    verify_closed(n, data)
                closed = data
            elif kind in ("REJECT", "REPAIR"):
                record.add(kind)
            elif kind == "ACCEPT":
                need(
                    {"BUILD", "MEASURE"} <= record,
                    "acceptance lacks matching handoffs",
                )
                record.add(kind)
            else:
                record.add(kind)
        if closed:
            frozen[n] = closed
            if n == through:
                verify(n, closed, {k: v for k, v in frozen.items() if k < n})
                return "DONE", None
            continue
        need(not any(i > n for _, i, _ in events), "out of order")
        if verify_parts == n:
            # All observed parts have already matched exact bytes, sender and recipients.
            return ("VERIFIED" if len(sent) == len(expected) else "INCOMPLETE"), None
        for j, body in enumerate(expected, 1):
            if j not in sent:
                if n > 1:
                    verify(
                        n - 1,
                        frozen[n - 1],
                        {i: v for i, v in frozen.items() if i < n - 1},
                    )
                return "ASSIGN", body
        current_votes = votes.get(head, set())
        if current_votes.intersection({"REJECT", "REPAIR"}):
            return "REPAIR", None
        if head != latest or not {"BUILD", "MEASURE"} <= current_votes:
            return "WAIT_AUTHORS", None
        if "ACCEPT" not in current_votes:
            return "WAIT_REVIEW", None
        verify(n, head, frozen)
        return (
            "CLOSE",
            f"V3 CLOSE {n} {head}\n{recipients(cfg)}\nIndependent acceptance and measurement received. Isolated suites passed. See the matching receipts for limits and risks.",
        )
    raise ValueError("invalid sequence")


def history(room, channel="text"):
    need(channel in ("text", "attention"), "unexpected history channel")
    rows = []
    cursors = set()
    args = []
    while True:
        d = json.loads(
            command("band", "room", "messages", room, "--type", channel, "--json", *args)
        )
        rows.extend(d["messages"])
        if not d["has_more"]:
            return rows
        c = d["next_cursor"]
        need(c and c not in cursors and len(cursors) < 200, "incomplete room history")
        cursors.add(c)
        args = ["--cursor", c]


def receipt(cfg, messages, repo, reports, request, evidence):
    events = index(messages, cfg)
    kind, n, revision = request
    head = command("git", "rev-parse", "HEAD", cwd=repo)
    need(re.fullmatch(r"[a-f0-9]{7,40}", revision) and head.startswith(revision)
         and command("git", "rev-parse", "--verify", revision+"^{commit}", cwd=repo) == head,
         "pass the checked commit, not a moving ref")
    need(evidence != "Describe your actual results, evidence paths, decision and limits here."
         and 0 < len(evidence) <= 4000 and not re.search(r"@|(?m:^V3 )|\x00", evidence),
         "use plain evidence without mentions or protocol headers (1-4000 characters)")
    existing = {k for k, i, rev in events if i == n and rev == head}
    owner = AUTHORS[kind]
    names = recipients(cfg, tuple(r for r in ROLES if r != owner))
    header = f"V3 {kind} {n} {head}"
    if kind == "BUILD":
        evidence = build_record(repo, reports, n, head) + "\n" + evidence
    body = f"{header}\n{names}\n{evidence}"
    if kind in existing:
        # A retried post must confirm these exact observations, even after
        # reconciliation has cleared the pending intent. Never send a correction here.
        recorded = {
            m["content"].strip() for m in messages
            if m["message_type"] == "text" and m["sender_id"] == cfg["ids"][owner]
            and m["content"].strip().partition("\n")[0] == header
        }
        need(recorded == {body}, "recorded evidence differs, do not resend")
        return "RECORDED", None
    need(not existing.intersection({"ACCEPT", "REJECT"}), "review already decided")
    if kind == "MEASURE":
        check_measurement(evidence, cfg.get("track", "exposure"))
    if kind in ("MEASURE", "ACCEPT"):
        need("REPAIR" not in existing, "repair requires a new BUILD")
    if kind == "REPAIR":
        need("MEASURE" not in existing, "send new findings to the reviewer")
    if kind == "BASELINE":
        need(not any(i == n and k in ("BUILD", "BASELINE") for k,i,_ in events),
             "duplicate or late baseline")
        check_package(repo, n, head)
    need(kind in ("BASELINE", "BUILD") or "BUILD" in existing, "wait for BUILD on the checked commit")
    need(kind != "ACCEPT" or "MEASURE" in existing, "wait for matching MEASURE")
    frozen = {i: rev for k, i, rev in events if k == "CLOSE"}
    check_tree(repo, n, head, frozen)
    if kind == "ACCEPT":
        verify_build(messages, cfg, repo, reports, n, head)
        proof(reports, n, head, cfg.get("track", "exposure"))
    return "POST", body


def correction(cfg, messages, head, action, expired):
    """Only the coordinator may request evidence. A request never becomes a vote."""
    events = index(messages, cfg)
    n = 1 + sum(k == "CLOSE" for k, _, _ in events)
    have = {k for k, i, rev in events if i == n and rev == head}
    ids = cfg["ids"]
    start = max(m["inserted_at"] for m in messages if m.get("message_type") == "text"
                and m.get("sender_id") == ids["MLFlow"]
                and m["content"].strip().startswith(f"V3 PART {n} "))
    last_build = next((v for k, i, v in reversed(events) if k == "BUILD" and i == n), None)
    repair = (action == "REPAIR" or "BUILD" not in have) and any(
        (verb, n, last_build) in events for verb in ("REJECT", "REPAIR")
    )
    if repair:
        if not expired:
            return action, None
        # A component commit can change HEAD while the integrated repair is still missing.
        # Bind the reminder to the rejected handoff, never to a moving component commit.
        text = (f"Receipt check {n} {last_build}\n{recipients(cfg, ('MLCore',))}\n"
                "A review is still unresolved. Resume the existing repair if it paused. "
                "Coordinate with the component owner as needed, preserve the rejected commit, "
                "and post a new integrated BUILD only after testing it. If blocked, report "
                "the specific obstacle to the coordinator. No acknowledgement needed.")
        return request_once(cfg, messages, action, text)
    if "BUILD" not in have:
        if expired and last_build is None:
            # HEAD can move for every component. Remind once per stage, not per commit.
            text = (f"Receipt check {n} initial\n{recipients(cfg, ('MLCore',))}\n"
                    "No integrated BUILD yet. Check the runnable baseline first. If blocked, "
                    "report the missing dependency to MLFlow. No acknowledgement.")
            return request_once(cfg, messages, action, text)
        # A prose handoff may wake the writer. It cannot establish a BUILD.
        if not any(m.get("message_type") == "text" and m.get("sender_id") == ids["MLCore"]
                   and ids["MLFlow"] in (m.get("mention_names") or {})
                   and m["inserted_at"] > start and head in m["content"] and re.search(r"\bBUILD\b", m["content"])
                   for m in messages):
            return action, None
        role, verb = "MLCore", "BUILD"
    elif expired and "MEASURE" not in have:
        role, verb = "MLTune", "MEASURE"
    elif expired and action == "WAIT_REVIEW":
        role, verb = "MLProof", "ACCEPT"
    else:
        return action, None
    if role == "MLProof":
        instruction = (f"review decision. Use --post REJECT {n} {head} for a real defect. "
                       "Only after independent verification and isolated success use ACCEPT")
    else:
        instruction = ("MEASURE. Use REPAIR for a confirmed product fault, or report a blocked "
                       "measurement to MLFlow. Only for a complete valid comparison use MEASURE"
                       if verb == "MEASURE" else verb)
    text = (f"Receipt check {n} {head}\n{recipients(cfg, (role,))}\n"
            f"Missing {instruction}. Finish your own checks first. If ready, pipe your evidence "
            f"to python3 ../../factory/advance.py ../../factory/room.json --post {verb} {n} {head}. "
            "Choose one verb. Report an actual blocker instead if necessary. No acknowledgement.")
    return request_once(cfg, messages, action, text)


def request_once(cfg, messages, action, text):
    if any(m.get("sender_id") == cfg["ids"]["MLFlow"] and m.get("content","").strip() == text
           for m in messages):
        return action, None
    return "REQUEST", text


def publish(cfg, body, targets=ROLES[1:]):
    need(body.splitlines()[1:2] == [recipients(cfg, targets)], "missing direct recipients")
    msg = body
    for name in targets:
        msg = msg.replace(
            "@[[" + cfg["ids"][name] + "]]", "@" + cfg["handles"][name], 1
        )
    with tempfile.NamedTemporaryFile(mode="w", dir="/tmp", encoding="utf-8") as f:
        f.write(msg)
        f.flush()
        command("band", "send", cfg["room"], "--body-file", f.name)


def reconcile(cfg, read, decide, send, root, watch=0, *, sender="MLFlow"):
    # The room proves delivery. A crash between the intent and the observed
    # receipt is ambiguous, so do not resend on a timeout.
    deadline = time.monotonic() + watch
    root.mkdir(mode=0o700, exist_ok=True, parents=True)
    with (root / "owner.lock").open("a") as fd:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        pending = root / "uncertain"
        until = 0
        initial = None
        while True:
            messages = read()
            if pending.exists():
                key = pending.read_text().strip()
                if any(
                    m["sender_id"] == cfg["ids"][sender]
                    and m["chat_id"] == cfg["room"]
                    and digest(m["content"].strip()) == key
                    for m in messages
                ):
                    pending.unlink()
                elif time.monotonic() < until:
                    time.sleep(1)
                    continue
                else:
                    return "UNCERTAIN"
            action, body = decide(messages)
            if initial is None:
                initial = action
            if body is None:
                # A newly observed rejection must first be routed to the authors.
                waiting = action in ("WAIT_AUTHORS", "WAIT_REVIEW") or action == initial == "REPAIR"
                if waiting and time.monotonic() < deadline:
                    time.sleep(min(10, max(0, deadline - time.monotonic())))
                    continue
                return action
            # Re-read both the room and repository before committing an effect.
            if decide(read()) != (action, body):
                return "MOVED"
            with pending.open("x") as intent:
                intent.write(digest(body))
                intent.flush()
                os.fsync(intent.fileno())
            dfd = os.open(root, os.O_DIRECTORY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
            send(body)
            # Once a transition begins, finish its assignment and yield.
            if action == "CLOSE":
                deadline = 0
            until = time.monotonic() + 12


def assignment(packet, root, track):
    need(track in ("toy", "exposure"), "invalid track")
    file = "TASK-toy.txt" if track == "toy" else "TASK.txt"
    return (packet / file).read_text().strip().replace("{root}", str(root))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--verify-parts", type=int, choices=range(1, 5),
                      help="Read-only validation of the current assignment for recipients")
    mode.add_argument("--post", nargs=3, metavar=("VERB", "STAGE", "REVISION"),
                      help="Post a role-owned handoff with evidence read from stdin")
    mode.add_argument(
        "--deliver",
        action="store_true",
        help="Only from MLFlow in a fresh preconfigured rehearsal",
    )
    ap.add_argument(
        "--watch", type=int, choices=range(0, 901), metavar="0..900", default=0
    )
    a = ap.parse_args()
    if not a.deliver and a.watch:
        ap.error("--watch requires --deliver")
    cfg = json.loads(a.config.read_text())
    packet = Path(__file__).resolve().parent
    root = Path(cfg["root"]).resolve()
    track = cfg.get("track", "exposure")
    cfg["task"] = assignment(packet, root, track)
    if "task_digest" in cfg:
        need(digest(cfg["task"]) == cfg["task_digest"], "dispatch template changed")
    repo = root / "band-work" / "result"
    reports = root / "band-work" / "checks" / "live" / "proof"
    spec = root / "starfield-buildathon-2026" / "challenges" / track / "spec"
    need(
        all(
            re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", cfg["handles"][r])
            for r in ROLES
        ),
        "bad handle",
    )
    need(
        all(
            re.fullmatch(r"[a-f0-9-]{36}", v)
            for v in [cfg["room"], *[cfg["ids"][r] for r in ROLES]]
        ),
        "bad identifier",
    )

    role = "MLFlow"
    if a.post:
        kind, stage, revision = a.post
        need(kind in ("BASELINE", "BUILD", "MEASURE", "REPAIR", "ACCEPT", "REJECT")
             and stage in ("1","2","3","4"), "invalid handoff or stage")
        role = AUTHORS[kind]
        a.verify_parts = int(stage)
        need(not sys.stdin.isatty(), "pipe evidence on stdin")
        raw = sys.stdin.read(4002)
        need(len(raw) <= 4001, "evidence too long")
        evidence = raw.strip()
    deadline = time.monotonic() + a.watch

    def decide(messages):
        head = command("git", "rev-parse", "HEAD", cwd=repo)

        def checked(n, revision, old):
            gate(repo, reports, n, revision, old, track)
            verify_build(messages, cfg, repo, reports, n, revision)
            if cfg.get("starter"):
                check_lineage(repo, cfg["starter"], n, revision, index(messages, cfg))

        action, body = next_step(
            cfg,
            messages,
            head,
            checked,
            lambda n: (spec / f"stage-{n}.md").read_text(),
            lambda n, sha: proof(reports, n, sha, track),
            verify_parts=a.verify_parts,
        )

        if a.post:
            need(action == "VERIFIED", "incomplete or inactive assignment")
            if kind in ("BASELINE", "BUILD") and cfg.get("starter"):
                check_lineage(repo, cfg["starter"], int(stage), head, index(messages, cfg))
            return receipt(cfg, messages, repo, reports, (kind, int(stage), revision), evidence)
        if a.deliver and action in ("WAIT_AUTHORS", "WAIT_REVIEW", "REPAIR"):
            return correction(cfg, messages, head, action,
                              bool(a.watch) and time.monotonic() >= deadline)
        return action, body

    read = lambda: history(cfg["room"])
    if not (a.deliver or a.post):
        action, body = decide(read())
        print(action, body.splitlines()[0] if body else "")
        return

    def check_identity():
        d = json.loads(command("band", "status", "--json"))["data"]
        peer = d["peer"]
        need(
            d["state"] == "connected"
            and peer["agent_id"] == cfg["ids"][role]
            and peer["handle"].lstrip("@") == cfg["handles"][role]
            and any(
                s["room"] == cfg["room"] and s["presence"] == "live"
                for s in peer["host_sessions"]
            ),
            "actor must be attached to this exact room",
        )

    check_identity()

    def deliver(body):
        check_identity()
        targets = tuple(r for r in ROLES if r != role)
        if body.startswith("Receipt check "):
            targets = tuple(r for r in ROLES[1:] if recipients(cfg, (r,)) == body.splitlines()[1])
            need(len(targets) == 1 and role == "MLFlow", "invalid reminder")
        publish(cfg, body, targets)

    control = reports.parent / "control" / cfg["room"]
    print(
        reconcile(
            cfg,
            read,
            decide,
            deliver,
            control / role if a.post else control,
            a.watch, sender=role,
        )
    )


if __name__ == "__main__":
    main()
