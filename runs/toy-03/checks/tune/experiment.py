import argparse
import hashlib
import importlib.util
import json
import math
import os
import random
import statistics
import sys
import threading
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
COUNTER_PATH = "/home/lab/rehearsal3/band-work/result/stage-1/counter.py"
ACTOR_PATH = os.path.join(HERE, "alt_actor.py")
RESERVED_PATH = os.path.join(HERE, "reserved_cases.json")
SELECTION_OUT = os.path.join(HERE, "selection_results.json")
DECISION_OUT = os.path.join(HERE, "decision.json")
RESERVED_OUT = os.path.join(HERE, "reserved_results.json")


def load_class(path, class_name):
    spec = importlib.util.spec_from_file_location(class_name + "_module", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, class_name)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Model:
    def __init__(self, initial=0):
        self.value = initial

    def get(self):
        return self.value

    def increment(self):
        self.value += 1
        return self.value

    def reset(self, value):
        self.value = value


def generate_ops(seed, threads, per_thread):
    groups = []
    for thread_index in range(threads):
        rng = random.Random(seed * 1000003 + thread_index)
        ops = []
        for _ in range(per_thread):
            draw = rng.random()
            if draw < 0.75:
                ops.append(("increment", None))
            elif draw < 0.90:
                ops.append(("get", None))
            else:
                ops.append(("reset", rng.randint(0, 1000000)))
        groups.append(ops)
    return groups


def check_sequential(factory, seed, operation_count):
    rng = random.Random(seed)
    ops = []
    for _ in range(operation_count):
        draw = rng.random()
        if draw < 0.75:
            ops.append(("increment", None))
        elif draw < 0.90:
            ops.append(("get", None))
        else:
            ops.append(("reset", rng.randint(0, 1000000)))
    counter = factory()
    model = Model()
    try:
        for index, (kind, argument) in enumerate(ops):
            if kind == "get":
                observed = counter.get()
            elif kind == "increment":
                observed = counter.increment()
            else:
                counter.reset(argument)
                observed = counter.get()
            if kind == "reset":
                expected = argument
            elif kind == "get":
                expected = model.get()
            else:
                expected = model.increment()
            if kind == "reset":
                model.reset(argument)
            if observed != expected or not isinstance(observed, int):
                return {
                    "passed": False,
                    "error": f"mismatch at op {index}: {kind} observed={observed!r} expected={expected!r}",
                }
        return {"passed": True, "operations": operation_count}
    finally:
        if hasattr(counter, "close"):
            counter.close()


def check_concurrent_increments(factory, threads, per_thread):
    counter = factory()
    barrier = threading.Barrier(threads)
    results = [[] for _ in range(threads)]
    errors = []

    def worker(index):
        try:
            barrier.wait()
            local = results[index]
            for _ in range(per_thread):
                local.append(counter.increment())
        except Exception as exc:
            errors.append(repr(exc))

    workers = [threading.Thread(target=worker, args=(i,)) for i in range(threads)]
    for thread in workers:
        thread.start()
    for thread in workers:
        thread.join()
    try:
        values = [value for local in results for value in local]
        expected_total = threads * per_thread
        passed = (
            not errors
            and sorted(values) == list(range(1, expected_total + 1))
            and counter.get() == expected_total
        )
        result = {
            "passed": passed,
            "threads": threads,
            "per_thread": per_thread,
            "increments": len(values),
            "expect_error": None if not errors else f"{len(errors)} errors: {errors[:3]}",
        }
        if not passed:
            result["error"] = "returned values or final value violated exact increment model"
        return result
    finally:
        if hasattr(counter, "close"):
            counter.close()


def check_reset_barrier_rounds(factory, threads, rounds, seed_value):
    for round_index in range(rounds):
        counter = factory()
        stop = threading.Event()
        barrier = threading.Barrier(threads + 1)
        errors = []

        def worker():
            try:
                barrier.wait()
                while not stop.is_set():
                    counter.increment()
            except Exception as exc:
                errors.append(repr(exc))

        workers = [threading.Thread(target=worker) for _ in range(threads)]
        for thread in workers:
            thread.start()
        barrier.wait()
        try:
            counter.reset(seed_value)
            observed = counter.get()
            if observed < seed_value:
                return {
                    "passed": False,
                    "error": f"round {round_index}: read after reset returned {observed} below seed {seed_value}",
                }
        finally:
            stop.set()
            for thread in workers:
                thread.join()
            if hasattr(counter, "close"):
                counter.close()
        if errors:
            return {"passed": False, "error": f"worker error: {errors[:3]}"}
    return {"passed": True, "threads": threads, "rounds": rounds, "seed_value": seed_value}


