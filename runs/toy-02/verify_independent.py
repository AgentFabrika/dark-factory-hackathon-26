import concurrent.futures
import http.client
import json
import os
import subprocess
import sys
import time
from pathlib import Path

STAGE1 = Path("/home/lab/work/band-work/checks/02/repo-d88fb53/stage-1")
OUT = Path("/home/lab/work/band-work/checks/02/mlcheck-d88fb53-independent")
LOG = OUT / "independent-checks.log"
RESULTS = []


def log(message):
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {message}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def serializable(value):
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, set):
        return sorted(value)
    if isinstance(value, dict):
        return {str(key): serializable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(item) for item in value]
    return value


def record(name, expected, actual, ok):
    RESULTS.append(
        {
            "name": name,
            "expected": serializable(expected),
            "actual": serializable(actual),
            "ok": bool(ok),
        }
    )
    log(f"{'PASS' if ok else 'FAIL'} {name}: expected={expected!r} actual={actual!r}")
    if not ok:
        raise AssertionError(f"{name}: expected {expected!r}, actual {actual!r}")


def run_cmd(args, cwd=None, check=True):
    log("$ " + " ".join(args) + (f"  (cwd={cwd})" if cwd else ""))
    proc = subprocess.run(args, cwd=cwd, text=True, capture_output=True)
    if proc.stdout:
        log(proc.stdout.rstrip())
    if proc.stderr:
        log(proc.stderr.rstrip())
    if check and proc.returncode != 0:
        raise RuntimeError(f"command failed ({proc.returncode}): {args}")
    return proc


def request(port, method, path, body=None, content_type=None):
    headers = {}
    if content_type:
        headers["Content-Type"] = content_type
    if body is not None:
        headers["Content-Length"] = str(len(body))
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        started = time.monotonic()
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        raw = response.read()
        elapsed = time.monotonic() - started
        return {
            "status": response.status,
            "headers": {k.lower(): v for k, v in response.getheaders()},
            "raw": raw,
            "elapsed": elapsed,
        }
    finally:
        conn.close()


def is_json_content_type(response):
    content_type = response["headers"].get("content-type", "")
    return content_type.split(";")[0].strip().lower() == "application/json"


def expect_json(name, response, status, payload):
    record(f"{name} status", status, response["status"], response["status"] == status)
    record(f"{name} content-type", "application/json", response["headers"].get("content-type"), is_json_content_type(response))
    record(f"{name} body", payload, response["raw"].decode(errors="replace"), json.loads(response["raw"]) == payload)
    record(f"{name} latency < 5s", "<5s", round(response["elapsed"], 4), response["elapsed"] < 5.0)


def expect_reset_204(name, response):
    record(f"{name} status", 204, response["status"], response["status"] == 204)
    record(f"{name} empty body", b"", response["raw"], response["raw"] == b"")
    record(f"{name} latency < 10s", "<10s", round(response["elapsed"], 4), response["elapsed"] < 10.0)
    record(f"{name} content-type absent or non-json-empty", "no body", response["headers"].get("content-type"), response["raw"] == b"")


def get_json(port, path):
    return request(port, "GET", path)


def increment(port, body):
    content_type = "application/json" if body == b"{}" else None
    return request(port, "POST", "/counter/increment", body=body, content_type=content_type)


def reset(port, value):
    return request(
        port,
        "POST",
        "/_test/reset",
        body=json.dumps({"value": value}).encode(),
        content_type="application/json",
    )


def wait_health(port, container):
    deadline = time.monotonic() + 60
    attempts = 0
    while time.monotonic() < deadline:
        attempts += 1
        try:
            response = get_json(port, "/health")
            if response["status"] == 200:
                record(f"{container} healthy within 60s", "<=60s", f"{attempts} attempts", True)
                return response
        except OSError:
            pass
        time.sleep(0.2)
    raise AssertionError(f"{container} did not become healthy within 60s")


def check_listener(container, expected_hex_port):
    proc = run_cmd(
        ["docker", "exec", container, "python", "-c", "print(open('/proc/net/tcp').read())"],
        check=True,
    )
    listening = False
    for line in proc.stdout.splitlines():
        fields = line.split()
        if len(fields) >= 4 and fields[1] == f"00000000:{expected_hex_port}" and fields[3] == "0A":
            listening = True
    record(f"{container} listening on 0.0.0.0:{int(expected_hex_port, 16)}", True, listening, listening)


def cleanup(container):
    proc = subprocess.run(["docker", "rm", "-f", container], text=True, capture_output=True)
    if proc.returncode == 0:
        log(f"removed container {container}")


