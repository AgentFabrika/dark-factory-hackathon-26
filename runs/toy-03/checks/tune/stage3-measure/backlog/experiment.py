import argparse
import hashlib
import http.client
import http.server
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
REPO = "/home/lab/rehearsal3/band-work/result"
STAGE2_DIR = os.path.join(REPO, "stage-2")
STAGE3_CONCURRENCY = os.path.join(REPO, "stage-3", "concurrency.py")
CANDIDATE_CONCURRENCY = os.path.join(HERE, "concurrency.py")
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


if STAGE2_DIR not in sys.path:
    sys.path.insert(0, STAGE2_DIR)
server_spec = importlib.util.spec_from_file_location(
    "r3core_stage2_server", os.path.join(STAGE2_DIR, "server.py")
)
stage2_server = importlib.util.module_from_spec(server_spec)
server_spec.loader.exec_module(stage2_server)
Stage2Handler = stage2_server.Handler
Stage2Counter = stage2_server.Counter


def load_burst_server_class():
    spec = importlib.util.spec_from_file_location(
        "r3tune_candidate_concurrency", CANDIDATE_CONCURRENCY
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.BurstHTTPServer


BurstHTTPServer = load_burst_server_class()


def start_server(server_class, label):
    handler_class = type(
        "Handler_" + label,
        (Stage2Handler,),
        {"counter": Stage2Counter()},
    )
    server = server_class(("127.0.0.1", 0), handler_class)
    thread = threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 0.01},
        daemon=True,
    )
    thread.start()
    return server, thread, server.server_address[1]


def stop_server(server, thread):
    try:
        server.shutdown()
    finally:
        server.server_close()
        thread.join(timeout=3.0)


def call(port, method, path, body=None, headers=None, timeout=5):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    if isinstance(body, (dict, list)):
        body = json.dumps(body).encode("utf-8")
    started = time.perf_counter()
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        data = response.read()
        status = response.status
    finally:
        connection.close()
    return {
        "status": status,
        "body": data,
        "latency_ms": (time.perf_counter() - started) * 1000.0,
    }


def reset_counter(port, value):
    return call(
        port,
        "POST",
        "/_test/reset",
        body={"value": value},
        headers={"Content-Type": "application/json"},
        timeout=10,
    )


def summarize(samples):
    ordered = sorted(samples)
    n = len(ordered)
    if not n:
        return {}

    def pct(q):
        k = (n - 1) * q
        lower = math.floor(k)
        upper = math.ceil(k)
        return (
            ordered[lower]
            if lower == upper
            else ordered[lower] * (upper - k) + ordered[upper] * (k - lower)
        )

    return {
        "count": n,
        "min_ms": ordered[0],
        "mean_ms": sum(ordered) / n,
        "p50_ms": pct(0.50),
        "p95_ms": pct(0.95),
        "p99_ms": pct(0.99),
        "max_ms": ordered[-1],
    }


