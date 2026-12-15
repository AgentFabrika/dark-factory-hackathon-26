#!/usr/bin/env python3
"""Run MLProof's independent Stage 1 HTTP conformance probes.

Usage: python probe_api.py --base-url URL [--out report.json]
"""
from __future__ import annotations

import argparse
import json
import sys
import time

from probe_lib import Probe
from probe_g1 import g_health_auth, g_reset, g_validation
from probe_g2 import g_tokens, g_deployments
from probe_g3 import g_exposures, g_pagination
from probe_g4 import g_plans
from probe_g5 import g_idempotency, g_export_import
from probe_g6 import g_concurrency

GROUPS = [
    ("health_auth", g_health_auth),
    ("reset", g_reset),
    ("validation", g_validation),
    ("tokens", g_tokens),
    ("deployments", g_deployments),
    ("exposures", g_exposures),
    ("pagination", g_pagination),
    ("plans", g_plans),
    ("idempotency", g_idempotency),
    ("export_import", g_export_import),
    ("concurrency", g_concurrency),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--only", default=None)
    args = ap.parse_args()
    p = Probe(args.base_url)
    started = time.time()
    for name, fn in GROUPS:
        if args.only and name not in args.only.split(","):
            continue
        before = len(p.results)
        t0 = time.time()
        try:
            fn(p)
        except Exception as e:
            p.check(f"GROUP {name} crashed", False, repr(e))
        print(f"[{name}] {len(p.results) - before} checks in {time.time() - t0:.2f}s",
              flush=True)
    p.close()
    fails = [r for r in p.results if not r["ok"] and not r["warn"]]
    warns = [r for r in p.results if not r["ok"] and r["warn"]]
    report = {
        "base_url": args.base_url,
        "elapsed": round(time.time() - started, 2),
        "total": len(p.results),
        "failed": len(fails),
        "warned": len(warns),
        "results": p.results,
    }
    if args.out:
        with open(args.out, "w") as fh:
            json.dump(report, fh, indent=1)
    print(f"TOTAL {report['total']} FAILED {report['failed']} WARNED {report['warned']} in {report['elapsed']}s")
    for r in fails:
        print(f"FAIL: {r['name']} :: {r['detail']}")
    for r in warns:
        print(f"WARN: {r['name']} :: {r['detail']}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
