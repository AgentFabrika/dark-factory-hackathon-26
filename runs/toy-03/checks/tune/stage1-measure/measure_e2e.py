import hashlib
import http.client
import json
import math
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

REPO = "/home/lab/rehearsal3/band-work/result"
REV = "861742c518dee489a2807d1099b45db8c3fb654e"
EVIDENCE = os.path.dirname(os.path.abspath(__file__))
CLONE = os.path.join(EVIDENCE, "clone")
IMAGE = "r3tune-measure-stage1:861742c"
CONTAINER = "r3tune-measure-stage1-861742c"
RESULT_PATH = os.path.join(EVIDENCE, "e2e_results.json")

results = {
    "started_at": datetime.now(timezone.utc).isoformat(),
    "requested_revision": REV,
    "repo": REPO,
    "evidence_dir": EVIDENCE,
    "checks": [],
    "errors": [],
}


def run(cmd, cwd=None, timeout=600):
    started = time.perf_counter()
    completed = subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout
    )
    return {
        "cmd": cmd,
        "returncode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "duration_ms": (time.perf_counter() - started) * 1000.0,
    }


def save_log(name, text):
    path = os.path.join(EVIDENCE, name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def summarize(samples):
    ordered = sorted(samples)
    n = len(ordered)
    if n == 0:
        return {}

    def pct(quantile):
        k = (n - 1) * quantile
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


def call(port, method, path, body=None, headers=None, timeout=5):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    if isinstance(body, (dict, list)):
        body = json.dumps(body).encode("utf-8")
    started = time.perf_counter_ns()
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        data = response.read()
        status = response.status
        response_headers = {k.lower(): v for k, v in response.getheaders()}
    finally:
        connection.close()
    finished = time.perf_counter_ns()
    return {
        "status": status,
        "headers": response_headers,
        "body": data,
        "latency_ms": (finished - started) / 1_000_000.0,
    }


def add_check(name, passed, expected, observed, latency_ms=None):
    results["checks"].append(
        {
            "name": name,
            "passed": bool(passed),
            "expected": expected,
            "observed": observed,
            "latency_ms": latency_ms,
        }
    )


def body_json(response):
    return json.loads(response["body"].decode("utf-8"))


def is_json_content_type(response):
    return response["headers"].get("content-type", "").lower().startswith(
        "application/json"
    )


def main():
    if os.path.exists(CLONE):
        shutil.rmtree(CLONE)
    clone_result = run(["git", "clone", "--no-hardlinks", REPO, CLONE])
    if clone_result["returncode"] != 0:
        raise RuntimeError("git clone failed: " + clone_result["stderr"])
    checkout_result = run(["git", "-C", CLONE, "checkout", "--detach", REV])
    if checkout_result["returncode"] != 0:
        raise RuntimeError("git checkout failed: " + checkout_result["stderr"])

    head_result = run(["git", "-C", CLONE, "rev-parse", "HEAD"])
    status_result = run(["git", "-C", CLONE, "status", "--porcelain"])
    tree_result = run(["git", "-C", CLONE, "rev-parse", "HEAD^{tree}"])
    log_result = run(["git", "-C", CLONE, "log", "-1", "--format=%H%n%an%n%ae%n%s"])
    head = head_result["stdout"].strip()
    results["revision"] = {
        "requested": REV,
        "head": head,
        "head_matches_requested": head == REV,
        "tree": tree_result["stdout"].strip(),
        "clean_before_tests": status_result["stdout"].strip() == "",
        "commit_metadata": log_result["stdout"].strip().splitlines(),
        "component_counter_sha256": sha256_file(
            os.path.join(CLONE, "stage-1", "counter.py")
        ),
        "component_counter_sha256_expected": "a5fc2f8726ce04cc85c73a6fe33f6134f5c9bbd82b89dad2a98be0a22db2b0a6",
        "files": {
            name: sha256_file(os.path.join(CLONE, "stage-1", name))
            for name in sorted(os.listdir(os.path.join(CLONE, "stage-1")))
            if os.path.isfile(os.path.join(CLONE, "stage-1", name))
        },
    }

    unit_tests = {}
    for test_file in ("test_counter.py", "test_server.py"):
        test_result = run(
            ["python3", os.path.join("stage-1", test_file)], cwd=CLONE, timeout=180
        )
        log_path = save_log(
            test_file + ".log", test_result["stdout"] + test_result["stderr"]
        )
        unit_tests[test_file] = {
            "returncode": test_result["returncode"],
            "duration_ms": test_result["duration_ms"],
            "log": log_path,
            "tail": (test_result["stdout"] + test_result["stderr"])[-1200:],
        }
    results["unit_tests"] = unit_tests

    build_result = run(
        ["docker", "build", "--pull=false", "-t", IMAGE, "stage-1"],
        cwd=CLONE,
        timeout=300,
    )
    build_log = save_log(
        "docker_build.log", build_result["stdout"] + build_result["stderr"]
    )
    results["docker_build"] = {
        "returncode": build_result["returncode"],
        "duration_ms": build_result["duration_ms"],
        "log": build_log,
        "tail": (build_result["stdout"] + build_result["stderr"])[-1200:],
    }
    if build_result["returncode"] != 0:
        raise RuntimeError("docker build failed")

    run(["docker", "rm", "-f", CONTAINER])
    port = free_port()
    run_result = run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            CONTAINER,
            "--cpus=2",
            "--memory=3g",
            "-e",
            "PORT=8080",
            "-p",
            f"127.0.0.1:{port}:8080",
            IMAGE,
        ]
    )
    if run_result["returncode"] != 0:
        raise RuntimeError("docker run failed: " + run_result["stderr"])
    container_started = True
    results["container"] = {
        "name": CONTAINER,
        "host_port": port,
        "container_port": 8080,
        "run_id": run_result["stdout"].strip(),
    }

    inspect_result = run(["docker", "inspect", CONTAINER])
    if inspect_result["returncode"] == 0:
        info = json.loads(inspect_result["stdout"])[0]
        results["container"]["inspect"] = {
            "running": info["State"]["Running"],
            "nano_cpus": info["HostConfig"].get("NanoCpus"),
            "memory": info["HostConfig"].get("Memory"),
            "memory_swap": info["HostConfig"].get("MemorySwap"),
        }

    startup_started = time.perf_counter()
    healthy = False
    last_error = None
    while time.perf_counter() - startup_started < 60.0:
        try:
            response = call(port, "GET", "/health")
            if (
                response["status"] == 200
                and body_json(response) == {"status": "ok"}
                and is_json_content_type(response)
            ):
                healthy = True
                startup_ms = (time.perf_counter() - startup_started) * 1000.0
                break
        except Exception as exc:
            last_error = repr(exc)
        time.sleep(0.1)
    results["container"]["healthy"] = healthy
    results["container"]["startup_ms"] = (
        (time.perf_counter() - startup_started) * 1000.0 if healthy else None
    )
    results["container"]["last_startup_error"] = last_error
    if not healthy:
        raise RuntimeError("container did not become healthy within 60s")

    json_ct_flags = []

    response = call(port, "GET", "/health")
    json_ct_flags.append(is_json_content_type(response))
    add_check(
        "GET /health",
        response["status"] == 200
        and body_json(response) == {"status": "ok"}
        and is_json_content_type(response),
        {"status": 200, "json": {"status": "ok"}, "content_type_json": True},
        {
            "status": response["status"],
            "body": response["body"].decode("utf-8", "replace"),
            "content_type": response["headers"].get("content-type"),
        },
        response["latency_ms"],
    )

    response = call(port, "GET", "/counter")
    json_ct_flags.append(is_json_content_type(response))
    add_check(
        "GET /counter initial 0",
        response["status"] == 200
        and body_json(response) == {"value": 0}
        and is_json_content_type(response),
        {"status": 200, "json": {"value": 0}},
        {
            "status": response["status"],
            "body": response["body"].decode("utf-8", "replace"),
            "content_type": response["headers"].get("content-type"),
        },
        response["latency_ms"],
    )

    response = call(port, "GET", "/counter")
    add_check(
        "GET /counter does not mutate",
        response["status"] == 200 and body_json(response) == {"value": 0},
        {"status": 200, "json": {"value": 0}},
        {
            "status": response["status"],
            "body": response["body"].decode("utf-8", "replace"),
        },
        response["latency_ms"],
    )

    response = call(port, "POST", "/counter/increment", body=b"")
    json_ct_flags.append(is_json_content_type(response))
    add_check(
        "POST /counter/increment empty body -> 1",
        response["status"] == 200
        and body_json(response) == {"value": 1}
        and is_json_content_type(response),
        {"status": 200, "json": {"value": 1}},
        {
            "status": response["status"],
            "body": response["body"].decode("utf-8", "replace"),
            "content_type": response["headers"].get("content-type"),
        },
        response["latency_ms"],
    )

    response = call(
        port,
        "POST",
        "/counter/increment",
        body=b"{}",
        headers={"Content-Type": "application/json"},
    )
    add_check(
        "POST /counter/increment {} -> 2",
        response["status"] == 200 and body_json(response) == {"value": 2},
        {"status": 200, "json": {"value": 2}},
        {
            "status": response["status"],
            "body": response["body"].decode("utf-8", "replace"),
        },
        response["latency_ms"],
    )

    response = call(port, "GET", "/counter")
    add_check(
        "GET /counter after two increments -> 2",
        response["status"] == 200 and body_json(response) == {"value": 2},
        {"status": 200, "json": {"value": 2}},
        {"status": response["status"], "body": body_json(response)},
        response["latency_ms"],
    )

    reset_latencies = []
    response = call(
        port,
        "POST",
        "/_test/reset",
        body={"value": 7},
        headers={"Content-Type": "application/json"},
    )
    reset_latencies.append(response["latency_ms"])
    add_check(
        "POST /_test/reset 7 -> 204 empty",
        response["status"] == 204 and response["body"] == b"",
        {"status": 204, "body_len": 0},
        {
            "status": response["status"],
            "body_len": len(response["body"]),
            "body": response["body"].decode("utf-8", "replace"),
        },
        response["latency_ms"],
    )
    response = call(port, "GET", "/counter")
    add_check(
        "GET /counter after reset 7 -> 7",
        response["status"] == 200 and body_json(response) == {"value": 7},
        {"status": 200, "json": {"value": 7}},
        {"status": response["status"], "body": body_json(response)},
        response["latency_ms"],
    )
    first_inc = call(port, "POST", "/counter/increment", body=b"")
    second_inc = call(port, "POST", "/counter/increment", body=b"")
    read_back = call(port, "GET", "/counter")
    add_check(
        "increments from 7 return 8 then 9; read returns 9",
        first_inc["status"] == 200
        and body_json(first_inc) == {"value": 8}
        and second_inc["status"] == 200
        and body_json(second_inc) == {"value": 9}
        and read_back["status"] == 200
        and body_json(read_back) == {"value": 9},
        {"increments": [8, 9], "read": 9},
        {
            "first": body_json(first_inc),
            "second": body_json(second_inc),
            "read": body_json(read_back),
        },
        first_inc["latency_ms"] + second_inc["latency_ms"] + read_back["latency_ms"],
    )

    for seed in (0, 1000000, 3):
        reset_response = call(
            port,
            "POST",
            "/_test/reset",
            body={"value": seed},
            headers={"Content-Type": "application/json"},
        )
        reset_latencies.append(reset_response["latency_ms"])
        read_response = call(port, "GET", "/counter")
        add_check(
            f"repeated reset {seed} synchronous and clears old state",
            reset_response["status"] == 204
            and reset_response["body"] == b""
            and read_response["status"] == 200
            and body_json(read_response) == {"value": seed},
            {"reset_status": 204, "reset_body_len": 0, "read": {"value": seed}},
            {
                "reset_status": reset_response["status"],
                "reset_body_len": len(reset_response["body"]),
                "read": body_json(read_response),
            },
            reset_response["latency_ms"] + read_response["latency_ms"],
        )
        if seed == 1000000:
            inc_response = call(port, "POST", "/counter/increment", body=b"")
            add_check(
                "increment after reset 1000000 -> 1000001",
                inc_response["status"] == 200
                and body_json(inc_response) == {"value": 1000001},
                {"status": 200, "json": {"value": 1000001}},
                {
                    "status": inc_response["status"],
                    "body": body_json(inc_response),
                },
                inc_response["latency_ms"],
            )

    add_check(
        "JSON responses use application/json",
        all(json_ct_flags),
        {"all_json_content_types": True},
        {"flags": json_ct_flags},
    )

    reset_response = call(
        port,
        "POST",
        "/_test/reset",
        body={"value": 0},
        headers={"Content-Type": "application/json"},
    )
    reset_latencies.append(reset_response["latency_ms"])
    concurrent_threads = 20
    per_thread = 50
    barrier = threading.Barrier(concurrent_threads)
    thread_results = [[] for _ in range(concurrent_threads)]
    worker_errors = []

    def increment_worker(index):
        try:
            barrier.wait()
            local = thread_results[index]
            for _ in range(per_thread):
                local.append(call(port, "POST", "/counter/increment", body=b""))
        except Exception as exc:
            worker_errors.append(f"worker {index}: {exc!r}")

    workers = [
        threading.Thread(target=increment_worker, args=(i,))
        for i in range(concurrent_threads)
    ]
    concurrent_started = time.perf_counter()
    for thread in workers:
        thread.start()
    for thread in workers:
        thread.join()
    concurrent_elapsed_ms = (time.perf_counter() - concurrent_started) * 1000.0
    all_responses = [item for group in thread_results for item in group]
    statuses_ok = all(r["status"] == 200 for r in all_responses)
    parsed_values = []
    parse_errors = []
    for r in all_responses:
        try:
            parsed_values.append(body_json(r)["value"])
        except Exception as exc:
            parse_errors.append(repr(exc))
    final_read = call(port, "GET", "/counter")
    expected_total = concurrent_threads * per_thread
    concurrent_passed = (
        not worker_errors
        and not parse_errors
        and statuses_ok
        and len(parsed_values) == expected_total
        and sorted(parsed_values) == list(range(1, expected_total + 1))
        and final_read["status"] == 200
        and body_json(final_read) == {"value": expected_total}
    )
    results["performance"] = {
        "concurrent_increments": {
            "threads": concurrent_threads,
            "per_thread": per_thread,
            "total_increments": expected_total,
            "passed": concurrent_passed,
            "wall_ms": concurrent_elapsed_ms,
            "ops_per_second": expected_total / (concurrent_elapsed_ms / 1000.0),
            "latency": summarize([r["latency_ms"] for r in all_responses]),
            "final_read": body_json(final_read) if final_read["status"] == 200 else None,
            "worker_errors": worker_errors[:5],
            "parse_errors": parse_errors[:5],
        }
    }

    reset_zero = call(
        port,
        "POST",
        "/_test/reset",
        body={"value": 0},
        headers={"Content-Type": "application/json"},
    )
    stop = threading.Event()
    reset_barrier = threading.Barrier(9)
    reset_worker_errors = []
    reset_worker_counts = [0] * 8

    def reset_worker(index):
        try:
            reset_barrier.wait()
            while not stop.is_set() and reset_worker_counts[index] < 200:
                response = call(port, "POST", "/counter/increment", body=b"")
                reset_worker_counts[index] += 1
                if response["status"] != 200:
                    reset_worker_errors.append(
                        f"worker {index}: status {response['status']}"
                    )
        except Exception as exc:
            reset_worker_errors.append(f"worker {index}: {exc!r}")

    reset_workers = [
        threading.Thread(target=reset_worker, args=(i,)) for i in range(8)
    ]
    for thread in reset_workers:
        thread.start()
    reset_barrier.wait()
    time.sleep(0.05)
    reset_while_running = call(
        port,
        "POST",
        "/_test/reset",
        body={"value": 500000},
        headers={"Content-Type": "application/json"},
    )
    reset_latencies.append(reset_while_running["latency_ms"])
    immediate_read = call(port, "GET", "/counter")
    stop.set()
    for thread in reset_workers:
        thread.join()
    after_join_reset = call(
        port,
        "POST",
        "/_test/reset",
        body={"value": 0},
        headers={"Content-Type": "application/json"},
    )
    reset_latencies.append(after_join_reset["latency_ms"])
    after_join_read = call(port, "GET", "/counter")
    immediate_value = (
        body_json(immediate_read)["value"] if immediate_read["status"] == 200 else None
    )
    reset_concurrency_passed = (
        reset_zero["status"] == 204
        and reset_while_running["status"] == 204
        and reset_while_running["body"] == b""
        and isinstance(immediate_value, int)
        and immediate_value >= 500000
        and not reset_worker_errors
        and after_join_reset["status"] == 204
        and after_join_reset["body"] == b""
        and after_join_read["status"] == 200
        and body_json(after_join_read) == {"value": 0}
    )
    results["performance"]["reset_concurrency"] = {
        "threads": 8,
        "increments_before_stop": sum(reset_worker_counts),
        "reset_while_running_status": reset_while_running["status"],
        "reset_while_running_body_len": len(reset_while_running["body"]),
        "reset_while_running_latency_ms": reset_while_running["latency_ms"],
        "immediate_read_after_reset": immediate_value,
        "passed": reset_concurrency_passed,
        "worker_errors": reset_worker_errors[:5],
        "after_join_reset_status": after_join_reset["status"],
        "after_join_read": body_json(after_join_read)
        if after_join_read["status"] == 200
        else None,
    }
    results["performance"]["reset_latency"] = summarize(reset_latencies)
    max_request_latency = max(
        r["latency_ms"] for r in all_responses
    )
    results["performance"]["max_concurrent_request_latency_ms"] = (
        max_request_latency
    )
    results["performance"]["within_5s_per_request"] = max_request_latency < 5000.0
    results["performance"]["within_10s_reset"] = (
        max(reset_latencies) < 10000.0
    )

    add_check(
        "concurrent HTTP increments are exact and shared",
        concurrent_passed,
        {"increments": expected_total, "final": expected_total, "unique_exact": True},
        {
            "responses": len(all_responses),
            "statuses_ok": statuses_ok,
            "parsed_count": len(parsed_values),
            "final_read": body_json(final_read)
            if final_read["status"] == 200
            else None,
            "worker_errors": worker_errors[:3],
            "parse_errors": parse_errors[:3],
        },
        max_request_latency,
    )
    add_check(
        "reset synchronous under concurrent increments and clears prior state",
        reset_concurrency_passed,
        {
            "reset_status": 204,
            "immediate_read_gte": 500000,
            "after_stop_reset0_read": {"value": 0},
        },
        {
            "reset_while_running_status": reset_while_running["status"],
            "reset_body_len": len(reset_while_running["body"]),
            "immediate_read": immediate_value,
            "increments_issued": sum(reset_worker_counts),
            "worker_errors": reset_worker_errors[:3],
            "after_join_reset_status": after_join_reset["status"],
            "after_join_read": body_json(after_join_read)
            if after_join_read["status"] == 200
            else None,
        },
        reset_while_running["latency_ms"],
    )

    sequential_latencies = []
    for _ in range(100):
        r = call(port, "GET", "/counter")
        sequential_latencies.append(r["latency_ms"])
    results["performance"]["sequential_get_100"] = summarize(sequential_latencies)

    logs_result = run(["docker", "logs", CONTAINER])
    results["container"]["logs"] = save_log(
        "container.log", logs_result["stdout"] + logs_result["stderr"]
    )

    all_checks_passed = all(check["passed"] for check in results["checks"])
    all_unit = all(item["returncode"] == 0 for item in unit_tests.values())
    results["passed"] = bool(
        results["revision"]["head_matches_requested"]
        and results["revision"]["clean_before_tests"]
        and results["revision"]["component_counter_sha256"]
        == results["revision"]["component_counter_sha256_expected"]
        and all_unit
        and all_checks_passed
        and concurrent_passed
        and reset_concurrency_passed
        and results["performance"]["within_5s_per_request"]
        and results["performance"]["within_10s_reset"]
    )
    results["limitations"] = [
        "memory-only counter resets to 0 on process restart by design",
        "component paired microbenchmark excludes HTTP and JSON overhead; integrated measurement covers those",
        "Docker base image python:3.12-slim must be available locally or at build time",
    ]
    run(["docker", "rm", "-f", CONTAINER])
    results["container"]["cleaned_up"] = True