def run_burst(port, base_seed, reset_value, clients=20):
    if reset_value is not None:
        reset = reset_counter(port, reset_value)
        if reset["status"] != 204:
            return {
                "passed": False,
                "base_seed": base_seed,
                "error": f"reset status {reset['status']}",
            }
    barrier = threading.Barrier(clients)
    results = [None] * clients
    errors = []

    def worker(index):
        try:
            barrier.wait()
            started = time.perf_counter()
            connection = http.client.HTTPConnection(
                "127.0.0.1", port, timeout=5
            )
            try:
                connection.request("POST", "/counter/increment", body=b"")
                response = connection.getresponse()
                data = response.read()
                status = response.status
            finally:
                connection.close()
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            results[index] = {
                "status": status,
                "body": data,
                "latency_ms": elapsed_ms,
            }
        except Exception as exc:
            errors.append(f"{index}: {exc!r}")

    threads = [
        threading.Thread(target=worker, args=(i,)) for i in range(clients)
    ]
    wall_started = time.perf_counter()
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    wall_ms = (time.perf_counter() - wall_started) * 1000.0

    statuses = []
    values = []
    latencies = []
    body_errors = []
    for item in results:
        if item is None:
            continue
        statuses.append(item["status"])
        latencies.append(item["latency_ms"])
        try:
            values.append(json.loads(item["body"].decode("utf-8"))["value"])
        except Exception as exc:
            body_errors.append(repr(exc))
    final_read = call(port, "GET", "/counter")
    final_value = (
        json.loads(final_read["body"].decode("utf-8"))["value"]
        if final_read["status"] == 200
        else None
    )
    expected_values = list(range(base_seed + 1, base_seed + clients + 1))
    passed = bool(
        not errors
        and not body_errors
        and len(statuses) == clients
        and all(status == 200 for status in statuses)
        and sorted(values) == expected_values
        and final_value == base_seed + clients
    )
    max_client = max(latencies) if latencies else None
    return {
        "passed": passed,
        "base_seed": base_seed,
        "reset_before_burst": reset_value,
        "expected_final": base_seed + clients,
        "final_value": final_value,
        "statuses": {str(code): statuses.count(code) for code in set(statuses)},
        "values_exact": sorted(values) == expected_values,
        "values_count": len(values),
        "transport_errors": errors,
        "body_errors": body_errors,
        "wall_ms": wall_ms,
        "client_latency": summarize(latencies),
        "max_client_latency_ms": max_client,
        "tail_gt_200ms": bool(max_client is not None and max_client > 200.0),
        "tail_gt_500ms": bool(max_client is not None and max_client > 500.0),
    }


def run_burst_sequence(port, seed, bursts, reset_each):
    base = seed
    burst_results = []
    for index in range(bursts):
        reset_value = seed if (reset_each or index == 0) else None
        result = run_burst(port, base, reset_value)
        result["burst_index"] = index
        burst_results.append(result)
        if not result.get("passed"):
            break
        if not reset_each:
            base += 20
    return {
        "seed": seed,
        "bursts": bursts,
        "reset_each": reset_each,
        "passed": all(item.get("passed") for item in burst_results)
        and len(burst_results) == bursts,
        "results": burst_results,
    }


def run_all_dev_checks(port):
    checks = {}
    checks["seed0_reset_each_3"] = run_burst_sequence(port, 0, 3, True)
    checks["seed7_reset_each_3"] = run_burst_sequence(port, 7, 3, True)
    checks["seed0_cumulative_3"] = run_burst_sequence(port, 0, 3, False)
    checks["seed7_cumulative_3"] = run_burst_sequence(port, 7, 3, False)
    checks["seed1000000_single"] = run_burst(port, 1000000, 1000000)
    passed = all(
        (item.get("passed", False) if isinstance(item, dict) else False)
        for item in checks.values()
    )
    return {"passed": passed, "checks": checks}


def paired_summary(trials):
    client_diffs = [
        trial["baseline"]["max_client_latency_ms"]
        - trial["alternative"]["max_client_latency_ms"]
        for trial in trials
    ]
    wall_diffs = [
        trial["baseline"]["wall_ms"] - trial["alternative"]["wall_ms"]
        for trial in trials
    ]
    regressions_client = [
        trial["alternative"]["max_client_latency_ms"]
        - trial["baseline"]["max_client_latency_ms"]
        for trial in trials
    ]
    return {
        "client_improvement_ms": {
            "min": min(client_diffs),
            "median": statistics.median(client_diffs),
            "max": max(client_diffs),
        },
        "wall_improvement_ms": {
            "min": min(wall_diffs),
            "median": statistics.median(wall_diffs),
            "max": max(wall_diffs),
        },
        "worst_client_regression_ms": max(regressions_client),
        "baseline_tail_gt_200ms_count": sum(
            1 for trial in trials if trial["baseline"]["tail_gt_200ms"]
        ),
        "alternative_tail_gt_200ms_count": sum(
            1 for trial in trials if trial["alternative"]["tail_gt_200ms"]
        ),
        "baseline_tail_gt_500ms_count": sum(
            1 for trial in trials if trial["baseline"]["tail_gt_500ms"]
        ),
        "alternative_tail_gt_500ms_count": sum(
            1 for trial in trials if trial["alternative"]["tail_gt_500ms"]
        ),
        "baseline_max_client_latency_max_ms": max(
            trial["baseline"]["max_client_latency_ms"] for trial in trials
        ),
        "alternative_max_client_latency_max_ms": max(
            trial["alternative"]["max_client_latency_ms"] for trial in trials
        ),
        "trials": len(trials),
    }


