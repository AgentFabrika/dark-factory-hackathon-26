"""Read the outcome of a room: what closed, how long, how much human input.

Usage: python3 factory5/metrics.py --room R [--seats PATH]
Reads room messages only. Spend is not read here.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import handoff
from handoff import HandoffError, _first_evidence, _parse_time, records


def metrics(messages: list[dict], seat_ids: dict[str, str], owner_ids: set[str]) -> dict:
    recs = records(messages, seat_ids)
    owner = [mm for mm in messages if mm.get("sender_id") in owner_ids]  # no time needed: the first is the dispatch
    bad = sum(1 for mm in messages if _parse_time(mm.get("inserted_at", "")) is None)
    assigned: dict[int, object] = {}
    closed: dict[int, object] = {}
    per_seat = {s: 0 for s in seat_ids}
    changed = nudges = 0
    rejected: dict[int, str | None] = {}  # stage -> sha of the latest verdict against it
    for r in recs:
        if not handoff._role_ok(r):
            continue  # a record from the wrong seat counts for nothing
        per_seat[r.sender_id] += 1
        t = _parse_time(r.at)
        if r.sender_id == "Conductor":
            if r.verb == "ASSIGN":
                assigned.setdefault(r.stage, t)
            elif r.verb == "CLOSE":
                closed.setdefault(r.stage, t)
            elif r.verb == "BLOCKED" and _first_evidence(r).startswith("NUDGED"):
                nudges += 1
        if r.verb in ("REJECT", "FAIL"):
            rejected[r.stage] = r.sha
        elif r.verb == "BUILD" and r.stage in rejected:
            if r.sha != rejected.pop(r.stage):
                changed += 1
    stages = sorted(closed)
    return {
        "stages_closed": stages,
        "stage_minutes": {s: (closed[s] - assigned[s]).total_seconds() / 60
                          for s in stages if s in assigned},
        "human_messages_after_dispatch": max(len(owner) - 1, 0),
        "rejections_changed_work": changed,
        "records_per_seat": per_seat,
        "nudges": nudges,
        "warnings": [f"unparseable inserted_at on {bad} messages"] if bad else [],
    }


def main(argv: list[str] | None = None, transport=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="metrics.py")
    ap.add_argument("--room", required=True)
    ap.add_argument("--seats", help="seats.json path (default: env FACTORY5_SEATS or factory5/seats.json)")
    a = ap.parse_args(argv)
    try:
        seats = handoff._load_seats(Path(a.seats) if a.seats else handoff._seats_path())
        ids = {k: v["id"] for k, v in seats.items()}
        msgs = (transport or handoff.BandTransport()).history(a.room)
    except (HandoffError, KeyError) as e:
        print(f"refused: {e}".replace("\n", " "), file=sys.stderr)
        return 2
    owners = {mm.get("sender_id") for mm in msgs if mm.get("sender_id") not in ids.values()}
    out = metrics(msgs, ids, owners)
    out["note"] = "every sender that is not a seat is counted as the human"
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