container_started = False
exit_code = 1
try:
    main()
    exit_code = 0 if results.get("passed") else 1
except Exception as exc:
    results["errors"].append(repr(exc))
finally:
    try:
        run(["docker", "rm", "-f", CONTAINER])
        results["container_cleanup_attempted"] = True
    except Exception as exc:
        results["errors"].append("cleanup: " + repr(exc))
    results["finished_at"] = datetime.now(timezone.utc).isoformat()
    with open(RESULT_PATH, "w", encoding="utf-8") as handle:
        json.dump(results, handle, indent=2, sort_keys=True)

print(
    json.dumps(
        {
            "passed": results.get("passed"),
            "errors": results.get("errors"),
            "revision": results.get("revision", {}).get("head"),
            "unit_tests": {
                k: v["returncode"] for k, v in results.get("unit_tests", {}).items()
            },
            "docker_build_returncode": results.get("docker_build", {}).get("returncode"),
            "container_healthy": results.get("container", {}).get("healthy"),
            "container_startup_ms": results.get("container", {}).get("startup_ms"),
            "checks": [
                {"name": c["name"], "passed": c["passed"]}
                for c in results.get("checks", [])
            ],
            "performance": results.get("performance"),
        },
        indent=2,
        sort_keys=True,
    )
)
sys.exit(exit_code)
