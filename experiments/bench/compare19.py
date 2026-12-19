"""Compare two complete sets of issue 19 scorer reports against four published key hashes.

The caller separately checks both BAND histories, isolated chains and the scoring
environment. Never load the draw itself or publish service errors or individual rows.
"""
import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

PROFILES = ((None,) * 3, (None,) * 3, ("standard", "shared", "staggered"),
            ("standard", "shared", "staggered", "interrupted"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def finite(n):
    return type(n) in (int, float) and math.isfinite(n)


def stage(report, n, digest):
    require(type(report["stage"]) is int and report["stage"] == n, "bad stage order")
    require(report["key_sha256"] == digest, "unmatched private key digest")
    rows = report["quarters"]
    require(Counter(q["profile"] for q in rows) == Counter(PROFILES[n-1]), "incomplete panel")
    groups = {}
    for q in rows:
        calls, peak, score = q["calls"], q["slowest_seconds"], q["score"]
        require(finite(q["start_loss"]) and q["start_loss"] > 0, "invalid reference")
        require(type(calls) is int and calls >= 0 and finite(peak) and peak >= 0, "invalid timing")
        require(finite(score) and score <= 100, "invalid estimate")
        if q["loss"] is None:
            require(score == 0, "broken quarter must score zero")
        else:
            require(calls and peak <= 1 and finite(q["loss"]) and q["loss"] >= 0
                    and "broke" not in q, "inconsistent completed quarter")
        groups.setdefault(q["profile"] or "all", []).append(score)
    mean = sum(q["score"] for q in rows) / len(rows)
    summary = dict(estimated_stage_score=round(mean, 1),
                   per_profile={p: round(sum(s) / len(s), 1) for p, s in groups.items()},
                   broken_quarters=sum(q["loss"] is None for q in rows),
                   slowest_seconds=max(q["slowest_seconds"] for q in rows))
    require(all(report[k] == v for k, v in summary.items()), "stale scorer summary")
    return mean, summary


def compare(hashes, ata, irem):
    require(len(hashes) == len(ata) == len(irem) == 4, "need four stages for each arm")
    require(len(set(hashes)) == 4 and all(re.fullmatch("[0-9a-f]{64}", h) for h in hashes),
            "need distinct published key digests")
    stages = []
    weighted = dict(ata=0., irem=0.)
    for n, (digest, left, right) in enumerate(zip(hashes, ata, irem), 1):
        row = dict(stage=n, key_sha256=digest)
        for side, report in (("ata", left), ("irem", right)):
            mean, row[side] = stage(report, n, digest)
            weighted[side] += n * mean / 10
        regressions = Counter()
        for a, b in zip(left["quarters"], right["quarters"]):
            require((a["profile"], a["start_loss"]) == (b["profile"], b["start_loss"]),
                    "different order or reference losses")
            if b["loss"] is not None and (a["loss"] is None or a["loss"] > b["loss"]):
                regressions[a["profile"] or "all"] += 1
        row["ata_worse_or_broken_vs_completed_irem"] = dict(regressions)
        stages.append(row)
    return dict(stages=stages, weighted_estimates={k: round(v, 2) for k, v in weighted.items()})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hashes", nargs=4, required=True)
    for name in ("ata", "irem"):
        p.add_argument("--" + name, nargs=4, type=Path, required=True)
    args = p.parse_args()
    try:
        out = compare(args.hashes, *([json.loads(path.read_bytes()) for path in files]
                                     for files in (args.ata, args.irem)))
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        p.exit(2, "Unmatched, missing or invalid comparison evidence. No estimates emitted.\n")
    print(json.dumps(out, indent=2, allow_nan=False))