def check_repeated_reset_model(factory, iterations, seed):
    rng = random.Random(seed)
    counter = factory()
    try:
        for index in range(iterations):
            value = rng.randint(0, 1000000)
            counter.reset(value)
            observed = counter.get()
            if observed != value:
                return {
                    "passed": False,
                    "error": f"iteration {index}: get after reset {value} returned {observed}",
                }
            if index % 17 == 0:
                incremented = counter.increment()
                if incremented != value + 1:
                    return {
                        "passed": False,
                        "error": f"iteration {index}: increment after reset {value} returned {incremented}",
                    }
        return {"passed": True, "iterations": iterations}
    finally:
        if hasattr(counter, "close"):
            counter.close()


def percentile(sorted_values, quantile):
    n = len(sorted_values)
    index = max(0, min(n - 1, math.ceil(quantile * n) - 1))
    return sorted_values[index] / 1_000_000.0


def summarise(nanoseconds):
    ordered = sorted(nanoseconds)
    n = len(ordered)
    return {
        "count": n,
        "mean_ms": (sum(ordered) / n) / 1_000_000.0,
        "p50_ms": percentile(ordered, 0.50),
        "p95_ms": percentile(ordered, 0.95),
        "p99_ms": percentile(ordered, 0.99),
        "max_ms": ordered[-1] / 1_000_000.0,
    }


def measure_workload(factory, ops_by_thread):
    counter = factory()
    thread_count = len(ops_by_thread)
    latencies = [[] for _ in range(thread_count)]
    errors = []
    barrier = threading.Barrier(thread_count)

    def worker(index):
        try:
            barrier.wait()
            local = []
            for kind, argument in ops_by_thread[index]:
                started = time.perf_counter_ns()
                if kind == "get":
                    counter.get()
                elif kind == "increment":
                    counter.increment()
                else:
                    counter.reset(argument)
                local.append(time.perf_counter_ns() - started)
            latencies[index] = local
        except Exception as exc:
            errors.append(repr(exc))

    worker_threads = [
        threading.Thread(target=worker, args=(i,)) for i in range(thread_count)
    ]
    started = time.perf_counter_ns()
    for thread in worker_threads:
        thread.start()
    for thread in worker_threads:
        thread.join()
    elapsed_ns = time.perf_counter_ns() - started
    try:
        if errors:
            return {"error": f"{len(errors)} worker errors: {errors[:3]}"}
        all_latencies = [value for local in latencies for value in local]
        summary = summarise(all_latencies)
        summary["elapsed_ms"] = elapsed_ns / 1_000_000.0
        summary["ops_per_second"] = len(all_latencies) / (elapsed_ns / 1_000_000_000.0)
        return summary
    finally:
        if hasattr(counter, "close"):
            counter.close()


def validate_implementation(factory, label, sequential_seed, sequential_ops):
    checks = {}
    checks["sequential_model"] = check_sequential(
        factory, sequential_seed, sequential_ops
    )
    checks["concurrent_increments"] = check_concurrent_increments(factory, 8, 1000)
    checks["reset_barrier_rounds"] = check_reset_barrier_rounds(
        factory, 4, 5, 1000000
    )
    checks["repeated_reset_model"] = check_repeated_reset_model(factory, 2000, 5150)
    passed = all(check["passed"] for check in checks.values())
    return {"implementation": label, "passed": passed, "checks": checks}


def paired_summary(trials):
    diffs_mean = [t["actor"]["mean_ms"] - t["baseline"]["mean_ms"] for t in trials]
    diffs_p99 = [t["actor"]["p99_ms"] - t["baseline"]["p99_ms"] for t in trials]
    ratios_p99 = [t["actor"]["p99_ms"] / t["baseline"]["p99_ms"] for t in trials]
    ratios_mean = [t["actor"]["mean_ms"] / t["baseline"]["mean_ms"] for t in trials]
    return {
        "mean_diff_ms": {
            "min": min(diffs_mean),
            "median": statistics.median(diffs_mean),
            "max": max(diffs_mean),
        },
        "p99_diff_ms": {
            "min": min(diffs_p99),
            "median": statistics.median(diffs_p99),
            "max": max(diffs_p99),
        },
        "mean_ratio_actor_over_baseline": {
            "min": min(ratios_mean),
            "median": statistics.median(ratios_mean),
            "max": max(ratios_mean),
        },
        "p99_ratio_actor_over_baseline": {
            "min": min(ratios_p99),
            "median": statistics.median(ratios_p99),
            "max": max(ratios_p99),
        },
        "worst_p99_regression_ratio": max(ratios_p99),
        "worst_p99_regression_ms": max(diffs_p99),
        "worst_mean_regression_ratio": max(ratios_mean),
        "worst_mean_regression_ms": max(diffs_mean),
    }


