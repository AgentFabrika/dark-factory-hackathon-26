"""Isolated workspaces for an offline development trial. No previous service is copied."""

import os
import shutil
import subprocess as sp
from pathlib import Path

OP = Path(__file__).resolve().parent
BASE = OP.parent
HOME = Path.home()
ROOT = HOME / "exposure-dev39"
REPO = ROOT / "band-work/result"
KIT = ROOT / "factory"
ROLES = ("flow", "core", "tune", "proof")
MODEL = "opencode-go/deepseek-v4.1-flash"
PYTHON = ROOT / "starfield-buildathon-2026/.venv/bin/python"
os.umask(0o077)


def git(repo, *args):
    return sp.check_output(
        [
            "git",
            "-C",
            repo,
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "commit.gpgSign=false",
            *args,
        ],
        text=True,
        stderr=sp.PIPE,
        timeout=45,
    ).strip()


def spec(n):
    return (BASE / "kickoff/challenges/exposure/spec" / f"stage-{n}.md").read_text()


def prep():
    ROOT.mkdir()
    for d in (
        KIT,
        REPO,
        ROOT / "bin",
        ROOT / "proof",
        ROOT / "requests",
        OP / "records",
        OP / "turns",
    ):
        d.mkdir(parents=True)
    (KIT / "TASK.txt").write_text(
        "Offline development trial 3.9. No human messages. Read only the opened briefs and your local assignment. No BAND access."
    )
    (KIT / "stage-1.md").write_text(spec(1))
    launcher = (OP / "launch").read_text()
    (ROOT / "launch").write_text(launcher)
    (ROOT / "launch").chmod(0o700)
    shutil.copytree(BASE / "kickoff/.venv", PYTHON.parents[1], symlinks=True)
    (ROOT / "starfield-buildathon-2026/README.md").write_text(
        "Interpreter and dependencies only."
    )
    git(REPO, "init", "-qb", "main")
    git(
        REPO,
        "-c",
        "user.name=Operator",
        "-c",
        "user.email=operator@example.invalid",
        "commit",
        "--allow-empty",
        "-qm",
        "Initialize empty 3.9 development checkout",
    )
    (OP / "starter").write_text(git(REPO, "rev-parse", "HEAD"))
    for r in ROLES:
        work = ROOT / "band-work" / r
        work.mkdir()
        (ROOT / "state" / r).mkdir(parents=True)
        (ROOT / "bin" / r).symlink_to("../launch")
    for r in ROLES:
        print(r, flush=True)
        sp.run(
            [str(ROOT / "bin" / r), "--test"],
            cwd=ROOT / "band-work" / r,
            check=True,
            timeout=40,
        )


if __name__ == "__main__":
    prep()