def run_paired_trials(baseline_port, alternative_port, seeds, order_seed):
    order_rng = random.Random(order_seed)
    trials = []
    for index, seed in enumerate(seeds):
        order = ["baseline", "alternative"]
        order_rng.shuffle(order)
        results = {}
        for name in order:
            port = baseline_port if name == "baseline" else alternative_port
            results[name] = run_burst(port, seed, seed)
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
    baseline_server, baseline_thread, baseline_port = start_server(
        http.server.ThreadingHTTPServer, "baseline"
    )
    alternative_server, alternative_thread, alternative_port = start_server(
        BurstHTTPServer, "alternative"
    )
    try:
        metadata = {
            "baseline_server_class": "http.server.ThreadingHTTPServer",
            "baseline_request_queue_size": getattr(
                http.server.ThreadingHTTPServer, "request_queue_size", None
            ),
            "alternative_server_class": "concurrency.BurstHTTPServer",
            "alternative_request_queue_size": getattr(
                BurstHTTPServer, "request_queue_size", None
            ),
            "stage2_server_sha256": sha256_file(
                os.path.join(STAGE2_DIR, "server.py")
            ),
            "candidate_concurrency_sha256": sha256_file(CANDIDATE_CONCURRENCY),
        }
        correctness = {
            "baseline": run_all_dev_checks(baseline_port),
            "alternative": run_all_dev_checks(alternative_port),
        }
        if not correctness["baseline"]["passed"]:
            raise SystemExit("baseline failed dev correctness; refusing selection")
        if not correctness["alternative"]["passed"]:
            raise SystemExit("alternative failed dev correctness; invalid alternative rejected")

        seeds = [0, 7, 1000000, 13, 42, 99, 7, 0, 555, 1000000]
        trials = run_paired_trials(
            baseline_port, alternative_port, seeds, order_seed=515151
        )
        summary = paired_summary(trials)
        all_trials_correct = all(
            trial["baseline"]["passed"] and trial["alternative"]["passed"]
            for trial in trials
        )
        h1_holds = bool(
            correctness["baseline"]["passed"]
            and correctness["alternative"]["passed"]
            and all_trials_correct
            and summary["alternative_tail_gt_500ms_count"] == 0
            and summary["alternative_tail_gt_200ms_count"] == 0
            and summary["alternative_max_client_latency_max_ms"] <= 200.0
            and summary["baseline_tail_gt_500ms_count"] >= 1
            and summary["worst_client_regression_ms"] <= 50.0
        )
        choice = "alternative" if h1_holds else "baseline"
        selection = {
            "measured_at": datetime.now(timezone.utc).isoformat(),
            "protocol": os.path.join(HERE, "PROTOCOL.md"),
            "metadata": metadata,
            "correctness": correctness,
            "hypothesis_H1": "BurstHTTPServer queue 128 has zero >200ms/>500ms tails across 10 paired bursts while baseline has >=1 >500ms tail, preserves exact results, worst paired client regression <=50ms",
            "both_correct_in_all_trials": all_trials_correct,
            "h1_holds": h1_holds,
            "paired_summary": summary,
            "trials": trials,
        }
        with open(SELECTION_OUT, "w", encoding="utf-8") as handle:
            json.dump(selection, handle, indent=2, sort_keys=True)
        decision = {
            "decided_at": datetime.now(timezone.utc).isoformat(),
            "choice": choice,
            "h1_holds": h1_holds,
            "decision_rule": "choose BurstHTTPServer only if both pass dev correctness and H1 holds; otherwise baseline default server",
            "paired_summary": summary,
            "both_correct_in_all_trials": all_trials_correct,
            "metadata": metadata,
            "chosen_candidate": choice,
            "candidate_concurrency_sha256": sha256_file(CANDIDATE_CONCURRENCY),
            "selection_results": SELECTION_OUT,
            "reserved_cases_untouched": RESERVED_PATH,
        }
        with open(DECISION_OUT, "w", encoding="utf-8") as handle:
            json.dump(decision, handle, indent=2, sort_keys=True)
        print(json.dumps(decision, indent=2, sort_keys=True))
    finally:
        stop_server(baseline_server, baseline_thread)
        stop_server(alternative_server, alternative_thread)


