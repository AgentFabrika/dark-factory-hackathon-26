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
        f.write("@" + handles["MLFlow"] + " " + task)
    with (here / "room.json").open("x") as f:
        json.dump(dict(starter=starter, practice_reuse=a.practice_reuse, room=a.room, root=str(root), ids=ids, handles=handles, owner=owner, track=a.track, task_digest=digest(task)), f)
    print("Prepared the single rehearsal dispatch locally. Nothing sent.")


if __name__ == "__main__":
    main()
