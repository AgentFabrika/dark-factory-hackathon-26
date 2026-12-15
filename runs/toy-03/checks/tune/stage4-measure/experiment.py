import argparse
import hashlib
import importlib.util
import json
import math
import os
import random
import statistics
import threading
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "/home/lab/rehearsal3/band-work/result"
BASELINE_PATH = os.path.join(HERE, "baseline_counter.py")
ALTERNATIVE_PATH = os.path.join(HERE, "alternative_naive.py")
DELIVERABLE_COUNTER = os.path.join(REPO, "stage-4", "counter.py")
RESERVED_PATH = os.path.join(HERE, "reserved_cases.json")
SELECTION_OUT = os.path.join(HERE, "selection_results.json")
DECISION_OUT = os.path.join(HERE, "decision.json")
RESERVED_OUT = os.path.join(HERE, "reserved_results.json")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_class(path, module_name, class_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, class_name)


def summarize(samples):
    ordered = sorted(samples)
    n = len(ordered)
    if not n:
        return {}

    def pct(q):
        k = (n - 1) * q
        lower = math.floor(k)
        upper = math.ceil(k)
        if lower == upper:
            return ordered[lower]
        return ordered[lower] * (upper - k) + ordered[upper] * (k - lower)

    return {
        "count": n,
        "min_ms": ordered[0],
        "mean_ms": sum(ordered) / n,
        "p50_ms": pct(0.50),
        "p95_ms": pct(0.95),
        "p99_ms": pct(0.99),
        "max_ms": ordered[-1],
    }


def check_sequential(factory):
    checks = {}
    counter = factory()
    basic = (
        counter.get() == 0
        and counter.increment() == 1
        and counter.increment(1) == 2
        and counter.increment(by=1) == 3
        and counter.get() == 3
    )
    counter.reset(7)
    basic = (
        basic
        and counter.increment(5) == 12
        and counter.increment(by=1) == 13
        and counter.get() == 13
    )
    counter.reset(7)
    basic = basic and counter.increment(by=5) == 12 and counter.get() == 12
    counter.reset(0)
    basic = basic and counter.increment() == 1 and counter.get() == 1
    checks["valid_defaults_and_amounts"] = {"passed": bool(basic)}

    invalid_cases = [
        (0, ValueError),
        (-1, ValueError),
        (-5, ValueError),
        ("5", TypeError),
        (1.5, TypeError),
        (True, TypeError),
        (False, TypeError),
        (None, TypeError),
    ]
    invalid_details = []
    invalid_passed = True
    for by, expected_exception in invalid_cases:
        counter.reset(7)
        raised = False
        exception_name = None
        correct_type = False
        returned = None
        try:
            returned = counter.increment(by)
        except Exception as exc:
            raised = True
            exception_name = type(exc).__name__
            correct_type = isinstance(exc, expected_exception)
        after = counter.get()
        next_value = None
        passed = raised and correct_type and after == 7 and returned is None
        if passed:
            next_value = counter.increment()
            passed = next_value == 8 and counter.get() == 8
        invalid_passed = invalid_passed and passed
        invalid_details.append(
            {
                "by": repr(by),
                "expected_exception": expected_exception.__name__,
                "raised": raised,
                "exception": exception_name,
                "value_after": after,
                "next_valid": next_value,
                "passed": bool(passed),
            }
        )
    checks["invalid_by_rejected_without_change"] = {
        "passed": bool(invalid_passed),
        "cases": invalid_details,
    }
    return {
        "passed": all(item["passed"] for item in checks.values()),
        "checks": checks,
    }


