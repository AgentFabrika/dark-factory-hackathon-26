"""Bounded same-stage repair. Progress can buy another attempt, never acceptance."""

import datetime
import hashlib
import re
import sqlite3
from pathlib import Path

from gates import load
from prep import OP, ROOT, PYTHON

STEPS = {
    "target": "Reproduce the smallest failing case before a focused change. Preserve passed checks.",
    "change": "Progress stalled. Stop tuning the same method. Diagnose a different cause or change the method. Check the old failing case and a fresh variation before reporting.",
    "stop": "No further repair. Preserve the unsuccessful revision and receipts.",
}


def probe_task(n):
    return f"""
Keep a standalone deterministic development replay checks/replay-{n}.py OUTSIDE the product.
If absent, create it now. Exercise the real service in a temporary copy of stage-{n}, on a free loopback port. Include repeated and varied state, cold calls and contention. Check correctness and count timeouts. Reuse the same script, generator and seed in later rounds. Keep new adversarial checks separate.
Execute this exact standalone shell command from your workspace:
{PYTHON} -B checks/replay-{n}.py
On success its only stdout must be one line of the form DF310 calls wrong over peak_ms, with four nonnegative numbers separated by spaces. The first three are integer counts. Count all requests, wrong or failed responses and requests over the deadline. Peak is the longest wall time in milliseconds, including timeouts. Never print guessed values. If this is unavailable explain the gap. This is diagnostic only, continue with independent measurements and the required final decision.
"""


def read_probe(n, tag):
    """Read only a numeric record from a completed probe in the measurement interval."""
    root = ROOT / "band-work/tune"
    script = root / f"checks/replay-{n}.py"
    turn = OP / "turns" / (tag + "-measure") / "result.json"
    db = ROOT / "state/tune/data/opencode/opencode.db"
    if not turn.is_file() or not db.is_file() or not script.is_file():
        return {}
    if script.resolve() != script or script.stat().st_size > 512000:
        return {}
    info = load(turn)
    bounds = [int(datetime.datetime.fromisoformat(info[k]).timestamp()*1000)
              for k in ("start", "finish")]
    command = f"{PYTHON} -B checks/replay-{n}.py"
    sql = """SELECT time_updated, substr(trim(json_extract(data,'$.state.output')),1,120)
        FROM part WHERE time_updated BETWEEN ? AND ?
        AND json_extract(data,'$.type')='tool' AND json_extract(data,'$.tool')='bash'
        AND json_extract(data,'$.state.status')='completed'
        AND json_extract(data,'$.state.metadata.exit')=0
        AND trim(json_extract(data,'$.state.input.command'))=?
        AND length(json_extract(data,'$.state.output')) < 120
        ORDER BY time_updated DESC LIMIT 1"""
    con = sqlite3.connect(db.as_uri()+"?mode=ro", uri=True, timeout=3)
    try:
        row = con.execute(sql, (*bounds, command)).fetchone()
    finally:
        con.close()
    if not row or script.stat().st_mtime_ns//1000000 > row[0]:
        return {}
    m = re.fullmatch(r"DF310 (\d{1,9}) (\d{1,9}) (\d{1,9}) (\d{1,9}(?:\.\d+)?)", row[1].strip())
    if not m:
        return {}
    calls, wrong, over = map(int,m.groups()[:3])
    peak = float(m[4])
    if calls < 1 or max(wrong,over) > calls or peak <= 0:
        return {}
    return dict(probe_sha256=hashlib.sha256(script.read_bytes()).hexdigest(),
                calls=calls, wrong=wrong, over=over, peak_ms=round(peak,3))


def observed(n, tag):
    try:
        return read_probe(n,tag)
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, OverflowError):
        return {}


def improved(old, new):
    # Keep all previous passes. Different probes and changed sample sizes are incomparable.
    for key in ("built", "isolated", "measured", "accepted"):
        if old[key] and not new[key]:
            return False
    gain = any(new[k] and not old[k] for k in ("built","isolated","measured","accepted"))
    a, b = old["probe"], new["probe"]
    if not a or not b or (a["probe_sha256"],a["calls"]) != (b["probe_sha256"],b["calls"]):
        return gain
    if b["wrong"] > a["wrong"] or b["over"] > a["over"]:
        return False
    return (gain or b["wrong"] < a["wrong"] or b["over"] < a["over"]
            or (a["over"] > 0 and b["peak_ms"] <= a["peak_ms"] * 0.9))


def route(history, current):
    """Use a high water mark. Oscillation and repeat submissions cannot reset the budget."""
    if any(h["revision"] == current["revision"] for h in history):
        return "stop", False
    best = None
    stale = 0
    for row in history + [current]:
        better = best is None or improved(best, row)
        if better:
            best, stale = row, 0
        else:
            stale += 1
    return ("stop" if stale >= 4 else "change" if stale >= 2 else "target",
            bool(history) and better)


def describe(history):
    lines = []
    for item in history[-3:]:
        p = item["probe"]
        lines.append(f"{item['revision'][:9]}: {item['blocker']}, replay: {p or 'not comparable'}")
    return "\n".join(lines)


def feedback(history, decision, reports):
    last = history[-1]
    previous = describe(history)
    return (STEPS[last["action"]] + "\nPrevious measurements from the same stage:\n" + previous
            + "\nFlow assignment:\n" + decision + "\nRecheck the blocker and preserve the prior cases. "
            "Compare before/after on the same workload. Report what changed and what remains uncertain.\n"
            + reports)
