"""Emit an allowlisted projection for the development archive. No raw agent text or inputs."""

import hashlib
import json
from pathlib import Path

from gates import TRACE, load
from prep import OP
from turn import metadata_reason


def status():
    records = []
    turns = []
    for p in TRACE.glob("*.json"):
        d = load(p)
        records.append(
            {
                k: d[k]
                for k in (
                    "stage",
                    "at",
                    "role",
                    "decision",
                    "revision",
                    "brief_hash",
                    "report_hash",
                    "failure",
                    "checks",
                    "files",
                    "round",
                    "matched",
                    "fresh",
                )
                if k in d
            }
        )
    for d in sorted((OP / "turns").iterdir()):
        if not (d / "progress.json").exists():
            continue
        done = (d / "result.json").exists()
        info = load(d / ("result.json" if done else "progress.json"))
        running = False
        if not done:
            try:
                running = (
                    Path("/proc") / str(info["pid"]) / "comm"
                ).read_text().strip() in ("opencode", "nice")
            except (OSError, FileNotFoundError):
                pass
        entry = {
            k: info[k]
            for k in (
                "stage",
                "role",
                "start",
                "finish",
                "seconds",
                "model",
                "prompt_hash",
                "steps",
                "tokens",
            )
            if k in info
        }
        entry.update(
            id=d.name,
            status="reported"
            if done
            else ("process_present" if running else "unconfirmed"),
            failed_attempts=len(list(d.glob("attempt-*.json"))),
        )
        if done:
            entry["output_sha256"] = hashlib.sha256(info["report"].encode()).hexdigest()
        failures = []
        for f in sorted(d.glob("attempt-*.json")):
            row = load(f)
            reason = metadata_reason(row)
            failures.append(
                dict(
                    start=row["start"],
                    finish=row["finish"],
                    seconds=row["seconds"],
                    exit_code=row["status"],
                    stop=reason
                    if reason in ("stop", "length", "error", "tool-calls")
                    else "unknown",
                )
            )
        entry["failures"] = failures
        entry["cutoffs"] = sum(f["stop"] == "length" for f in failures)
        entry["compact_retry"] = info.get("compact_retry", False)
        if info.get("request_hash"):
            entry["request_hash"] = info["request_hash"]
        turns.append(entry)
    revs = {r["stage"]: r["revision"] for r in records if r["decision"] == "frozen"}
    breakdown = {}
    for name in ["matched", "fresh"]:
        p = OP / "panel" / (name + ".json")
        if p.is_file():
            breakdown[name] = load(p)
    records.sort(key=lambda e: e["at"])
    turns.sort(key=lambda e: e["start"])
    state = (
        "awaiting-review" if (TRACE / "trial-finished.json").exists() else "incomplete"
    )
    return dict(
        trial="3.9, empty start, offline",
        state=state,
        starter=(OP / "starter").read_text(),
        opened=[r["stage"] for r in records if r["decision"] == "open"],
        verified=revs,
        turns=turns,
        records=records,
        measured=len(list((OP / "panel").glob("*39-*.json"))),
        comparison=breakdown,
    )


if __name__ == "__main__":
    print(json.dumps(status(), indent=2))