def execute_burst(counter, base_seed, bys, clients=20):
    barrier = threading.Barrier(clients)
    results = [None] * clients
    errors = []

    def worker(index):
        try:
            barrier.wait()
            started = time.perf_counter()
            value = counter.increment(bys[index])
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            results[index] = {
                "by": bys[index],
                "value": value,
                "latency_ms": elapsed_ms,
            }
        except Exception as exc:
            errors.append(f"{index}: {exc!r}")

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(clients)]
    wall_start = time.perf_counter()
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    wall_ms = (time.perf_counter() - wall_start) * 1000.0
    final_value = counter.get()
    returned_values = [
        item["value"] for item in results if item is not None
    ]
    latencies = [item["latency_ms"] for item in results if item is not None]
    duplicates = sorted(
        {value for value in returned_values if returned_values.count(value) > 1}
    )
    expected_final = base_seed + sum(bys)
    diffs_exact = False
    if len(returned_values) == clients and all(
        isinstance(value, int) for value in returned_values
    ):
        ordered = sorted(returned_values)
        differences = [ordered[0] - base_seed] + [
            ordered[i] - ordered[i - 1] for i in range(1, len(ordered))
        ]
        diffs_exact = sorted(differences) == sorted(bys)
    passed = bool(
        not errors
        and len(returned_values) == clients
        and all(value > base_seed for value in returned_values)
        and len(set(returned_values)) == clients
        and final_value == expected_final
        and diffs_exact
    )
    return {
        "passed": passed,
        "base_seed": base_seed,
        "bys": list(bys),
        "expected_final": expected_final,
        "final_value": final_value,
        "returned_count": len(returned_values),
        "unique_returned_count": len(set(returned_values)),
        "duplicate_values": duplicates[:10],
        "differences_exact": diffs_exact,
        "errors": errors[:5],
        "wall_ms": wall_ms,
        "client_latency": summarize(latencies),
        "max_client_latency_ms": max(latencies) if latencies else None,
    }


def run_mixed_sequence(factory, seed, bursts, reset_each, bys=None):
    if bys is None:
        bys = list(range(1, 21))
    counter = factory()
    base = seed
    burst_results = []
    for index in range(bursts):
        if reset_each or index == 0:
            counter.reset(seed)
            base = seed
        result = execute_burst(counter, base, bys)
        result["burst_index"] = index
        burst_results.append(result)
        if not result["passed"]:
            break
        if not reset_each:
            base += sum(bys)
    return {
        "seed": seed,
        "bursts": bursts,
        "reset_each": reset_each,
        "passed": bool(
            all(item["passed"] for item in burst_results)
            and len(burst_results) == bursts
        ),
        "results": burst_results,
    }


def check_invalid_sequence(factory, seed, invalid_values, valid_steps):
    counter = factory()
    counter.reset(seed)
    invalid_details = []
    passed = True
    expected_types = {
        "int_zero_or_negative": ValueError,
        "str": TypeError,
        "float": TypeError,
        "bool": TypeError,
        "NoneType": TypeError,
    }
    for by in invalid_values:
        raised = False
        exception_name = None
        try:
            counter.increment(by)
        except Exception as exc:
            raised = True
            exception_name = type(exc).__name__
        after = counter.get()
        if isinstance(by, bool):
            expected = TypeError
        elif isinstance(by, int):
            expected = ValueError if by < 1 else None
        else:
            expected = TypeError
        ok = (
            raised
            and expected is not None
            and exception_name == expected.__name__
            and after == seed
        )
        passed = passed and ok
        invalid_details.append(
            {
                "by": repr(by),
                "raised": raised,
                "exception": exception_name,
                "value_after": after,
                "passed": bool(ok),
            }
        )
    step_results = []
    current = seed
    for step in valid_steps:
        expected = current + step
        observed = counter.increment(by=step)
        passed = passed and observed == expected
        step_results.append(
            {"by": step, "observed": observed, "expected": expected}
        )
        current = expected
    final = counter.get()
    passed = passed and final == current
    return {
        "passed": bool(passed),
        "invalid_details": invalid_details,
        "valid_steps": step_results,
        "final_value": final,
        "expected_final": current,
    }


def run_dev_checks(factory):
    checks = {
        "sequential_and_invalid": check_sequential(factory),
        "mixed_burst_seed7_reset_each_3": run_mixed_sequence(
            factory, 7, 3, True
        ),
        "mixed_burst_seed0_reset_each_3": run_mixed_sequence(
            factory, 0, 3, True
        ),
        "mixed_burst_seed7_cumulative_3": run_mixed_sequence(
            factory, 7, 3, False
        ),
    }
    return {
        "passed": all(item["passed"] for item in checks.values()),
        "checks": checks,
    }


