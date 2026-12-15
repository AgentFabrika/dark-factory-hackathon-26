"""Check committed product trees and archived results locally. No BAND or Docker."""
import csv
import json
import os
import subprocess
from pathlib import Path
from statistics import mean

from factory.advance import check_report, need

ROOT = Path(__file__).resolve().parent


def reports():
    for run in ("exposure", "toy-01", "toy-02", "toy-03"):
        root = Path("runs", run)
        track = run.split("-")[0]
        meta = json.loads((root / "trees.json").read_text())
        need(set(meta) == {f.name for f in root.glob("report-*.json")}, f"report set mismatch in {run}")
        last = (root / "REVISION").read_text().strip()
        need(meta[max(meta)]["revision"] == last, f"snapshot mismatch in {run}")
        for file, item in sorted(meta.items()):
            report = json.loads((root / file).read_text())
            n = int(Path(file).stem.split("-")[1])
            check_report(report, n, item["revision"], track)
            need(set(item["trees"]) == {"mandates"} | {f"stage-{k}" for k in range(1, n+1)}, file)
            for name, tree in item["trees"].items():
                path = str(root / name)
                git = ["git", "--no-optional-locks"]
                actual = subprocess.check_output(git + ["rev-parse", "HEAD:" + path], text=True).strip()
                need(actual == tree, f"source tree mismatch at {path}")
                subprocess.run(git + ["diff", "--quiet", "HEAD", "--", path], check=True)
            passed = sum(r["passed"] for r in report["checks"].values())
            print(f'{run} stage {n} / {item["revision"][:7]} / {passed} passed / source trees match')


def panel(path, names, size):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    need(len(rows) == len({r["seed"] for r in rows}) == size, path)
    for row in rows:
        for name in names:
            loss = int(row[name + "_loss"])
            score = round(100 * max(0, 1 - loss / int(row["start_loss"])), 1)
            need(score == float(row[name]), f'{name} score mismatch at {row["seed"]}')
    return rows


def metrics():
    ascent = panel("experiments/ascent/Exposure-72.csv", ("v3", "v4", "v4plus"), 72)
    fresh = [r for r in ascent if r["panel"].startswith("fresh_")]
    need(len(fresh) == 36 and sum(r["panel"] == "fresh_http" for r in fresh) == 12, "panel split")
    hz = Path("experiments/horizon")
    hold = panel(hz / "holdout.csv", ("v4plus", "horizon"), 12)
    for rows, names in [(fresh, ("v3", "v4", "v4plus")), (hold, ("v4plus", "horizon"))]:
        print(f'n={len(rows)}', *(f'{k}={mean(float(r[k]) for r in rows):.2f}' for k in names))
    loss = {int(r["seed"]): int(r["horizon_loss"]) for r in hold}
    loss.update({int(r["seed"]): int(r["v4plus_loss"]) for r in fresh})
    http = [json.loads(x) for x in (hz / "http.jsonl").read_text().splitlines()]
    need(len(http) == 3 and all(x["audit"] and x["loss"] == loss[x["seed"]] for x in http), "HTTP")
    print("Horizon HTTP parity:", sum(x["calls"] for x in http), "requests")


if __name__ == "__main__":
    os.chdir(ROOT)
    reports()
    metrics()
