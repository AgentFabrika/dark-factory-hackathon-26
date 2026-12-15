"""Operator preflight for a new, empty rehearsal. Never sends to BAND."""

import argparse
import json
from pathlib import Path

from advance import ROLES, command, history, need


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("room")
    ap.add_argument("--root", type=Path, default=Path.home() / "work")
    ap.add_argument("--sessions", nargs=4, required=True, metavar="SESSION")
    a = ap.parse_args()
    root = a.root.resolve()
    here = Path(__file__).resolve().parent
    repo = root / "band-work" / "result"
    need(
        here == root / "factory" and root == Path("/home/lab/rehearsal3"),
        "review fixed task paths first",
    )
    need(not command("git", "status", "--porcelain", cwd=repo), "dirty repository")
    need(
        not command("git", "ls-files", "stage-*", cwd=repo),
        "only a fresh rehearsal repository",
    )
    need(not history(a.room), "only an empty rehearsal room")
    ids = {}
    handles = {}
    for role, session in zip(ROLES, a.sessions):
        data = json.loads(command("band", "--session", session, "status", "--json"))[
            "data"
        ]
        peer = data["peer"]
        need(
            data["state"] == "connected" and peer["agent_name"] == role,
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
        ids[role] = peer["agent_id"]
        handles[role] = peer["handle"].lstrip("@")
    need(
        len(set(ids.values())) == 4 and len(set(handles.values())) == 4,
        "duplicate seats",
    )
    need(not (here / "room.json").exists(), "already bound")
    (here / "dispatch.txt").write_text(
        "@" + handles["R3Flow"] + " " + (here / "TASK.txt").read_text()
    )
    with (here / "room.json").open("x") as f:
        json.dump(dict(room=a.room, root=str(root), ids=ids, handles=handles), f)
    print("Prepared the single rehearsal dispatch locally. Nothing sent.")


if __name__ == "__main__":
    main()
