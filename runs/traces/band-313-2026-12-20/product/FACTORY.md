# How Memory Leak works

> **Working notes for team review.** The team will write the final documents. See the [3.13 results and original history](../README.md).

The four seats have different authority. A developer can propose a build. The reviewer can keep it open even when the published tests pass. The coordinator can close it only when the measurements and review identify the same revision.

## Where we changed the factory

In practice run 3.12 we counted repair requests too early. The coordinator stopped Stage 4 after the second request. A change arrived 11 minutes 45 seconds later, with no new build, measurement or verdict. We do not know whether it would have passed.

We changed the instructions between runs. A repair stays open through a replacement build and a fresh verdict. Six hours per stage limits exploration. An active correction must still finish its review. A timer cannot approve work. We used a fresh room, identities, state and result history for 3.13. The team designed the process across rehearsals. The seats did the work inside this run.

## Who decides what

| Seat | Work | Boundary |
|---|---|---|
| NXFlow | Distribute the current brief in numbered parts, verify receipts and close a stage. | Cannot supply a missing measurement or decide correctness. |
| NXCore | Build the reference service and integrate the decision component. Own the API, state, dashboard and integration tests. | A BASELINE makes a package available. Only a complete BUILD opens review. |
| NXTune | Develop the planner against an agreed interface, then measure the integrated revision against the starting policy. | Measures its own component. Cannot approve it. |
| NXProof | Derive checks from the brief, review a clean clone, run the official isolated checks and return a verdict. | Can reject early. Acceptance requires matching measurements and isolated evidence. |

The four seats used OpenCode with `opencode-go/deepseek-v4.1-flash` through OpenCode Go at default effort. Separate reviewer ownership helps catch errors the authors miss. The seats share a model and machine. The reviewer is independent of authorship, with no guarantee of unbiased coverage. The isolated harness runs the submitted service separately from the tests.

## What happened in BAND

The text history has one owner dispatch, 148 seat messages and no attention records in the attention channel. The first and last seat texts were 19 Dec 2026 17:51:08 and 20 Dec 00:23:53 UTC, about 6 h 32 min 45 s apart. The owner dispatch to final CLOSE took 6 h 33 min 14 s. Use the full export for the official clock. The first BASELINE arrived 32 min 25 s after dispatch. It was a packaging milestone. The first integrated BUILD arrived at 1 h 02 min 31 s.

There were 8 integrated builds, 7 measurement receipts, 4 rejections, one explicit repair request and 4 closures. Each final stage folder matches the tree at its closure. The original bundle has 24 commits through `4212f576`. The operator installed the mandates in one commit, NXCore made 18 commits and NXTune made 5. The other seats contributed decisions and checks recorded in the room.

### Stage 4 took five builds

| Revision | Public checks in retained isolated report | Room outcome |
|---|---|---|
| `4f057bde` | 32/32 | REJECT. Subsequent changes tightened range, record and version validation. |
| `d2545c85` | No matching retained report verified | REJECT. The next revision checked withdrawal and exploit pairing, revisions and yank references. |
| `a9310ad3` | 32/32 | REJECT. The next revision enforced state invariants on import. |
| `68245ead` | 32/32 | REPAIR, then REJECT. The next two commits checked ordering and request days and optimized the planner. |
| `4212f576` | 32/32 | BUILD, MEASURE, ACCEPT and CLOSE on the same revision. |

The changes above come from the Git history. For a concrete example, compare `68245ead` with `640daac`. The latter changed both the state engine and regression tests. The first three stages each closed on the first integrated build. Every new stage began with a copy of the frozen predecessor. A negative verdict never transferred into an approval through elapsed time.

## Resource use