def run_reserved():
    if not os.path.exists(DECISION_OUT):
        raise SystemExit("decision.json missing; freeze choice before reserved cases")
    with open(DECISION_OUT, "r", encoding="utf-8") as handle:
        decision = json.load(handle)
    if decision["choice"] == "alternative":
        if not os.path.exists(STAGE3_CONCURRENCY):
            raise SystemExit("deliverable stage-3/concurrency.py missing for frozen alternative")
        delivered_sha = sha256_file(STAGE3_CONCURRENCY)
        if delivered_sha != decision["candidate_concurrency_sha256"]:
            raise SystemExit("deliverable stage-3/concurrency.py does not match frozen candidate SHA")
    else:
        delivered_sha = None
    with open(RESERVED_PATH, "r", encoding="utf-8") as handle:
        reserved = json.load(handle)

    baseline_server, baseline_thread, baseline_port = start_server(
        http.server.ThreadingHTTPServer, "baseline_reserved"
    )
    alternative_server, alternative_thread, alternative_port = start_server(
        BurstHTTPServer, "alternative_reserved"
    )
    try:
        cases_out = []
        for case in reserved["cases"]:
            if case["kind"] == "burst_sequence":
                baseline_result = run_burst_sequence(
                    baseline_port, case["seed"], case["bursts"], case["reset_each"]
                )
                alternative_result = run_burst_sequence(
                    alternative_port, case["seed"], case["bursts"], case["reset_each"]
                )
                cases_out.append(
                    {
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
                )
            elif case["kind"] == "paired_performance":
                trials = run_paired_trials(
                    baseline_port,
                    alternative_port,
                    case["seeds"],
                    order_seed=case.get("order_seed", 818181),
                )
                summary = paired_summary(trials)
                baseline_passed = all(t["baseline"]["passed"] for t in trials)
                alternative_passed = all(
                    t["alternative"]["passed"] for t in trials
                )
                cases_out.append(
                    {
                        "id": case["id"],
                        "kind": case["kind"],
                        "parameters": {
                            key: value
                            for key, value in case.items()
                            if key not in ("id", "kind")
                        },
                        "baseline_passed": baseline_passed,
                        "alternative_passed": alternative_passed,
                        "paired_summary": summary,
                        "trials": trials,
                    }
                )
            else:
                raise SystemExit("unknown reserved case kind: " + case["kind"])
        chosen = decision["choice"]
        chosen_passed = all(
            item.get(
                "baseline_passed" if chosen == "baseline" else "alternative_passed",
                False,
            )
            for item in cases_out
        )
        if chosen == "alternative":
            chosen_passed = chosen_passed and all(
                item.get("paired_summary", {}).get(
                    "alternative_tail_gt_200ms_count", 0
                )
                == 0
                for item in cases_out
            )
        payload = {
            "ran_at": datetime.now(timezone.utc).isoformat(),
            "decision": decision,
            "delivered_concurrency_sha256": delivered_sha,
            "frozen_choice_matches_deliverable": True,
            "cases": cases_out,
            "chosen": chosen,
            "chosen_all_reserved_passed": chosen_passed,
        }
        with open(RESERVED_OUT, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
        print(json.dumps(payload, indent=2, sort_keys=True))
    finally:
        stop_server(baseline_server, baseline_thread)
        stop_server(alternative_server, alternative_thread)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["select", "reserved"])
    arguments = parser.parse_args()
    if arguments.phase == "select":
        run_selection()
    else:
        run_reserved()
