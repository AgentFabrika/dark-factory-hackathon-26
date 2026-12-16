"""Check committed product trees and archived results locally. No BAND or Docker."""
import csv
import json
import os
import shutil
import subprocess
from pathlib import Path
from datetime import datetime
from statistics import mean
from tempfile import TemporaryDirectory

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


def dev31():
    from experiments.bench.compare_exposure import ORIGINAL, SEEDS, load, scores

    bench = Path("experiments/bench")
    data = bench / "results"
    src = str(bench / "dev31/stage-1")
    git = ["git", "--no-optional-locks"]
    tree = subprocess.check_output(git + ["rev-parse", "HEAD:" + src], text=True).strip()
    need(tree == "f97a61f4264dc813330661431e492f220c1b612d", "dev31 snapshot")
    subprocess.run(git + ["diff", "--quiet", "HEAD", "--", src], check=True)
    with TemporaryDirectory() as temp:
        # A private disposable repository leaves the archive index and files untouched.
        local = git + ["-C", temp]
        subprocess.run(local + ["init", "-q"], check=True)
        shutil.copytree(src, Path(temp) / "stage-1", ignore=shutil.ignore_patterns("__pycache__"))
        subprocess.run(local + ["add", "stage-1"], check=True)
        write = local + ["write-tree", "--prefix=stage-1/"]
        need(subprocess.check_output(write, text=True).strip() == tree, "unexpected source files")
        patch = str((bench / "dev31/bdebe6f.patch").resolve())
        subprocess.run(local + ["apply", "--index", "--unidiff-zero", patch], check=True)
        need(subprocess.check_output(write, text=True).strip() ==
             "80a6e23cd0bdbe304e9d30498ffdd9eaac986d0e", "repair mismatch")
    evidence = json.loads((data / "isolated-bdebe6f.json").read_text())
    check_report(evidence, 1, "bdebe6f939d089fe8199e8f655bd9b698479bff3", "exposure")
    print("Dev 3.1 / bdebe6f / verified repair and isolated report fields", evidence["checks"]["1"]["passed"])
    probes = json.loads((data / "probes-bdebe6f.json").read_text())
    close = json.loads((data / "closure-bdebe6f.json").read_text())
    need(close["revision"] == probes["revision"] == evidence["revision"]
         and close["tree"] == "80a6e23cd0bdbe304e9d30498ffdd9eaac986d0e"
         and close["track"] == "exposure" and close["stage"] == 1, "mismatched closure")
    expected = {"cache-concurrency": 88, "cache-invalidation": 72, "durability": 23,
                "stage1": 690, "stress": 25, "volume": 24}
    need(set(probes["suites"]) == set(expected), "missing suite")
    for name, n in expected.items():
        test = probes["suites"][name]
        need(test["passed"] == test["total"] == n and test["failed"] == 0, name)
    steps = ("dispatch", "build", "measure", "accept", "close", "next_part_1",
             "next_part_2", "next_part_3")
    times = [datetime.fromisoformat(close["melbourne"][k]) for k in steps]
    need(all(a < b for a,b in zip(times,times[1:])) and
         times[2] < datetime.fromisoformat(evidence["finished_at"]) < times[3], "receipt order")
    print("Dev 3.1 / recorded checks", sum(expected.values()), "closure", times[4].isoformat())
    with open("experiments/ascent/Exposure-72.csv", newline="") as f:
        start = {int(r["seed"]): int(r["start_loss"]) for r in csv.DictReader(f)
                 if r["panel"] == "fresh_http"}
    need(set(start) == SEEDS, "starting scores")
    old = load([ORIGINAL])
    trial = load([data / "exposure-d2d8e2b-340001.jsonl"])
    repaired = load([data / "exposure-bdebe6f-340001.jsonl"])
    need(all((trial[i]['loss'], trial[i]['calls']) == (repaired[i]['loss'], repaired[i]['calls'])
             for i in SEEDS), "HTTP changed after repair")
    for rev, late in (("d2d8e2b", 103), ("bdebe6f", 0)):
        with (data / f"burst-{rev}.jsonl").open() as f:
            *batches, reset = map(json.loads, f)
        need(reset == {"reset": True, "validated": 350}, "reset")
        need([b["kind"] for b in batches] == ["summary","mixed"] * 3 + ["after-write"],
             "burst coverage")
        need(all(b["n"] == 50 and 0 <= b["over_1s"] <= 50 and
                 0 < b["median"] <= b["p95"] <= b["peak"] for b in batches), "latencies")
        need(sum(b["over_1s"] for b in batches) == late, "late reads")
        print(f"Dev 3.1 / {rev} {late}/350 late, peak {max(b['peak'] for b in batches)}s")
    for rows in (old, trial, repaired):
        points, bad = scores(rows, start)
        need(not bad, f"incomplete HTTP record {bad}")
        print("Dev 3.1 / HTTP", round(mean(points.values()), 3), sum(r["calls"] for r in rows.values()))
    with (data / "factorial-eee2730.csv").open(newline="") as f:
        panel = list(csv.DictReader(f))
    need(len(panel) == 12 and {int(x["seed"]) for x in panel} == SEEDS, "diagnostic panel")
    for row in panel:
        s = int(row["seed"])
        need(int(row["start_loss"]) == start[s]
             and int(row["diagnose-original"]) == trial[s]["loss"]
             and int(row["old_loss"]) == int(row["ties-one-day"]) == old[s]["loss"], "parity")
    with (data / "holdout-d2d8e2b.csv").open(newline="") as f:
        fresh = list(csv.DictReader(f))
    need(len(fresh) == 12 and {int(r["seed"]) for r in fresh} == set(range(761291,761303)), "holdout")
    need(all(0 <= int(r["old"]) == int(r["ties-one-day"]) < int(r["original"]) < int(r["starting"])
             for r in fresh), "holdout comparison")
    for policy in ("original", "ties-one-day"):
        points = [round(100*max(0, 1-int(r[policy])/int(r["starting"])), 1) for r in fresh]
        print(f"Dev 3.1 / offline {policy} {mean(points):.3f}")
    with (data / "transport-d2d8e2b.csv").open(newline="") as f:
        pairs = list(csv.DictReader(f))
    need(len(pairs) == 3 and {int(x["seed"]) for x in pairs} == {340001,340003,340009}, "transport")
    need(all(int(r["loss"]) == trial[int(r["seed"])]["loss"]
             and int(r["calls"]) == trial[int(r["seed"])]["calls"]
             and 0 < float(r["nodelay_s"]) < float(r["original_s"]) for r in pairs), "transport parity")
    print("Dev 3.1 / three paired times", *[round(sum(float(r[k]) for r in pairs), 3)
                                            for k in ("original_s", "nodelay_s")])