def run_selection():
    baseline_cls = load_class(COUNTER_PATH, "Counter")
    actor_cls = load_class(ACTOR_PATH, "ActorCounter")

    correctness = {
        "baseline": validate_implementation(baseline_cls, "baseline_counter", 555, 2000),
        "actor": validate_implementation(actor_cls, "actor_counter", 555, 2000),
    }
    if not correctness["baseline"]["passed"]:
        raise SystemExit("baseline failed correctness; refusing to continue")
    if not correctness["actor"]["passed"]:
        raise SystemExit("actor failed correctness; invalid alternative rejected")

    for factory in (baseline_cls, actor_cls):
        warmup = generate_ops(777, 2, 100)
        measure_workload(factory, warmup)

    threads = 8
    per_thread = 1500
    trial_count = 10
    order_rng = random.Random(515151)
    trials = []
    for trial_index in range(trial_count):
        seed = 1000 + trial_index
        ops = generate_ops(seed, threads, per_thread)
        order = ["baseline", "actor"]
        order_rng.shuffle(order)
        results = {}
        for name in order:
            factory = baseline_cls if name == "baseline" else actor_cls
            results[name] = measure_workload(factory, ops)
        trials.append(
            {
                "trial": trial_index,
                "workload_seed": seed,
                "order": order,
                "threads": threads,
                "per_thread": per_thread,
                "baseline": results["baseline"],
                "actor": results["actor"],
            }
        )

    summary = paired_summary(trials)
    better_count = sum(
        1 for t in trials if t["actor"]["p99_ms"] <= 0.90 * t["baseline"]["p99_ms"]
    )
    h1_holds = (
        correctness["actor"]["passed"]
        and better_count > trial_count / 2
        and summary["worst_p99_regression_ratio"] <= 1.10
    )
    choice = "actor" if h1_holds else "baseline"
    payload = {
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "protocol": os.path.join(HERE, "PROTOCOL.md"),
        "candidate_files": {
            "baseline": COUNTER_PATH,
            "baseline_sha256": sha256_file(COUNTER_PATH),
            "actor": ACTOR_PATH,
            "actor_sha256": sha256_file(ACTOR_PATH),
        },
        "correctness": correctness,
        "workload": {
            "threads": threads,
            "per_thread": per_thread,
            "trial_count": trial_count,
            "operation_mix": "75% increment, 15% get, 10% reset",
            "order_rng_seed": 515151,
        },
        "hypothesis_H1": "actor reduces p99 by >=10% in a majority of paired trials with no p99 regression worse than 10%",
        "h1_holds": h1_holds,
        "actor_better_p99_count": better_count,
        "paired_summary": summary,
        "trials": trials,
    }
    with open(SELECTION_OUT, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)

    decision = {
        "decided_at": datetime.now(timezone.utc).isoformat(),
        "choice": choice,
        "h1_holds": h1_holds,
        "decision_rule": "choose actor only if it passes correctness, improves p99 by >=10% in a majority of paired trials, and has no p99 regression worse than 10%; otherwise baseline",
        "actor_better_p99_count": better_count,
        "trials": trial_count,
        "worst_p99_regression_ratio": summary["worst_p99_regression_ratio"],
        "paired_p99_diff_ms_max": summary["p99_diff_ms"]["max"],
        "paired_p99_diff_ms_median": summary["p99_diff_ms"]["median"],
        "paired_mean_diff_ms_max": summary["mean_diff_ms"]["max"],
        "paired_mean_diff_ms_median": summary["mean_diff_ms"]["median"],
        "chosen_file": COUNTER_PATH,
        "chosen_sha256": sha256_file(COUNTER_PATH),
        "actor_sha256": sha256_file(ACTOR_PATH),
        "selection_results": SELECTION_OUT,
        "reserved_cases_untouched": RESERVED_PATH,
    }
    with open(DECISION_OUT, "w", encoding="utf-8") as handle:
        json.dump(decision, handle, indent=2, sort_keys=True)
    print(json.dumps(decision, indent=2, sort_keys=True))


