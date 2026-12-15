"""Operator preflight for a new, empty rehearsal. Never sends to BAND."""

import argparse
import json
import re
from pathlib import Path

from advance import ROLES, assignment, command, digest, history, need


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("room")
    ap.add_argument("--track", choices=("exposure", "toy"), required=True)
    ap.add_argument("--root", type=Path, default=Path.home() / "work")
    ap.add_argument("--sessions", nargs=4, required=True, metavar="SESSION")
    a = ap.parse_args()
    root = a.root.resolve()
    here = Path(__file__).resolve().parent
    repo = root / "band-work" / "result"
    need(
        here == root / "factory" and re.fullmatch(r"/[a-zA-Z0-9_./-]+", str(root)),
        "review fixed task paths first",
    )
    need((root / "starfield-buildathon-2026/challenges" / a.track / "spec/stage-1.md").is_file(), "missing initial brief")
    need(not command("git", "status", "--porcelain", cwd=repo), "dirty repository")
    need(
        not command("git", "ls-files", "stage-*", cwd=repo),
        "only a fresh rehearsal repository",
    )
    ids = {}
    handles = {}
    for role, session in zip(ROLES, a.sessions):
        data = json.loads(command("band", "--session", session, "status", "--json"))[
            "data"
        ]
        peer = data["peer"]
        need(
            data["state"] == "connected" and peer["agent_name"] == role
            and Path(peer["cwd"]).resolve() == repo.resolve(),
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
        for m in history(a.room)
    ), "only an empty rehearsal room")
    task = assignment(here, root, a.track)
    need(not (here / "room.json").exists(), "already bound")
    with (here / "dispatch.txt").open("x") as f:
        f.write("@" + handles["MLFlow"] + " " + task)
    with (here / "room.json").open("x") as f:
        json.dump(dict(room=a.room, root=str(root), ids=ids, handles=handles, owner=owner, track=a.track, task_digest=digest(task)), f)
    print("Prepared the single rehearsal dispatch locally. Nothing sent.")


if __name__ == "__main__":
    main()