def paired_summary(trials):
    diffs = [
        trial["baseline"]["max_client_latency_ms"]
        - trial["alternative"]["max_client_latency_ms"]
        for trial in trials
    ]
    regressions = [
        trial["alternative"]["max_client_latency_ms"]
        - trial["baseline"]["max_client_latency_ms"]
        for trial in trials
    ]
    return {
        "latency_improvement_ms": {
            "min": min(diffs),
            "median": statistics.median(diffs),
            "max": max(diffs),
        },
        "worst_latency_regression_ms": max(regressions),
        "baseline_passed_count": sum(
            1 for trial in trials if trial["baseline"]["passed"]
        ),
        "alternative_passed_count": sum(
            1 for trial in trials if trial["alternative"]["passed"]
        ),
        "alternative_duplicate_trials": sum(
            1
            for trial in trials
            if trial["alternative"]["duplicate_values"]
        ),
        "alternative_lost_amount_trials": sum(
            1
            for trial in trials
            if trial["alternative"]["final_value"]
            != trial["alternative"]["expected_final"]
        ),
        "trials": len(trials),
    }


def run_paired_trials(baseline_factory, alternative_factory, seeds, order_seed):
    rng = random.Random(order_seed)
    bys = list(range(1, 21))
    trials = []
    for index, seed in enumerate(seeds):
        order = ["baseline", "alternative"]
        rng.shuffle(order)
        results = {}
        for name in order:
            factory = (
                baseline_factory if name == "baseline" else alternative_factory
            )
            counter = factory()
            counter.reset(seed)
            results[name] = execute_burst(counter, seed, bys)
        trials.append(
            {
                "trial": index,
                "seed": seed,
                "order": order,
                "baseline": results["baseline"],
                "alternative": results["alternative"],
            }
        )
    return trials


def run_selection():
    baseline_cls = load_class(
        BASELINE_PATH, "stage4_baseline_counter", "Counter"
    )
    alternative_cls = load_class(
        ALTERNATIVE_PATH, "stage4_alternative_counter", "NaiveCounter"
    )
    metadata = {
        "baseline_file_sha256": sha256_file(BASELINE_PATH),
        "alternative_file_sha256": sha256_file(ALTERNATIVE_PATH),
        "baseline_class": "Counter",
        "alternative_class": "NaiveCounter",
    }
    correctness = {
        "baseline": run_dev_checks(baseline_cls),
        "alternative": run_dev_checks(alternative_cls),
    }
    if not correctness["baseline"]["passed"]:
        raise SystemExit("baseline failed dev correctness; refusing selection")

    seeds = [7, 0, 42, 13, 999, 500, 123, 1000000]
    trials = run_paired_trials(
        baseline_cls, alternative_cls, seeds, order_seed=515151
    )
    summary = paired_summary(trials)
    alternative_valid = bool(
        correctness["alternative"]["passed"]
        and summary["alternative_passed_count"] == summary["trials"]
    )
    latency_not_worse = summary["worst_latency_regression_ms"] <= 0.0
    h1_holds = alternative_valid and latency_not_worse
    choice = "alternative" if h1_holds else "baseline"
    selection = {
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "protocol": os.path.join(HERE, "PROTOCOL.md"),
        "metadata": metadata,
        "correctness": correctness,
        "hypothesis_H1": "split read/write alternative preserves exact mixed-amount burst results and has no positive latency regression vs baseline",
        "h1_holds": h1_holds,
        "alternative_valid": alternative_valid,
        "alternative_latency_not_worse": latency_not_worse,
        "paired_summary": summary,
        "trials": trials,
    }
    with open(SELECTION_OUT, "w", encoding="utf-8") as handle:
        json.dump(selection, handle, indent=2, sort_keys=True)
    decision = {
        "decided_at": datetime.now(timezone.utc).isoformat(),
        "choice": choice,
        "h1_holds": h1_holds,
        "decision_rule": "choose split alternative only if it passes all dev and paired correctness and has no positive latency regression; otherwise keep atomic single-lock baseline",
        "alternative_valid": alternative_valid,
        "paired_summary": summary,
        "metadata": metadata,
        "chosen_sha256": sha256_file(
            BASELINE_PATH if choice == "baseline" else ALTERNATIVE_PATH
        ),
        "selection_results": SELECTION_OUT,
        "reserved_cases_untouched": RESERVED_PATH,
    }
    with open(DECISION_OUT, "w", encoding="utf-8") as handle:
        json.dump(decision, handle, indent=2, sort_keys=True)
    print(json.dumps(decision, indent=2, sort_keys=True))


