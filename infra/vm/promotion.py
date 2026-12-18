"""Audit Factory5 receipts and a complete, precommitted four-stage development panel."""

import math
import re
from collections import Counter


def accepted_revision(records, stage):
    """Match a clean CLOSE to the last BUILD and the two independent verdicts."""
    sha = None
    verdicts = {}
    closed = False
    for r in records:
        if r.stage != stage or r.verb not in {
            "BUILD",
            "ACCEPT",
            "REJECT",
            "PASS",
            "FAIL",
            "CLOSE",
        }:
            continue
        if closed:
            raise ValueError("decision after close")
        if r.verb == "BUILD" and r.sender_id == "Builder":
            sha = r.sha
            verdicts.clear()
        elif r.verb == "CLOSE" and r.sender_id == "Conductor":
            if (
                not re.fullmatch("[a-f0-9]{40}", sha or "")
                or r.sha != sha
                or verdicts != {"Verifier": "ACCEPT", "Evaluator": "PASS"}
            ):
                raise ValueError("close lacks paired verdicts on latest build")
            closed = True
        elif (
            sha
            and r.sha == sha
            and (
                (r.sender_id == "Verifier" and r.verb in {"ACCEPT", "REJECT"})
                or (r.sender_id == "Evaluator" and r.verb in {"PASS", "FAIL"})
            )
        ):
            verdicts[r.sender_id] = r.verb
    if not closed:
        raise ValueError("stage still open")
    return sha


def complete(row):
    def valid(value):
        return type(value) in (int, float) and math.isfinite(value) and value >= 0

    peak = row.get("completed_peak_s", row.get("peak"))
    return (
        row.get("passed") is True
        and row.get("days") == 90
        and row.get("request_timeout", False) is False
        and valid(peak)
        and peak <= 1
        and valid(row.get("loss"))
    )


def compare_pairs(reference, candidate):
    """The caller must verify the same input commitment before comparing."""

    def index(rows):
        keyed = {r["index"]: r for r in rows}
        if (
            len(keyed) != len(rows)
            or set(keyed) != set(range(12))
            or Counter(r["stage"] for r in rows) != {1: 3, 2: 3, 3: 3, 4: 3}
        ):
            raise ValueError("missing, duplicate or unexpected panel entry")
        return keyed

    a, b = index(reference), index(candidate)
    if any(
        (a[i]["stage"], a[i]["profile"]) != (b[i]["stage"], b[i]["profile"]) for i in a
    ):
        raise ValueError("unmatched inputs")
    if not all(complete(row) for row in reference):
        raise ValueError("reference did not complete")
    failed = sorted(i for i in b if not complete(b[i]))
    if failed:
        return dict(failed=failed, improved=False, loss_delta=None)
    totals = Counter()
    for i, r in b.items():
        totals[f"{r['stage']}/{r['profile']}"] += r["loss"] - a[i]["loss"]
    delta = sum(totals.values())
    return dict(
        failed=[],
        loss_delta=delta,
        improved=delta < 0,
        wins=sum(b[i]["loss"] < a[i]["loss"] for i in b),
        by_profile=dict(totals),
        worse_profiles=sorted(k for k, v in totals.items() if v > 0),
    )