def dev33():
    data = Path("experiments/bench/dev33")
    with (data / "worlds.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    results = {(int(r["seed"]), r["rev"]): r for r in rows}
    with open("experiments/ascent/Exposure-72.csv", newline="") as f:
        start = {int(r["seed"]): int(r["start_loss"]) for r in csv.DictReader(f)
                 if r["panel"] == "fresh_http"}
    calibration, dev, reserved = {1, 4242}, set(range(340001, 340013)), set(range(962241, 962253))
    ref = "86ffb52"
    original = {"d68a843", "84b59e2", ref}
    variants = {"wait", "deadline", "forecast", "discount", "capacity", "residual", "both", "horizon"}
    panels = [(calibration, original), (dev, original | variants),
              (reserved, {"starting", ref, "both", "horizon", "v4plus"})]
    need(set(start) == dev and len(rows) == len(results) == 198 and
         set(results) == {(s, p) for seeds, policies in panels for s in seeds for p in policies},
         "dev33 panel coverage")
    need(all(r["audit"] == "pass" and int(r["days"]) == 90 and int(r["loss"]) > 0 and
             len(bytes.fromhex(r["plans"])) == 32 for r in rows), "dev33 invalid quarter")

    def loss(s, p):
        return int(results[s, p]["loss"])

    for s in calibration | dev:
        for key in ("plans", "loss"):
            need(results[s, "84b59e2"][key] == results[s, ref][key], "planner change")
    start.update({s: loss(s, "starting") for s in reserved})
    for seeds, policies in panels[1:]:
        for p in sorted(policies - {"starting"}):
            points = [round(100 * max(0, 1 - loss(s, p)/start[s]), 1) for s in seeds]
            wins = sum(loss(s, p) < loss(s, ref) for s in seeds)
            print(f"Dev 3.3 / {min(seeds)} / {p} {mean(points):.3f} ({wins}/12 vs {ref})")
        need(all(loss(s, "horizon") < loss(s, ref) for s in seeds), "dev33 gain")
    data = json.loads((data / "evidence.json").read_text())
    for name, sha in [("candidate", "23ca3bd57809d40c7b0da6b4a753f5736baeaa97"),
                      ("horizon", "18a4148dae0b963edb379beb6f357b427c2d6d45"),
                      ("ab64767", "ab6476791b63845afca54f586fd635049d28f83d")]:
        report = data["isolated"][name]
        check_report(report, 1, sha)
        need(report["checks"]["1"]["passed"] == 8, "dev33 suite size")
    series = data["http"]
    for name, seeds in (("before", calibration), ("candidate", calibration), ("before-nodelay", {1}),
                        ("horizon", {340001, 962241, 962242})):
        need({r["seed"] for r in series[name]} == seeds and len(series[name]) == len(seeds), "HTTP seeds")
        for r in series[name]:
            need(r["audit"] == "pass" and r["days"] == 90 and r["calls"] > 0 and
                 r["loss"] == loss(r["seed"], "horizon" if name == "horizon" else ref), "HTTP parity")
    stress = data["stress"]
    for key in ("before", "before-nodelay", "agent86ffb52", "agent8baf290", "agentab64767", "candidate", "horizon"):
        sample = stress[key]
        repaired = key in ("candidate", "horizon", "agent8baf290", "agentab64767")
        need([r[0] for r in sample["plans"]] == [3, 4, 5] and
             [r[2] for r in sample["plans"]] == [r[2] for r in stress["before"]["plans"]] and
             all(r[1] > 0 and (r[1] <= 1) == repaired for r in sample["plans"]), "stress parity")
        need(len({r["case"] for r in sample["imports"]}) == len(sample["imports"]) == 4 and
             all(r["state_unchanged"] and r["status"] == (422 if repaired else 500)
                 for r in sample["imports"]), "import probes")
    print("Dev 3.3 / 198 audited quarters, 8 HTTP loss matches, 3 isolated reports")


def dev33_handoff():
    folder = Path("experiments/bench/dev33")
    record = json.loads((folder / "closure.json").read_text())
    rev = "ab6476791b63845afca54f586fd635049d28f83d"
    need(record["revision"] == rev and record["development_only"] is True and
         len(record["owner_posts"]) == 2, "assisted development run only")
    events = record["events"]
    need([e["time"] for e in events] == sorted(e["time"] for e in events), "receipt order")
    chain = [(e["event"], e["role"]) for e in events if e["revision"] == rev]
    need(chain == [("BUILD", "R3Core"), ("MEASURE", "R3Tune"), ("ACCEPT", "R3Proof"),
                   ("CLOSE", "R3Flow")], "dev33 handoff sequence")
    need(record["missing_from_head"] == [events[0]["revision"]] and
         events[0]["revision"].startswith("46381dc"), "known rewritten build")
    need(any(e["event"] == "REJECT" and e["revision"].startswith("84b59e2") for e in events),
         "missing rejection")
    check_report(record["report"], 1, rev)
    for name, count in (("probes", 1174), ("durability", 62)):
        info = record[name]
        need(info["passed"] == info["total"] == count and info["failed"] == 0, name)
    roles = {role for _, role in chain}
    edges = {(e["sender"], e["to"]) for e in record["directed_mentions"] if e["count"] > 0}
    need(edges == {(a, b) for a in roles for b in roles if a != b}, "missing directed exchange")
    need(set(record["opencode"]) == roles and record["spend"] is None, "usage coverage")
    with TemporaryDirectory() as tmp:
        dst = Path(tmp) / "stage-1"
        shutil.copytree(folder / "stage-1", dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copyfile(folder / "RUN-ab64767.md", dst / "RUN.md")
        git = ["git", "-C", tmp, "-c", "core.hooksPath=/dev/null"]
        for args in (["init", "-q"], ["add", "-f", "stage-1"]):
            subprocess.run(git + args, check=True)
        for name in ("8baf290.patch", "ab64767.patch"):
            subprocess.run(git + ["apply", "--index", "--unidiff-zero", str((folder/name).resolve())],
                           check=True)
        tree = subprocess.check_output(git + ["write-tree", "--prefix=stage-1/"], text=True).strip()
        need(tree == record["tree"] == "489a5e3b3a60c5d2d2a484ca32d8dac1e4b85dff", "dev33 tree")
    start = datetime.fromisoformat(record["owner_posts"][0])
    finish = datetime.fromisoformat(events[-1]["time"])
    print("Dev 3.3 / assisted, verified stage 1 tree and evidence, elapsed", finish-start)


def dev33_stage_two():
    """Validate the lab snapshot and completed observations without executing any service."""
    import hashlib
    root = Path("experiments/bench/dev33/stage2")
    data = json.loads((root/"results.json").read_text())
    need(data["revision"] == "ea10a55df8f5aafa5a388d12131eb3ea0280d3d9"
         and data["kind"] == "development" and data["stage"] == 2, "stage 2 identity")
    blobs = {}
    for f in sorted((root/"service").rglob("*.py")):
        contents = f.read_bytes()
        prefix = f"blob {len(contents)}".encode() + b"\0"
        blobs[str(f.relative_to(root))] = hashlib.sha1(prefix + contents).hexdigest()
    need(len(blobs) == 7 and blobs == data["blobs"], "replay sources changed")
    panel, original, repeat = data["nodelay"], data["original"], data["repeat"]
    need([r["seed"] for r in panel] == list(range(735201, 735207)), "panel coverage")
    for row in [original, repeat, data["repeat_final"], *panel]:
        need(row["audit"] is True and row["days"] == 90 and row["calls"] > 0
             and row["elapsed_s"] > 0 and row["baseline_loss"] > 0, "incomplete replay")
        score = round(max(0, 100 * (1-row["loss"]/row["baseline_loss"])), 1)
        need(row["score"] == score, "local stage 2 score")
    for field in ("loss", "calls", "seed", "baseline_loss"):
        need(original[field] == panel[0][field] == repeat[field] == data["repeat_final"][field], "paired replay mismatch")
    partial = data["original_interrupted"]
    need(data["original_finished"] == 1 and partial["audit"] is False
         and partial["days"] < 90 and "score" not in partial, "interrupted run scored")
    snapshots = json.loads((root/"isolated.json").read_text())
    need([s["development"] for s in snapshots] == ["33","34"], "development snapshots")
    for s, n, role, prefix in zip(snapshots, (2,1), ("R3Core","MLCore"), ("ac6db54","a06fe2a")):
        rev = s["report"]["revision"]
        need(rev.startswith(prefix) and s["records"][0]["event"] == "BUILD"
             and s["records"][0]["role"] == role, "build attribution")
        check_report(s["report"], n, rev, "exposure")
    need(data["ui_revisions"] == [data["revision"], snapshots[0]["report"]["revision"]],
         "UI snapshot revisions")
    view = data["browser"]
    need(not view["external"] and not view["js_errors"] and all(view[k] for k in
         ("hidden_before_open", "hidden_wrong", "summary", "refresh", "hidden_after")),
         "dashboard state checks")
    need(view["rows"] == dict(all=50, plain=50, wren=50, heron=50, crane=50),
         "dashboard row coverage")
    for key in ("widths","long_ids","reflow"):
        need([m["width"] for m in view[key]] == [1366,768,390,360], "viewport coverage")
    need(all(not m["extra"] for m in view["widths"]) and
         any(m["extra"] and not m["statusVisible"] for m in view["long_ids"]) and
         all(not m["extra"] and m["statusVisible"] for m in view["reflow"]),
         "record original overflow separately from browser-only intervention")
    print("Dev 3.3 / stage 2 lab, one original pair, six modified quarters, mean",
          round(mean(row["score"] for row in panel), 2), "/ UI at four widths")


def traces():
    """Check archive consistency, independent of the live BAND client."""
    base = Path("runs/traces")
    rooms = ("toy-01", "toy-02", "toy-03", "exposure", "dev31", "dev32", "dev33", "dev34", "dev35")
    events = closures = 0
    for name in rooms:
        records = [json.loads(line) for line in (base / name / "events.jsonl").read_text().splitlines()]
        times = [datetime.fromisoformat(r["time"]) for r in records]
        need(times == sorted(times), f"{name}: unordered trace")
        events += len(records)
        commits = {r["revision"] for r in records if r["kind"] == "git"}
        reports = {}
        decisions = {}
        numbers = []
        closed = []
        for r in records:
            rev = r.get("revision")
            if r["kind"] == "harness":
                need(rev in commits and r["mode"] == "isolated", f"{name}: report provenance")
                reports[rev] = r
            if r["kind"] != "band":
                continue
            numbers.append(r["sequence"])
            if r["seat"] == "operator":
                need("text" not in r and "source_sha256" not in r, f"{name}: private body")
            if not rev:
                continue
            n = r["stage"]
            seen = decisions.setdefault((n, rev), set())
            if r["action"] == "CLOSE":
                need({"BUILD", "MEASURE", "ACCEPT"} <= seen and "REJECT" not in seen,
                     f"{name}: decision mismatch at {rev}")
                report = reports[rev]
                need(n == len(closed) + 1 and report["highest_contiguous"] == n,
                     f"{name}: stage order")
                need(set(report["checks"]) == {str(i) for i in range(1, n + 1)}
                     and all(v["collected"] == v["passed"] > 0 for v in report["checks"].values()),
                     f"{name}: incomplete published checks at {rev}")
                closed.append(rev)
                closures += 1
            seen.add(r["action"])
        need(numbers == list(range(1, len(numbers) + 1)), f"{name}: text sequence")
        if name == "dev33":
            for stage in range(1, 5):
                walk = json.loads((base / name / "http" / f"stage-{stage}.json").read_text())
                rev = walk["revision"]
                need(rev in commits and "BUILD" in decisions[stage, rev], "unknown example build")
                if stage <= len(closed):
                    need(rev == closed[stage - 1], "example and closure differ")
    print(f"Traces: {len(rooms)} rooms, {events} events, {closures} matched closures")


if __name__ == "__main__":
    os.chdir(ROOT)
    reports()
    metrics()
    dev31()
    dev33()
    dev33_handoff()
    dev33_stage_two()
    traces()