def exercise_default_container():
    name = "mlcheck-s1-default-d88fb53"
    cleanup(name)
    log(f"starting {name} with default PORT, publishing 8080:8080")
    run_cmd(["docker", "run", "--rm", "-d", "--name", name, "-p", "8080:8080", "toy-stage-1"])
    try:
        started = time.monotonic()
        health = wait_health(8080, name)
        log(f"startup to health: {time.monotonic() - started:.3f}s")
        expect_json("default GET /health", health, 200, {"status": "ok"})
        record("default GET /health latency < 5s", "<5s", round(health["elapsed"], 4), health["elapsed"] < 5.0)

        expect_json("default fresh GET /counter", get_json(8080, "/counter"), 200, {"value": 0})
        expect_json("default GET /counter does not change", get_json(8080, "/counter"), 200, {"value": 0})
        expect_json("default increment empty body", increment(8080, b""), 200, {"value": 1})
        expect_json("default increment {}", increment(8080, b"{}"), 200, {"value": 2})
        expect_json("default GET after increments", get_json(8080, "/counter"), 200, {"value": 2})

        expect_reset_204("default reset 7", reset(8080, 7))
        expect_json("default GET after reset 7", get_json(8080, "/counter"), 200, {"value": 7})
        expect_json("default increment 7->8", increment(8080, b""), 200, {"value": 8})
        expect_json("default increment 8->9", increment(8080, b""), 200, {"value": 9})
        expect_json("default GET after 8,9", get_json(8080, "/counter"), 200, {"value": 9})
        health_after = get_json(8080, "/health")
        expect_json("default GET /health does not change counter", health_after, 200, {"status": "ok"})
        expect_json("default counter after health", get_json(8080, "/counter"), 200, {"value": 9})

        expect_reset_204("BOUNDARY reset 0 after nonzero", reset(8080, 0))
        expect_json("BOUNDARY GET after reset 0", get_json(8080, "/counter"), 200, {"value": 0})
        expect_json("BOUNDARY increment after reset 0", increment(8080, b""), 200, {"value": 1})

        expect_reset_204("default reset max 1000000", reset(8080, 1000000))
        expect_json("default GET after max reset", get_json(8080, "/counter"), 200, {"value": 1000000})
        expect_json("default increment max + 1", increment(8080, b""), 200, {"value": 1000001})

        expect_reset_204("default reset 42", reset(8080, 42))
        expect_json("default GET after reset 42", get_json(8080, "/counter"), 200, {"value": 42})
        expect_reset_204("default repeated reset 0", reset(8080, 0))
        expect_json("default GET after repeated reset 0", get_json(8080, "/counter"), 200, {"value": 0})

        count = 25
        with concurrent.futures.ThreadPoolExecutor(max_workers=count) as pool:
            futures = [pool.submit(increment, 8080, b"") for _ in range(count)]
            responses = [future.result() for future in futures]
        values = sorted(json.loads(response["raw"])["value"] for response in responses)
        statuses = {response["status"] for response in responses}
        record("concurrent increments all 200", {200}, statuses, statuses == {200})
        record("concurrent increments unique 1..25", list(range(1, count + 1)), values, values == list(range(1, count + 1)))
        expect_json("concurrent final GET", get_json(8080, "/counter"), 200, {"value": count})

        check_listener(name, "1F90")
        logs = run_cmd(["docker", "logs", name])
        log(f"container logs for {name}: {logs.stdout.strip()!r} {logs.stderr.strip()!r}")
    finally:
        cleanup(name)


def exercise_port_override():
    name = "mlcheck-s1-port-d88fb53"
    cleanup(name)
    log(f"starting {name} with PORT=9090, publishing 18081:9090")
    run_cmd(["docker", "run", "--rm", "-d", "--name", name, "-e", "PORT=9090", "-p", "18081:9090", "toy-stage-1"])
    try:
        health = wait_health(18081, name)
        expect_json("PORT override GET /health", health, 200, {"status": "ok"})
        expect_json("PORT override fresh GET /counter", get_json(18081, "/counter"), 200, {"value": 0})
        expect_json("PORT override increment", increment(18081, b"{}"), 200, {"value": 1})
        expect_reset_204("PORT override reset 0 boundary", reset(18081, 0))
        expect_json("PORT override GET after reset 0", get_json(18081, "/counter"), 200, {"value": 0})
        expect_json("PORT override increment after reset 0", increment(18081, b""), 200, {"value": 1})
        check_listener(name, "2382")
        logs = run_cmd(["docker", "logs", name])
        log(f"container logs for {name}: {logs.stdout.strip()!r} {logs.stderr.strip()!r}")
    finally:
        cleanup(name)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if LOG.exists():
        LOG.unlink()
    log("independent check start")
    build = run_cmd(["docker", "build", "-t", "toy-stage-1", "."], cwd=str(STAGE1))
    record("docker build exit code", 0, build.returncode, build.returncode == 0)
    exercise_default_container()
    exercise_port_override()
    summary = {
        "revision": subprocess.run(
            ["git", "-C", "/home/lab/work/band-work/checks/02/repo-d88fb53", "rev-parse", "HEAD"],
            text=True,
            capture_output=True,
            check=True,
        ).stdout.strip(),
        "stage_dir": str(STAGE1),
        "results": RESULTS,
        "all_passed": all(item["ok"] for item in RESULTS),
        "passed": sum(1 for item in RESULTS if item["ok"]),
        "total": len(RESULTS),
    }
    (OUT / "results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    log(f"independent check complete: {summary['passed']}/{summary['total']} passed")
    return 0 if summary["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
