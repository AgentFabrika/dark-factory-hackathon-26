"""Shared comparison table: score a stage folder on a fixed, private set of quarters (issue #19).

Operator tool, never given to seats. Run it with the kickoff's virtual environment, so the
simulator imports (`httpx`):

  <KICKOFF>/.venv/bin/python tools/compare/score.py key   --kickoff <KICKOFF> --stage N \
      --seeds <private seeds.json> --reference-url http://127.0.0.1:8081 --out <private key.jsonl.gz>
  <KICKOFF>/.venv/bin/python tools/compare/score.py score --kickoff <KICKOFF> --stage N \
      --key <private key.jsonl.gz> --url http://127.0.0.1:8080

`seeds.json`: {"1": [s, s, s], "2": [s, s, s], "3": {"<profile>": [s], ...}, "4": {...}}.
Stages 1 and 2 take a list; stages 3 and 4 map each `world_N.PROFILES` entry to its seeds.

`key` plays every quarter against a build of the stage's starting policy and stores the
quarter with its loss, in the format of the kickoff's `test/held.py`. `score` plays the same
quarters against a candidate and scores each as `held.quarter_score` does. A quarter the
service breaks (rule, request over 1 s, misreport) scores 0 and is counted as broken.
Each quarter starts with `POST /_test/reset`, so one running container serves all of them.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib
import json
import sys
from pathlib import Path


def _sim(kickoff: Path, stage: int):
    sys.path.insert(0, str(kickoff / "challenges" / "exposure" / "test"))
    return importlib.import_module(f"world_{stage}"), importlib.import_module("held")


def quarters(sim, stage: int, seeds, days: int | None = None):
    """Yield (profile, seed, quarter) for the stage's seeds."""
    extra = {"days": days} if days else {}
    if isinstance(seeds, list):
        for seed in seeds:
            yield None, seed, sim.make_quarter(seed, **extra)
        return
    unknown = set(seeds) - set(getattr(sim, "PROFILES", ()))
    if unknown:
        raise SystemExit(f"stage {stage} has no profile {sorted(unknown)}")
    for profile, chosen in seeds.items():
        for seed in chosen:
            yield profile, seed, sim.make_quarter(seed, profile=profile, **extra)


def play(sim, quarter: dict, url: str, stage: int) -> dict:
    service = sim.Http(url)
    entry: dict = {}
    try:
        played = sim.World(quarter, service, stage)
        played.play()
        sim.audit(played)
        entry["loss"] = played.result.loss
    except Exception as error:  # pylint: disable=broad-exception-caught
        entry.update(loss=None, broke=f"{type(error).__name__}: {error}"[:300])
    entry.update(calls=service.calls, slowest_seconds=round(service.slowest, 3))
    service.close()
    return entry


def make_key(a) -> int:
    sim, _ = _sim(a.kickoff, a.stage)
    seeds = json.loads(a.seeds.read_text())[str(a.stage)]
    rows = []
    for profile, _seed, quarter in quarters(sim, a.stage, seeds, a.days):
        got = play(sim, quarter, a.reference_url, a.stage)
        if got["loss"] is None:
            print(f"refused: the reference broke a quarter ({profile}): {got['broke']}", file=sys.stderr)
            return 2
        rows.append({"stage": a.stage, "profile": profile, "quarter": quarter, "start_loss": got["loss"]})
        print(f"stage {a.stage} {profile or '-'}: start_loss {got['loss']}, slowest {got['slowest_seconds']} s")
    with gzip.open(a.out, "wt", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    print(f"key {a.out} sha256 {hashlib.sha256(a.out.read_bytes()).hexdigest()}")
    return 0


def score(a) -> int:
    sim, held = _sim(a.kickoff, a.stage)
    with gzip.open(a.key, "rt", encoding="utf-8") as f:
        rows = [r for r in map(json.loads, f) if r["stage"] == a.stage]
    if not rows:
        print(f"refused: {a.key} holds no quarter of stage {a.stage}", file=sys.stderr)
        return 2
    out = []
    for row in rows:
        got = play(sim, row["quarter"], a.url, a.stage)
        got["score"] = 0.0 if got["loss"] is None else held.quarter_score(got["loss"], row["start_loss"])
        out.append({"profile": row["profile"], "start_loss": row["start_loss"], **got})
    profiles: dict = {}
    for q in out:
        profiles.setdefault(q["profile"] or "all", []).append(q["score"])
    report = {
        "stage": a.stage,
        "key_sha256": hashlib.sha256(a.key.read_bytes()).hexdigest(),
        "estimated_stage_score": round(sum(q["score"] for q in out) / len(out), 1),
        "per_profile": {p: round(sum(s) / len(s), 1) for p, s in profiles.items()},
        "broken_quarters": sum(q["loss"] is None for q in out),
        "slowest_seconds": max(q["slowest_seconds"] for q in out),
        "quarters": out,
    }
    print(json.dumps(report, indent=2))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("key", help="play the seeds against the starting policy; write the key")
    k.add_argument("--seeds", type=Path, required=True)
    k.add_argument("--reference-url", required=True)
    k.add_argument("--out", type=Path, required=True)
    k.add_argument("--days", type=int, help="shorter quarters, for a smoke test only")
    s = sub.add_parser("score", help="play the key's quarters against a candidate")
    s.add_argument("--key", type=Path, required=True)
    s.add_argument("--url", required=True)
    for x in (k, s):
        x.add_argument("--kickoff", type=Path, required=True)
        x.add_argument("--stage", type=int, choices=(1, 2, 3, 4), required=True)
    a = p.parse_args(argv)
    return make_key(a) if a.cmd == "key" else score(a)


if __name__ == "__main__":
    sys.exit(main())