OpenCode 1.19.6 ran through BAND 0.6.3. The organizer usage command counted zero supported sessions because it reads Codex and Claude Code activity. The [organizer file](usage.json) is unchanged. Following the [participant guide](https://github.com/band-ai/starfield-buildathon-2026/blob/eaa253c6a54a2c5bb65bc094519f5508f76f1979/docs/participant-guide.md#the-repository-you-submit), we report OpenCode usage here. The four seats ran `opencode-go/deepseek-v4.1-flash`. After the run we summed the assistant token counters in each seat's dedicated OpenCode store, including cache reads.

| Seat | Total recorded tokens | Cache reads |
|---|---:|---:|
| NXFlow | 16,008,352 | 15,128,177 |
| NXCore | 186,218,860 | 182,241,152 |
| NXTune | 189,704,292 | 186,094,976 |
| NXProof | 117,750,245 | 113,775,198 |
| All seats | 509,681,749 | 497,239,503 |

OpenCode recorded 29 local sessions and 2,446 assistant records. One error record lacked a token total. We summed the 2,445 available `tokens.total` values. The reported components were 9,970,288 input, 1,093,845 output, 1,378,126 reasoning, 497,239,503 cache reads and zero cache writes. The components exceed the recorded total by 13 tokens across 12 NXCore records. We retained the recorded total. No missing values were estimated.

Cache reads account for 97.56% of the reported total. The local cost field sums to $0.00 under subscription access. The provider bill attributable to this run is unknown. We have no evidence that the service was free. The numbers cover only the four seat stores for this run. They exclude development experiments, infrastructure and post-run evaluation.

The following read-only query reproduces the totals per seat from its original OpenCode SQLite database. The databases stay private.

```sql
SELECT COUNT(DISTINCT session_id) AS sessions,
       COUNT(*) AS assistant_records,
       COUNT(json_extract(data, '$.tokens.total')) AS counted_records,
       SUM(json_extract(data, '$.tokens.total')) AS total,
       SUM(json_extract(data, '$.tokens.cache.read')) AS cache_read,
       SUM(json_extract(data, '$.cost')) AS recorded_cost
FROM message
WHERE json_extract(data, '$.role') = 'assistant'
```

## Evaluation limits

The planner weighs avoided exposure against newly introduced risk until the next eligible maintenance window and considers compatible bundles and shared slots. Daily exposure weights accumulate over a quarter. The values below are the reductions in aggregate loss recorded by NXTune in its accepted-build measurements relative to the team's own reference implementation. The scenarios and number of pairs differ between stages.

| Stage | Pairs | Loss reduction | Reported peak request |
|---|---:|---:|---:|
| 1 | 6 | 45.29% | 131.552 ms |
| 2 | 6 | 52.34% | 148.240 ms |
| 3 | 6 | 56.74% | 540.683 ms |
| 4 | 20 | 50.46% | 155.978 ms |

After the freeze we replayed all four folders from a clean clone at `4212f576` using the original event harness in isolated mode. Every supplied check passed. On the dashboard, a separate Chromium review covered stages 2 to 4 at 320, 390, 768 and 1440 pixels. The first 50 rows matched the API order for all five filter choices at each width. Refresh retained the filter, invalid access hid the fleet, and we saw no page errors or horizontal overflow. The due-day number lacks a clear visible label.

We also tried one newly generated 90-day Stage 4 quarter with interrupted upgrades. We ran the frozen service and a separate copy using only its bundled reference planner, one at a time on the same scenario. Each ran under Docker with two CPUs, 3 GiB and the public simulator's one-second request limit in host mode. The candidate completed 88 days and the control completed 56. Both stopped with simulator errors before the final audit. A diagnostic replay of the candidate timed out on POST /plans after 78 days. That replay identifies a latency risk. We lack endpoint-level evidence for the first two failures.

We count the incomplete candidate quarter as zero. We do not compare partial loss totals, average in the diagnostic replay or extrapolate an official score. The organizers use their own held quarters.

## Rebuilding the factory

The material below reconstructs the operating setup. It does not reinstall the completed service into a new room. To inspect the existing result, follow README.md. To reuse the factory, provision a disposable Linux x86-64 guest with Landlock ABI 3 or later, Python 3.12, Git, flock, Docker, BAND Desktop and CLI, OpenCode and a dedicated provider configuration. The launcher assumes the lab user's home and OpenCode binary locations shown in its source. Review those machine-specific paths first. Docker access means the guest is the security boundary.

1. From the submitted repository root, extract the five source blocks in the appendix with the snippet below. It copies only the four mandates into the kit. Keep the delivery outside the new guest's visible workspace.
2. In the guest, use a fresh absolute ROOT outside that kit. From the extracted kit, install the packet. Clone the pinned organizer release next to the factory. Install the harness dependencies before running the launcher checks.
3. Create four fresh local seats in one private room with only the owner. Give each its own mandate, Git identity, provider session, empty memory and state. Use the result checkout as the working directory, the matching lower-case launcher symlink as the command, and `acp` as its argument. Configure the model and effort above, pre-authorize the required actions in the isolated guest and disable questions. Keep credentials out of the working tree. Check for other standing instructions before binding.
4. Bind the four BAND session scopes in Flow, Core, Tune, Proof order. The binding writes a private configuration and a dispatch file. The owner sends the dispatch once to NXFlow with a real mention. No further human input, restarts or approvals follow. Preserve the room after closure.

```sh
python3 -B - <<'PY'
import hashlib, pathlib, re, shutil
p = pathlib.Path("memory-leak-kit")
p.mkdir(mode=0o700)
files = re.findall(r"^#### File ([A-Za-z0-9./_-]+)\n\nSHA256 ([a-f0-9]{64})\n\n```\w*\n(.*?)^```$", pathlib.Path("FACTORY.md").read_text(), re.M | re.S)
assert len(files) == 5
for name, digest, source in files:
    dest = p / name
    assert dest.resolve().is_relative_to(p.resolve())
    assert hashlib.sha256(source.encode()).hexdigest() == digest
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(source)
shutil.copytree("mandates", p / "factory/mandates")
PY
```

Run these preparation commands only in that new, dedicated environment. The recipient must have their own access and room. No code in this file runs automatically.

```sh
set -eu
cd memory-leak-kit
ROOT="$HOME/new-factory"
python3 -B factory/prepare.py --install --root "$ROOT" --track exposure
KIT="$ROOT/starfield-buildathon-2026"
git clone https://github.com/band-ai/starfield-buildathon-2026.git "$KIT"
git -C "$KIT" checkout --detach eaa253c6a54a2c5bb65bc094519f5508f76f1979
python3.12 -m venv "$KIT/.venv"
"$KIT/.venv/bin/python" -m pip install -r "$KIT/harness/requirements.txt"
"$KIT/.venv/bin/python" -m playwright install chromium
docker build -t df-harness-runner "$KIT/harness"
install -m 755 factory/reference-transaction "$ROOT/band-work/result/.git/hooks/reference-transaction"
for seat in nxflow nxcore nxtune nxproof
do
    "$ROOT/$seat" --test
done
```

After seat configuration, set the five shell variables below to your room and its session scopes.

```sh
python3 -B "$ROOT/factory/prepare.py" "$ROOM" --root "$ROOT" --track exposure --sessions "$FLOW" "$CORE" "$TUNE" "$PROOF"
```

Each seat uses its mandate's handoff command. The helper verifies the sender and recipients, the revision, the integrity of the assignment and the evidence on disk. NXFlow alone advances the room. On an uncertain delivery it looks for the original record before taking another action. A pending intent with no confirmation remains blocked. Review is still a human-designed protocol implemented by agents. A shared writable directory cannot independently attest to the contents of a report.

## Runtime appendix

The first four files are infrastructure. TASK.txt contains the separate, track-specific owner assignment with a workspace placeholder. It does not belong in any seat's standing instructions. To adapt this design to another problem, replace the assignment and adapt the track-specific harness checks and specification paths.

<details>
<summary>Expand the runtime sources and their SHA-256 digests</summary>

#### File factory/prepare.py

SHA256 77856d172d1d02621497c28aa98a8a1331b4d800263ef159b859be26e5a90e97

```python
"""Operator preflight for a new, empty rehearsal. Never sends to BAND."""

import argparse
import hashlib
import json
import os
import re
import shutil
from pathlib import Path

from advance import ROLES, assignment, command, digest, history, need


def practice_binding(peer, room, repo, role):
    """Existing IDs may be reused only in a development room with a fresh runtime."""
    sessions = [s for s in peer["host_sessions"] if s.get("room")]
    matches = [s for s in sessions if s["room"] == room]
    need(len(matches) == 1, "need one target session")
    current = matches[0]
    need(not current.get("provider_session_id"), "existing provider context")
    spawn = current["runtime"]["spawn"]
    need(Path(spawn["cwd"]).resolve() == repo.resolve()
         and spawn["command"] == str(repo.parents[1] / role.lower()),
         "target workspace mismatch")
    for other in sessions:
        if other["room"] == room:
            continue
        prior = other["runtime"]["spawn"]
        need(other.get("presence") == "dormant"
             and Path(prior["cwd"]).resolve() != repo.resolve()
             and prior["command"] != spawn["command"], "non-isolated previous session")


def check_mount(kickoff, track, image):
    """Read-only proof from inside Docker. Never pull an image or run a suite."""
    need(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/@-]*", image), "invalid image")
    expected = hashlib.sha256((kickoff / "harness/cli.py").read_bytes()).hexdigest()
    script = (
        "import hashlib, pathlib, sys; "
        "root = pathlib.Path('/work'); "
        "directory = root/'challenges'/sys.argv[1]/'test'; "
        "print(hashlib.sha256((root/'harness/cli.py').read_bytes()).hexdigest() "
        "if any(p.is_file() for p in directory.iterdir()) else 'empty')"
    )
    actual = command("docker", "run", "--rm", "--pull=never", "--network=none",
                     "--user", f"{os.getuid()}:{os.getgid()}",
                     "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                     "--mount", f"type=bind,src={kickoff},dst=/work,readonly",
                     "--entrypoint", "python", image, "-B", "-c", script, track)
    need(actual == expected, "Docker cannot see the selected kickoff or suite directory")


def check_starter(repo):
    expected = {f"mandates/{r.lower()}.md" for r in ROLES}
    files = command("git", "ls-tree", "-r", "--name-only", "HEAD", cwd=repo)
    need(set(files.splitlines()) == expected and
         command("git", "rev-list", "--count", "HEAD", cwd=repo) == "1",
         "start from one fresh commit containing only the four mandates")
    need(not command("git", "status", "--porcelain", "--ignored", cwd=repo)
         and not (repo / "mandates").is_symlink()
         and all((repo / name).is_file() and not (repo / name).is_symlink() for name in expected),
         "unexpected starter files or links")


def install(root, track):
    """Stage only runtime inputs in a new guest workspace. Never touch a room."""
    src = Path(__file__).resolve().parent
    launcher = src.parent / "infra/vm/launch"
    task = "TASK-toy.txt" if track == "toy" else "TASK.txt"
    inputs = ["prepare.py", "advance.py", task, *(f"mandates/{r.lower()}.md" for r in ROLES)]
    need(re.fullmatch(r"/[a-zA-Z0-9_./-]+", str(root)) and not root.is_relative_to(src.parent)
         and not src.is_relative_to(root), "choose a separate workspace")
    need(launcher.is_file() and all((src / p).is_file() for p in inputs), "missing kit files")
    # A single mkdir reserves this namespace. Even a partly installed root is never reused.
    root.mkdir(mode=0o700)
    kit = root / "factory"
    (kit / "mandates").mkdir(parents=True)
    for name in inputs:
        shutil.copyfile(src / name, kit / name)
    shutil.copyfile(launcher, root / "launch")
    (root / "launch").chmod(0o755)
    for role in ROLES:
        (root / role.lower()).symlink_to("launch")
    repo = root / "band-work/result"
    repo.mkdir(parents=True)
    for folder in ("proof", "probe"):
        (root / "band-work/checks/live" / folder).mkdir(parents=True)
    shutil.copytree(kit / "mandates", repo / "mandates")
    command("git", "init", "-q", cwd=repo)
    command("git", "add", "--", "mandates", cwd=repo)
    command("git", "-c", "user.name=Operator", "-c", "user.email=operator@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-qm", "Install four seat mandates", cwd=repo)
    check_starter(repo)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("room", nargs="?")
    ap.add_argument("--install", action="store_true",
                    help="Stage the minimal runtime packet in a new root and exit")
    ap.add_argument("--track", choices=("exposure", "toy"), required=True)
    ap.add_argument("--root", type=Path, default=Path.home() / "work")
    ap.add_argument("--sessions", nargs=4, metavar="SESSION")
    ap.add_argument("--practice-reuse", action="store_true",
                    help="Development only. Allow dormant identities in a distinct fresh runtime.")
    ap.add_argument("--runner-image", default="df-harness-runner",
                    help="Trusted prebuilt local image for a read-only Docker mount check")
    a = ap.parse_args()
    if a.install:
        if a.room or a.sessions or a.practice_reuse or a.root.is_symlink():
            ap.error("install requires an unused path and no room or sessions")
        install(a.root.resolve(), a.track)
        print("Installed local starter only. No seats created or contacted.")
        return
    if not a.room or not a.sessions:
        ap.error("binding requires a new room and four session scopes")
    root = a.root.resolve()
    here = Path(__file__).resolve().parent
    repo = root / "band-work" / "result"
    need(
        here == root / "factory" and re.fullmatch(r"/[a-zA-Z0-9_./-]+", str(root)),
        "review fixed task paths first",
    )
    need((root / "starfield-buildathon-2026/challenges" / a.track / "spec/stage-1.md").is_file(), "missing initial brief")
    need(not any((here / f).exists() for f in ("room.json", "dispatch.txt")), "already bound")
    check_starter(repo)
    check_mount(root / "starfield-buildathon-2026", a.track, a.runner_image)
    starter = command("git", "rev-parse", "--verify", "HEAD", cwd=repo)
    need(re.fullmatch(r"[a-f0-9]{40}", starter), "missing starter revision")
    ids = {}
    handles = {}
    for role, session in zip(ROLES, a.sessions):
        data = json.loads(command("band", "--session", session, "status", "--json"))[
            "data"
        ]
        peer = data["peer"]
        need(
            data["state"] == "connected" and peer["agent_name"] == role
            and (a.practice_reuse or Path(peer["cwd"]).resolve() == repo.resolve()),
            "seat name or connection mismatch",
        )
        need(
            any(s["room"] == a.room for s in peer["host_sessions"]),
            "seat outside target room",
        )
        need(
            (here / "mandates" / (role.lower() + ".md")).read_bytes()
            == (repo / "mandates" / (role.lower() + ".md")).read_bytes(),
            "installed mandate differs",
        )
        target = [s for s in peer["host_sessions"] if s.get("room") == a.room]
        need(len(target) == 1 and not target[0].get("provider_session_id"), "need fresh context")
        session_info = target[0]
        if session_info.get("presence") == "dormant":
            # BAND parks a bound ACP runtime before its first actual mention.
            runtime = session_info.get("runtime") or {}
            spawn = runtime.get("spawn") or {}
            thread = runtime.get("thread") or {}
            # BAND 0.6.3 may mask the parked model in status. Require the
            # settings of the exact room host, never fall back to its template.
            if not thread.get("model") and session_info.get("id"):
                thread = json.loads(command("band", "--session", session, "runtime",
                                            "settings", "--host-session", session_info["id"]))
            need(spawn.get("command") == str(root / role.lower())
                 and spawn.get("cwd") == str(repo)
                 and thread.get("model") == "opencode-go/deepseek-v4.1-flash"
                 and thread.get("approval_policy") == "approve-all",
                 "parked seat lacks the expected runtime or fresh context")
        else:
            need(session_info.get("presence") == "live", "need live or parked fresh context")
        if a.practice_reuse:
            practice_binding(peer, a.room, repo, role)
        else:
            need(all(not s["room"] or s["room"] == a.room for s in peer["host_sessions"]),
                 "seat also attached elsewhere")
        ids[role] = peer["agent_id"]
        handles[role] = peer["handle"].lstrip("@")
    need(
        len(set(ids.values())) == 4 and len(set(handles.values())) == 4,
        "duplicate seats",
    )
    owner = json.loads(command("band", "whoami", "--json"))["id"]
    participants = command("band", "room", "participants", a.room).splitlines()
    expected = {owner, *ids.values()}
    actual = [re.search(r"\bid=([a-f0-9-]{36})\)$", line) for line in participants]
    need(len(actual) == len(expected) == 5 and all(actual)
         and {m[1] for m in actual} == expected, "unexpected room membership")
    # BAND 0.6.3 includes permission changes in --type text pages.
    need(all(
        m.get("message_type") == "system"
        and m.get("system_event") == "agent_permissions_changed"
        and m.get("chat_id") == a.room
        and m.get("sender_type") == "Agent"
        and m.get("sender_id") in ids.values()
        for channel in ("text", "attention") for m in history(a.room, channel)
    ), "only an empty rehearsal room")
    task = assignment(here, root, a.track)
    need(re.fullmatch(r"[a-f0-9-]{36}", a.room)
         and all(re.fullmatch(r"[a-f0-9-]{36}", v) for v in ids.values())
         and all(re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", v) for v in handles.values()),
         "invalid room or handle")
    need(command("git", "rev-parse", "HEAD", cwd=repo) == starter, "starter moved")
    check_starter(repo)
    with (here / "dispatch.txt").open("x") as f:
        f.write("@" + handles["NXFlow"] + " " + task)
    with (here / "room.json").open("x") as f:
        json.dump(dict(starter=starter, practice_reuse=a.practice_reuse, room=a.room, root=str(root), ids=ids, handles=handles, owner=owner, track=a.track, task_digest=digest(task)), f)
    print("Prepared the single rehearsal dispatch locally. Nothing sent.")


if __name__ == "__main__":
    main()
```

#### File factory/advance.py

SHA256 c5470b31ac4189db150b816c9db9226e6f1f1b17d5023a1e47d62be4f91e59e8

```python
"""Foreground assignment and role-owned receipt tool. Default is read-only."""

import argparse
from datetime import datetime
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

ROLES = ("NXFlow", "NXCore", "NXTune", "NXProof")
AUTHORS = dict(
    BASELINE="NXCore",
    BUILD="NXCore",
    MEASURE="NXTune",
    REPAIR="NXTune",
    ACCEPT="NXProof",
    REJECT="NXProof",
    CLOSE="NXFlow",
    PART="NXFlow",
    STOP="NXFlow",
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
               and m["sender_id"] == cfg["ids"]["NXCore"]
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
        and original.startswith("@[[" + ids["NXFlow"] + "]]")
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


def stop_request(cfg, messages, repo, action, n, head, evidence):
    """A request to repair is never proof that the correction was tried."""
    need(action in ("REPAIR", "WAIT_AUTHORS", "WAIT_REVIEW"), "reconcile the current handoff first")
    events = index(messages, cfg)
    need(n == 1 + sum(k == "CLOSE" for k, _, _ in events), "wrong stage")
    reason, _, detail = evidence.partition("\n")
    need(reason in ("reason=budget", "reason=integrity", "reason=unavailable")
         and detail.strip() and len(evidence) <= 4000
         and not re.search(r"@|(?m:^V3 )|\x00", evidence), "document a specific terminal blocker")
    if reason == "reason=budget":
        # Use the BAND timestamp of the last part, never the initial dispatch.
        times = [datetime.fromisoformat(m["inserted_at"].replace("Z", "+00:00"))
                 for m in messages if m.get("message_type") == "text"
                 and m["sender_id"] == cfg["ids"]["NXFlow"]
                 and m["content"].strip().startswith(f"V3 PART {n} ")]
        need(times and all(t.tzinfo for t in times)
             and time.time() - max(times).timestamp() >= 6 * 3600, "six-hour stage budget still open")
        need(action == "REPAIR" and ("BUILD", n, head) in events
             and not command("git", "status", "--porcelain", cwd=repo),
             "finish the outstanding handoff first")
    return "POST", f"V3 STOP {n} {head}\n{recipients(cfg)}\n{evidence}"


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
                and m.get("sender_id") == ids["NXFlow"]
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
        text = (f"Receipt check {n} {last_build}\n{recipients(cfg, ('NXCore',))}\n"
                "A review is still unresolved. Resume the existing repair if it paused. "
                "Coordinate with the component owner as needed, preserve the rejected commit, "
                "and post a new integrated BUILD only after testing it. If blocked, report "
                "the specific obstacle to the coordinator. No acknowledgement needed.")
        return request_once(cfg, messages, action, text)
    if "BUILD" not in have:
        if expired and last_build is None:
            # HEAD can move for every component. Remind once per stage, not per commit.
            text = (f"Receipt check {n} initial\n{recipients(cfg, ('NXCore',))}\n"
                    "No integrated BUILD yet. Check the runnable baseline first. If blocked, "
                    "report the missing dependency to NXFlow. No acknowledgement.")
            return request_once(cfg, messages, action, text)
        # A prose handoff may wake the writer. It cannot establish a BUILD.
        if not any(m.get("message_type") == "text" and m.get("sender_id") == ids["NXCore"]
                   and ids["NXFlow"] in (m.get("mention_names") or {})
                   and m["inserted_at"] > start and head in m["content"] and re.search(r"\bBUILD\b", m["content"])
                   for m in messages):
            return action, None
        role, verb = "NXCore", "BUILD"
    elif expired and "MEASURE" not in have:
        role, verb = "NXTune", "MEASURE"
    elif expired and action == "WAIT_REVIEW":
        role, verb = "NXProof", "ACCEPT"
    else:
        return action, None
    if role == "NXProof":
        instruction = (f"review decision. Use --post REJECT {n} {head} for a real defect. "
                       "Only after independent verification and isolated success use ACCEPT")
    else:
        instruction = ("MEASURE. Use REPAIR for a confirmed product fault, or report a blocked "
                       "measurement to NXFlow. Only for a complete valid comparison use MEASURE"
                       if verb == "MEASURE" else verb)
    text = (f"Receipt check {n} {head}\n{recipients(cfg, (role,))}\n"
            f"Missing {instruction}. Finish your own checks first. If ready, pipe your evidence "
            f"to python3 ../../factory/advance.py ../../factory/room.json --post {verb} {n} {head}. "
            "Choose one verb. Report an actual blocker instead if necessary. No acknowledgement.")
    return request_once(cfg, messages, action, text)


def request_once(cfg, messages, action, text):
    if any(m.get("sender_id") == cfg["ids"]["NXFlow"] and m.get("content","").strip() == text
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


def reconcile(cfg, read, decide, send, root, watch=0, *, sender="NXFlow"):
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
    mode.add_argument("--stop", type=int, choices=range(1, 5), help="Coordinator only, documented terminal blocker on stdin")
    mode.add_argument("--post", nargs=3, metavar=("VERB", "STAGE", "REVISION"),
                      help="Post a role-owned handoff with evidence read from stdin")
    mode.add_argument(
        "--deliver",
        action="store_true",
        help="Only from NXFlow in a fresh preconfigured rehearsal",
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

    role = "NXFlow"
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
    if a.stop:
        need(not sys.stdin.isatty(), "pipe blocker evidence on stdin")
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

        if a.stop:
            if action == "STOP":
                return "STOP", None
            return stop_request(cfg, messages, repo, action, a.stop, head, evidence)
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
    if not (a.deliver or a.post or a.stop):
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
            need(len(targets) == 1 and role == "NXFlow", "invalid reminder")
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
```

#### File infra/vm/launch

SHA256 c9e3465cd78bbd5d9772b447d8edf3a4a9968d924bf75ba2b8637a14f86b7128

```python
#!/usr/bin/python3
"""Development launch template for the disposable x86-64 Linux guest."""

import ctypes as c
import json
import os
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
name = Path(sys.argv[0]).name
if name not in ("nxflow", "nxcore", "nxtune", "nxproof"):
    raise SystemExit("launch via a seat symlink")
state = root / "state" / name
state.mkdir(parents=True, exist_ok=True)
temp = root / "band-work" / "tmp"
temp.mkdir(exist_ok=True)
os.environ.update(
    TMPDIR=str(temp),
    TMP=str(temp),
    TEMP=str(temp),
    PLAYWRIGHT_BROWSERS_PATH="/home/lab/.cache/ms-playwright",
    XDG_DATA_HOME=str(state / "data"),
    XDG_STATE_HOME=str(state / "local"),
    XDG_CACHE_HOME=str(state / "cache"),
    PYTHONDONTWRITEBYTECODE="1",
)
# Scope the existing human-question ban to this seat process and its children.
# Preserve unrelated runtime settings. Fail before dispatch on malformed overrides.
config = json.loads(os.environ.get("OPENCODE_CONFIG_CONTENT") or "{}")
permissions = config.setdefault("permission", {})
if isinstance(permissions, str):
    permissions = config["permission"] = {"*": permissions}
for tool in ("question", "jam-runtime_AskUserQuestion"):
    permissions.pop(tool, None)
    permissions[tool] = "deny"
# Reject direct sample lookups through OpenCode, including reviewer tools.
# The official harness still reads the files internally to hash the suite.
for tool in ("read", "bash"):
    rules = permissions.get(tool, {})
    if isinstance(rules, str):
        rules = {"*": rules}
    if not isinstance(rules, dict):
        raise ValueError(f"unexpected {tool} permission")
    permissions.pop(tool, None)
    permissions[tool] = dict(rules)
    for pattern in ("*test_sample.py*", "*challenges/*/test/stage_*",
                    "*challenges/*/test/fixtures.py*", "*challenges/*/test/conftest.py*"):
        permissions[tool].pop(pattern, None)
        permissions[tool][pattern] = "deny"
os.environ["OPENCODE_CONFIG_CONTENT"] = json.dumps(config)
lib = c.CDLL(None, use_errno=True)


def checked(value):
    if value < 0:
        err = c.get_errno()
        raise OSError(err, os.strerror(err))
    return value


# Landlock filesystem rights through ABI 3 including truncate.
mask = c.c_uint64((1 << 15) - 1)
CREATE_RULESET, ADD_RULE, RESTRICT_SELF = 444, 445, 446
rs = checked(lib.syscall(CREATE_RULESET, c.byref(mask), 8, 0))


def allow(path, mode):
    if not Path(path).exists():
        return
    fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
    rule = (c.c_uint64 * 2)(mode, fd)
    checked(lib.syscall(ADD_RULE, rs, 1, c.byref(rule), 0))
    os.close(fd)


for d in (
    "/usr",
    "/etc",
    "/sys",
    "/proc",
    "/opt",
    "/var/lib",
    "/var/cache",
    "/home/lab/.config/opencode",
    "/run",
    "/home/lab/.cache/ms-playwright",
    root / "factory",
    root / "launch",
):
    allow(d, 13 if Path(d).is_dir() else 5)
kickoff = root / "starfield-buildathon-2026"
if name == "nxproof":
    # The unmodified harness computes suite_digest in its calling process.
    allow(kickoff, 13)
else:
    # READ_DIR on the parent alone grants no file reads. Avoid granting
    # READ_FILE on any ancestor of the samples, including the Git object store.
    allow(kickoff, 8)
    for item in (".venv", "harness", "docs"):
        allow(kickoff / item, 13)
    for item in ("README.md", "LICENSE", "kickoff-manifest.json"):
        allow(kickoff / item, 4)
    for track in ("exposure", "toy"):
        challenge = kickoff / "challenges" / track
        allow(challenge / "spec", 13)
        for module in ("world_1", "world_2", "world_3", "world_4", "held"):
            allow(challenge / "test" / (module + ".py"), 4)

for d in ("/dev", state, root / "band-work"):
    allow(d, mask.value)
# BAND accepts absolute body files in /tmp. Disallow directory listing, use TMPDIR for normal scratch.
allow("/tmp", mask.value & ~8)
checked(lib.prctl(38, 1, 0, 0, 0))
checked(lib.syscall(RESTRICT_SELF, rs, 0))
os.close(rs)
if sys.argv[1:] == ["--test"]:
    import subprocess

    for old in (
        root.parent,
        *(root / "state" / r for r in ("nxflow", "nxcore", "nxtune", "nxproof") if r != name),
    ):
        # Only the seat's own state and explicitly shared paths should be visible.
        try:
            os.listdir(old)
        except (FileNotFoundError, PermissionError):
            pass
        else:
            raise SystemExit("prior work visible")
    tasks = [p for p in (root / "factory/TASK.txt", root / "factory/TASK-toy.txt") if p.is_file()]
    if len(tasks) != 1:
        raise SystemExit("install only the selected task template")
    for p in (*tasks, root / "starfield-buildathon-2026/README.md"):
        try:
            fd = os.open(p, os.O_WRONLY)
        except PermissionError:
            pass
        else:
            os.close(fd)
            raise SystemExit("read-only file writable")
    # Check a child as well as the launcher. Probe access without printing
    # fixture data. A broader ancestor grant would make this test fail.
    if name != "nxproof":
        samples = kickoff / "challenges" / "exposure" / "test"
        for item in ("fixtures.py", "conftest.py", *(f"stage_{i}/test_sample.py" for i in range(1, 5))):
            try:
                with (samples / item).open("rb"):
                    raise SystemExit(f"unexpected sample access: {item}")
            except PermissionError:
                pass
        subprocess.run(
            [".venv/bin/python", "-B", "-c",
             "import sys; sys.path.insert(0, 'challenges/exposure/test'); import world_1, held"],
            cwd=kickoff, check=True,
        )
        print("sample reads denied, simulator imports passed", flush=True)
    else:
        subprocess.run(
            [".venv/bin/python", "-B", "-c",
             "from harness.provenance import suite_digest; "
             "print('reviewer stage 1 digest', suite_digest('exposure', ['1']))"],
            cwd=kickoff, check=True,
        )
    import tempfile

    with tempfile.NamedTemporaryFile(dir="/tmp", mode="w") as tmp:
        tmp.write("check")
        tmp.flush()
        assert Path(tmp.name).read_text() == "check"
    try:
        os.listdir("/tmp")
    except PermissionError:
        pass
    else:
        raise SystemExit("tmp listing permitted")
    print("old work denied, factory and kickoff read-only", flush=True)
    subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}"], check=True)
    subprocess.run(["opencode", "--version"], check=True)
    subprocess.run(
        [".venv/bin/python", "-m", "harness", "run", "--help"],
        cwd=root / "starfield-buildathon-2026",
        stdout=subprocess.DEVNULL,
        check=True,
    )
    sys.exit(0)
os.execv("/usr/local/bin/opencode", ["opencode", *sys.argv[1:]])
```

#### File factory/reference-transaction

SHA256 ad7808d114c67d0db9f5cf065d9583880f1bc06e0f684ff3026ae511d50c7898

```sh
#!/bin/sh
# A local development guard for a disposable, linear, single-branch checkout.
# Git invokes this hook before an update is committed, even with --no-verify.
set -eu
[ "$1" = prepared ] || exit 0
while read -r old new ref; do
    case "$ref" in
        refs/heads/*) ;;
        *) continue ;;
    esac
    if ! base=$(git rev-parse --verify -q "$ref"); then
        continue
    fi
    if ! git merge-base --is-ancestor "$base" "$new" 2>/dev/null; then
        echo "Refusing history rewrite on $ref. Keep the published commit and add a new commit." >&2
        exit 1
    fi
done
```

#### File factory/TASK.txt

SHA256 e8b4a766d9ac3ec710d2eb2383f27c9c9816aeed34604240ac865ab124500c0c

```
Coordinate Exposure in this new private room. This is the only human dispatch. Complete stages 1 to 4 in sequence. No human questions, approvals, messages outside this room, past work, hints, remote pushes or publishing. Use your configured mandates and the four assigned seats. Each assignment arrives in numbered V3 PART messages. Recipients wait for the last part, verify the assignment once with the read-only command in their mandate, and work from the complete messages. Never retype the parts to check them. Work from the specification alone. Never inspect later-stage materials or the details of a higher-stage probe. Only NXProof runs the published suite. Use the aggregate report for its outcome. Derive independent cases from the current specification. Do not open sample source or failure logs, copy fixtures, reuse existing products or branch on evaluation inputs.

The work root is {root}. Kickoff is starfield-buildathon-2026 under that root. The result repository is band-work/result and evidence goes outside it under band-work/checks/live. For stage N use challenges/exposure/spec/stage-N.md in kickoff. Deliver complete runnable source, Dockerfile, RUN.md and tests under stage-N/. NXCore starts every later stage by copying the frozen predecessor forward and committing that copy. Never change earlier folders. No symlinks, nested repos, history rewriting, global Git settings or cross-owner edits.

NXFlow alone owns assignment and closure. All other seats work only in their assigned role. Address peers in this room using their actual handles. Do not invoke another role's tools. A V3 PART is an assignment from the coordinator, not a new owner dispatch.

NXCore owns integration and durability. Split the current work by independently testable behavior. When a carried component needs little work, give NXTune another meaningful outcome from the current brief. Keep reviewers independent. Agree the interface with NXTune immediately. Run the reference first while NXTune develops separately. BASELINE only starts early checks. A full BUILD still needs the integrated result. For unchanged carried-forward components the preliminary handoff may cite identical Git blobs and an unchanged contract. Measure and review the exact integrated commit. If agents need the same resources for timing, take turns on those tests. Post BUILD for the full clean integrated commit, addressing NXProof, NXTune and NXFlow. Preserve exact revision, assumptions, tests and limitations. After a review decision confirm the frozen tree to NXFlow once if the coordinator has not yet closed it or a required next assignment is missing. Do not read any later material while checking. This is an evidence handoff, not a separate acceptance.

NXTune owns the candidate decision component from the agreed shared inputs to the result. NXCore supplies the working reference path. This includes any preparation specific to that behavior, the required reference comparison and tests of the agreed boundary. NXCore independently checks the returned result against the requirements when integrating. Minimize simulated quarter loss subject to correctness. Compare the specified starting policy and candidates on identical inputs, including fresh reserved cases. Use the published current or earlier world_N interface in challenges/exposure/test through World(make_quarter(seed), Http(url), N).play() and audit(world). Record paired losses, failed runs, latency and limitations. Serialize expensive trials. First send NXCore a component handoff without a V3 marker. On BUILD measure the integrated SHA end to end. Check shared costs and deferred consequences where the current brief specifies them. Compare total losses without assuming a method. Only for a complete valid run address MEASURE to NXProof, NXFlow and NXCore. Never optimize for particular seeds.

NXProof owns independent verification. Turn the complete brief into observable requirements before inspecting implementation. On BUILD, start reviewing a fresh clone of the exact revision while NXTune measures. Wait for the matching MEASURE before accepting. A concrete rejection can go directly to both authors without waiting. Check the current and prior suites, independently exercise requirements the samples miss, and check upgrade continuity where applicable. From kickoff run .venv/bin/python -m harness run --track exposure --repo <absolute-clean-clone> --stage N --mode isolated --out <new-absolute-directory>. Place final report.json under band-work/checks/live/proof/N-FULLSHA/ relative to the work root. Preserve failed attempts separately. Only post ACCEPT for that revision after the isolated run and independent verification pass. Post REJECT for a reproducible product defect. Report blocked infrastructure separately. Notify NXFlow and NXCore directly, and NXTune if relevant. The failed next-stage probe alone is expected.

For BASELINE, BUILD, MEASURE, REPAIR, ACCEPT and REJECT use only the role command in your mandate. It sends your evidence and verifies the room record. Do not type receipt headers. Reports on disk, chat summaries and task updates cannot replace this step. The reviewer already has the assignment. Finish after four confirmed closures or a verified terminal blocker under the coordinator mandate. A repair request opens work. Always hand a tested correction back for fresh integration, measurement and review.
```

</details>