def run_reserved():
    if not os.path.exists(DECISION_OUT):
        raise SystemExit("decision.json missing; freeze choice before reserved cases")
    with open(DECISION_OUT, "r", encoding="utf-8") as handle:
        decision = json.load(handle)
    if not os.path.exists(DELIVERABLE_COUNTER):
        raise SystemExit("deliverable stage-4/counter.py missing")
    deliverable_sha = sha256_file(DELIVERABLE_COUNTER)
    if deliverable_sha != decision["chosen_sha256"]:
        raise SystemExit(
            "deliverable stage-4/counter.py does not match frozen chosen SHA"
        )
    baseline_cls = load_class(
        BASELINE_PATH, "stage4_reserved_baseline", "Counter"
    )
    alternative_cls = load_class(
        ALTERNATIVE_PATH, "stage4_reserved_alternative", "NaiveCounter"
    )
    with open(RESERVED_PATH, "r", encoding="utf-8") as handle:
        reserved = json.load(handle)
    cases_out = []
    for case in reserved["cases"]:
        if case["kind"] == "mixed_bursts":
            baseline_result = run_mixed_sequence(
                baseline_cls, case["seed"], case["bursts"], case["reset_each"]
            )
            alternative_result = run_mixed_sequence(
                alternative_cls, case["seed"], case["bursts"], case["reset_each"]
            )
            baseline_passed = baseline_result["passed"]
            alternative_passed = alternative_result["passed"]
            detail = {
                "id": case["id"],
                "kind": case["kind"],
                "parameters": {
                    key: value
                    for key, value in case.items()
                    if key not in ("id", "kind")
                },
                "baseline": baseline_result,
                "alternative": alternative_result,
                "baseline_passed": baseline_passed,
                "alternative_passed": alternative_passed,
            }
        elif case["kind"] == "invalid_sequence":
            baseline_result = check_invalid_sequence(
                baseline_cls,
                case["seed"],
                case["invalid_values"],
                case["valid_steps"],
            )
            alternative_result = check_invalid_sequence(
                alternative_cls,
                case["seed"],
                case["invalid_values"],
                case["valid_steps"],
            )
            detail = {
                "id": case["id"],
                "kind": case["kind"],
                "parameters": {
                    key: value
                    for key, value in case.items()
                    if key not in ("id", "kind")
                },
                "baseline": baseline_result,
                "alternative": alternative_result,
                "baseline_passed": baseline_result["passed"],
                "alternative_passed": alternative_result["passed"],
            }
        elif case["kind"] == "paired_performance":
            trials = run_paired_trials(
                baseline_cls,
                alternative_cls,
                case["seeds"],
                order_seed=case.get("order_seed", 818181),
            )
            summary = paired_summary(trials)
            detail = {
                "id": case["id"],
                "kind": case["kind"],
                "parameters": {
                    key: value
                    for key, value in case.items()
                    if key not in ("id", "kind")
                },
                "baseline_passed": all(t["baseline"]["passed"] for t in trials),
                "alternative_passed": all(
                    t["alternative"]["passed"] for t in trials
                ),
                "paired_summary": summary,
                "trials": trials,
            }
        else:
            raise SystemExit("unknown reserved case kind: " + case["kind"])
        cases_out.append(detail)
    chosen_passed = all(
        item.get("baseline_passed" if decision["choice"] == "baseline" else "alternative_passed", False)
        for item in cases_out
    )
    payload = {
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "decision": decision,
        "deliverable_counter_sha256": deliverable_sha,
        "frozen_choice_matches_deliverable": True,
        "cases": cases_out,
        "chosen": decision["choice"],
        "chosen_all_reserved_passed": chosen_passed,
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