def run_reserved():
    if not os.path.exists(DECISION_OUT):
        raise SystemExit("decision.json missing; freeze choice before running reserved cases")
    with open(DECISION_OUT, "r", encoding="utf-8") as handle:
        decision = json.load(handle)
    current_hash = sha256_file(COUNTER_PATH)
    frozen_matches = current_hash == decision["chosen_sha256"]
    if not frozen_matches:
        raise SystemExit(
            "chosen counter.py changed after decision freeze; refusing reserved run"
        )
    baseline_cls = load_class(COUNTER_PATH, "Counter")
    actor_cls = load_class(ACTOR_PATH, "ActorCounter")
    with open(RESERVED_PATH, "r", encoding="utf-8") as handle:
        reserved = json.load(handle)

    cases_out = []
    for case in reserved["cases"]:
        kind = case["kind"]
        record = {"id": case["id"], "kind": kind}
        if kind == "sequential_model":
            record["baseline"] = check_sequential(
                baseline_cls, case["seed"], case["operations"]
            )
            record["actor"] = check_sequential(
                actor_cls, case["seed"], case["operations"]
            )
        elif kind == "concurrent_increments":
            record["baseline"] = check_concurrent_increments(
                baseline_cls, case["threads"], case["per_thread"]
            )
            record["actor"] = check_concurrent_increments(
                actor_cls, case["threads"], case["per_thread"]
            )
        elif kind == "reset_barrier_rounds":
            record["baseline"] = check_reset_barrier_rounds(
                baseline_cls,
                case["threads"],
                case["rounds"],
                case["seed_value"],
            )
            record["actor"] = check_reset_barrier_rounds(
                actor_cls,
                case["threads"],
                case["rounds"],
                case["seed_value"],
            )
        elif kind == "repeated_reset_model":
            record["baseline"] = check_repeated_reset_model(
                baseline_cls, case["iterations"], case["seed"]
            )
            record["actor"] = check_repeated_reset_model(
                actor_cls, case["iterations"], case["seed"]
            )
        elif kind == "paired_performance":
            order_rng = random.Random(525252)
            trials = []
            for trial_index in range(case["trials"]):
                seed = case["workload_seed"] + trial_index
                ops = generate_ops(
                    seed, case["threads"], case["per_thread"]
                )
                order = ["baseline", "actor"]
                order_rng.shuffle(order)
                results = {}
                for name in order:
                    factory = baseline_cls if name == "baseline" else actor_cls
                    results[name] = measure_workload(factory, ops)
                trials.append(
                    {
                        "trial": trial_index,
                        "workload_seed": seed,
                        "order": order,
                        "baseline": results["baseline"],
                        "actor": results["actor"],
                    }
                )
            record["baseline"] = {
                "passed": all("error" not in t["baseline"] for t in trials),
                "trials": trials,
            }
            record["actor"] = {
                "passed": all("error" not in t["actor"] for t in trials),
                "trials": trials,
            }
            record["paired_summary"] = paired_summary(trials)
        else:
            raise SystemExit(f"unknown reserved case kind: {kind}")
        chosen_result = record.get(decision["choice"])
        record["chosen"] = {
            "name": decision["choice"],
            "passed": bool(chosen_result.get("passed", False))
            if isinstance(chosen_result, dict)
            else False,
        }
        cases_out.append(record)

    correctness_cases = [
        c for c in cases_out if c["kind"] != "paired_performance"
    ]
    payload = {
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "decision": decision,
        "frozen_choice_matches_counter_sha256": frozen_matches,
        "chosen_sha256_observed": current_hash,
        "cases": cases_out,
        "chosen_correctness_all_passed": all(
            c[decision["choice"]]["passed"] for c in correctness_cases
        ),
        "reserved_case_ids": [c["id"] for c in reserved["cases"]],
    }
    with open(RESERVED_OUT, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
    print(json.dumps(payload, indent=2, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["select", "reserved"])
    arguments = parser.parse_args()
    if arguments.phase == "select":
        run_selection()
    else:
        run_reserved()
