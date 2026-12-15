import argparse
import http.client
import json
import math
import socket
import subprocess
import threading
import time


def free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def call(port, method, path, body=None, headers=None, timeout=5):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    if isinstance(body, (dict, list)):
        body = json.dumps(body).encode()
    started = time.perf_counter()
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        data = response.read()
        status = response.status
        headers_out = {k.lower(): v for k, v in response.getheaders()}
    finally:
        connection.close()
    return {
        "status": status,
        "body": data,
        "headers": headers_out,
        "latency_ms": (time.perf_counter() - started) * 1000.0,
    }


def wait_health(port, timeout=60):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            response = call(port, "GET", "/health")
            if response["status"] == 200:
                return True
        except Exception:
            pass
        time.sleep(0.1)
    return False


def summarize(samples):
    ordered = sorted(samples)
    n = len(ordered)
    if not n:
        return {}

    def pct(q):
        k = (n - 1) * q
        f = math.floor(k)
        c = math.ceil(k)
        return ordered[f] if f == c else ordered[f] * (c - k) + ordered[c] * (k - f)

    return {
        "count": n,
        "min_ms": ordered[0],
        "mean_ms": sum(ordered) / n,
        "p50_ms": pct(0.5),
        "p95_ms": pct(0.95),
        "p99_ms": pct(0.99),
        "max_ms": ordered[-1],
    }


def run_burst(port, seed, clients=20):
    call(
        port,
        "POST",
        "/_test/reset",
        body={"value": seed},
        headers={"Content-Type": "application/json"},
    )
    barrier = threading.Barrier(clients)
    results = [None] * clients
    errors = []

    def worker(index):
        try:
            barrier.wait()
            results[index] = call(port, "POST", "/counter/increment", body=b"")
        except Exception as exc:
            errors.append(f"{index}: {exc!r}")

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(clients)]
    started = time.perf_counter()
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    elapsed_ms = (time.perf_counter() - started) * 1000.0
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
            values.append(json.loads(item["body"].decode())["value"])
        except Exception as exc:
            body_errors.append(repr(exc))
    final_read = call(port, "GET", "/counter")
    final_value = (
        json.loads(final_read["body"].decode())["value"]
        if final_read["status"] == 200
        else None
    )
    expected_values = list(range(seed + 1, seed + clients + 1))
    passed = (
        not errors
        and not body_errors
        and len(statuses) == clients
        and all(status == 200 for status in statuses)
        and sorted(values) == expected_values
        and final_value == seed + clients
    )
    return {
        "seed": seed,
        "passed": passed,
        "transport_errors": errors,
        "body_errors": body_errors,
        "statuses": {str(code): statuses.count(code) for code in set(statuses)},
        "values_count": len(values),
        "values_exact": sorted(values) == expected_values,
        "final_value": final_value,
        "expected_final": seed + clients,
        "wall_ms": elapsed_ms,
        "latency": summarize(latencies),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="r3tune-measure-stage2:8a5a3a9")
    parser.add_argument("--container", default="r3tune-burst-probe")
    parser.add_argument("--cycles", type=int, default=5)
    arguments = parser.parse_args()
    port = free_port()
    subprocess.run(["docker", "rm", "-f", arguments.container], capture_output=True)
    run_result = subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            arguments.container,
            "--cpus=2",
            "--memory=3g",
            "-e",
            "PORT=8080",
            "-p",
            f"127.0.0.1:{port}:8080",
            arguments.image,
        ],
        capture_output=True,
        text=True,
    )
    if run_result.returncode != 0:
        raise SystemExit(run_result.stderr)
    try:
        if not wait_health(port):
            raise SystemExit("not healthy")
        bursts = []
        for cycle in range(arguments.cycles):
            for seed in (0, 7, 1000000):
                burst = run_burst(port, seed)
                burst["cycle"] = cycle
                bursts.append(burst)
                print(json.dumps(burst, sort_keys=True))
        passed = all(item["passed"] for item in bursts)
        print(
            json.dumps(
                {
                    "image": arguments.image,
                    "cycles": arguments.cycles,
                    "burst_count": len(bursts),
                    "passed": passed,
                    "failed_bursts": [
                        {"cycle": b["cycle"], "seed": b["seed"], "passed": b["passed"]}
                        for b in bursts
                        if not b["passed"]
                    ],
                    "max_wall_ms": max(b["wall_ms"] for b in bursts),
                    "max_latency_ms": max(b["latency"]["max_ms"] for b in bursts),
                },
                indent=2,
                sort_keys=True,
            )
        )
    finally:
        subprocess.run(["docker", "rm", "-f", arguments.container], capture_output=True)


if __name__ == "__main__":
    main()
