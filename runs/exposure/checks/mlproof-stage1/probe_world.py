#!/usr/bin/env python3
"""Play published world_1 quarters against a running service and record loss/timing.

Uses only the published Stage 1 simulator API from the kickoff:
  world_1.make_quarter(seed), world_1.World(quarter, world_1.Http(url), 1).play(),
  world_1.audit(world)

Usage:
  probe_world.py --base-url URL --seeds 11,22,33 --out report.json [--largest] [--label name]
"""
from __future__ import annotations

import argparse
import json
import sys
import time

sys.path.insert(0, "/home/lab/work/starfield-buildathon-2026/challenges/exposure/test")
import world_1  # noqa: E402


def play_one(base_url, seed, largest):
    if largest:
        params = world_1.largest()
        quarter = world_1.make_quarter(seed, deployments=params["deployments"],
                                       teams=params["teams"], packages=params["packages"],
                                       advisories=params["advisories"], days=params["days"])
    else:
        quarter = world_1.make_quarter(seed)
    http = world_1.Http(base_url)
    world = world_1.World(quarter, http, 1)
    started = time.time()
    out = {"seed": seed, "largest": bool(largest)}
    try:
        result = world.play()
        world_1.audit(world)
        out.update({
            "ok": True,
            "loss": result.loss,
            "days": result.days,
            "calls": http.calls,
            "slowest": round(http.slowest, 4),
            "elapsed": round(time.time() - started, 2),
        })
    except Exception as e:
        out.update({
            "ok": False,
            "error": f"{type(e).__name__}: {e}",
            "calls": http.calls,
            "slowest": round(http.slowest, 4),
            "elapsed": round(time.time() - started, 2),
        })
    finally:
        http.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--seeds", default="7")
    ap.add_argument("--largest", action="store_true")
    ap.add_argument("--label", default="service")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    seeds = [int(s) for s in args.seeds.split(",") if s.strip()]
    results = []
    for seed in seeds:
        r = play_one(args.base_url, seed, args.largest)
        r["label"] = args.label
        results.append(r)
        print(json.dumps(r), flush=True)
    report = {
        "label": args.label,
        "base_url": args.base_url,
        "largest": bool(args.largest),
        "results": results,
        "total_loss": sum(r.get("loss", 0) for r in results if r["ok"]),
        "any_failed": any(not r["ok"] for r in results),
    }
    if args.out:
        with open(args.out, "w") as fh:
            json.dump(report, fh, indent=1)
    return 1 if report["any_failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
