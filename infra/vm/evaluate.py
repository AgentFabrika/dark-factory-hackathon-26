"""Run isolated development checks and publish one blinded result per revision."""

import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from factory.advance import check_report
else:
    from advance import check_report

base = Path(__file__).resolve().parent
boot = base / "kickoff"
job_name = re.compile(r"([1-4])-([0-9a-f]{40})")
counts = {
    "collected",
    "passed",
    "failed",
    "errors",
    "skipped",
    "leaks",
    "fabrications",
    "xfailed",
    "deselected",
}


def cmd(*args, cwd=None):
    return subprocess.check_output(
        args, cwd=cwd, timeout=60, stderr=subprocess.DEVNULL, text=True
    ).strip()


def failed(sha, reason):
    # A failure may be consumed by the reviewer but can never pass check_report.
    return dict(
        revision=sha, state="error", claimed_stage=None, ready=False, failure=reason
    )


def project(raw, n, sha):
    if (
        not isinstance(raw, dict)
        or raw.get("revision") != sha
        or raw.get("mode") != "isolated"
        or raw.get("track") != "exposure"
        or raw.get("schema_version") != 2
        or raw.get("implementation_stage") != n
    ):
        return failed(sha, "invalid_report")
    if raw.get("state") == "error":
        return failed(sha, "startup" if not raw.get("checks") else "runner")
    if raw.get("state") != "completed" or raw.get("claimed_stage") != n:
        return failed(sha, "checks" if raw.get("state") == "completed" else "runner")
    if raw.get("overshoot") is not None or raw.get("share") != 1.0:
        return failed(sha, "checks")
    report = {
        k: raw.get(k)
        for k in (
            "schema_version",
            "track",
            "revision",
            "claimed_stage",
            "implementation_stage",
            "state",
            "mode",
            "share",
            "overshoot",
        )
    }
    report.update(checks={}, stages={})
    for i in map(str, range(1, int(n) + 1)):
        row = raw["checks"][i]
        report["checks"][i] = {
            k: v for k, v in row.items() if k in counts and type(v) is int
        }
        if raw["stages"].get(i) != "pass":
            return failed(sha, "checks")
        report["stages"][i] = "pass"
    try:
        check_report(report, int(n), sha)
    except (ValueError, KeyError, TypeError):
        return failed(sha, "checks")
    report["ready"] = True
    return report


def measure(repo, storage, n, sha):
    out = storage / "run"
    checkout = storage / "submission"
    try:
        cmd(
            "git",
            "clone",
            "--quiet",
            "--no-local",
            "--no-checkout",
            str(repo),
            str(checkout),
        )
        cmd(
            "git",
            "-c",
            "core.hooksPath=/dev/null",
            "checkout",
            "--quiet",
            "--detach",
            sha,
            cwd=checkout,
        )
        if cmd("git", "rev-parse", "HEAD", cwd=checkout) != sha:
            return failed(sha, "snapshot")
        with (storage / "runner.log").open("w") as f:
            proc = subprocess.run(
                [
                    str(boot / ".venv/bin/python"),
                    "-B",
                    "-m",
                    "harness",
                    "run",
                    "--track",
                    "exposure",
                    "--repo",
                    str(checkout),
                    "--stage",
                    n,
                    "--mode",
                    "isolated",
                    "--out",
                    str(out),
                ],
                cwd=boot,
                stdout=f,
                stderr=subprocess.STDOUT,
                timeout=850,
            )
        if not (out / "report.json").is_file():
            return failed(sha, "missing_report")
        report = project(json.loads((out / "report.json").read_text()), n, sha)
        if proc.returncode and report["ready"]:
            return failed(sha, "runner")
        return report
    finally:
        if checkout.exists():
            shutil.rmtree(checkout)


def check(root, job):
    match = job_name.fullmatch(job.name)
    if (
        not match
        or job.parent != root / "requests"
        or job.is_symlink()
        or not job.is_file()
    ):
        return
    n, sha = match.groups()
    repo = root / "band-work/result"
    dest = root / "proof" / job.name
    target = dest / "report.json"
    if target.is_file():
        job.unlink(missing_ok=True)
        return
    try:
        if cmd("git", "rev-parse", "HEAD", cwd=repo) != sha:
            job.unlink(missing_ok=True)
            return
        print(
            datetime.now(timezone.utc).isoformat(),
            root.name,
            job.name,
            "starting",
            flush=True,
        )
        storage = Path(
            tempfile.mkdtemp(prefix=f"{root.name}-{n}-{sha[:8]}-", dir=base / "results")
        )
        report = measure(repo, storage, n, sha)
    except subprocess.TimeoutExpired:
        report = failed(sha, "timeout")
    except (ValueError, TypeError, KeyError, AttributeError):
        report = failed(sha, "invalid_report")
    except (OSError, subprocess.SubprocessError):
        report = failed(sha, "runner")
    dest.mkdir(exist_ok=True)
    tmp = dest / "pending"
    tmp.write_text(json.dumps(report, indent=2))
    tmp.replace(target)
    job.unlink(missing_ok=True)
    print(
        datetime.now(timezone.utc).isoformat(),
        root.name,
        sha[:8],
        report.get("failure", "passed"),
        flush=True,
    )


if __name__ == "__main__":
    os.umask(0o077)
    roots = [Path.home() / ("exposure-dev" + num) for num in sys.argv[1:]]
    if not roots or not all(re.fullmatch(r"[0-9]+", x) for x in sys.argv[1:]):
        sys.exit("Usage: evaluate.py RUN_NUMBER ...")
    with (base / "evaluation.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        end = time.monotonic() + 48 * 3600
        while time.monotonic() < end:
            for root in roots:
                for job in sorted((root / "requests").glob("*")):
                    try:
                        check(root, job)
                    except Exception:
                        # If even receipt publication failed, preserve the job for inspection.
                        traceback.print_exc()
                        if job.exists():
                            job.rename(job.with_name("parked-" + job.name))
            time.sleep(2)
