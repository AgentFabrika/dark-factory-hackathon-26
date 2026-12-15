import hashlib
import http.client
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
TUNE_EVIDENCE = "/home/lab/rehearsal3/band-work/checks/live/tune"
sys.path.insert(0, os.path.join(TUNE_EVIDENCE, "stage2-measure"))
from chromium_cdp import Browser

REPO = "/home/lab/rehearsal3/band-work/result"
REV = "ec819b282782e34d114c79df2bb616c58d24f3e4"
EXPECTED_TREE = "ff41da177514e237f484ad7729e7999d0745bd87"
CLONE = os.path.join(HERE, "clone")
IMAGE = "r3tune-measure-stage3:ec819b2"
CONTAINER = "r3tune-measure-stage3-ec819b2"
RESULT_PATH = os.path.join(HERE, "e2e_results.json")
EXPECTED_PAGE_SHA = "1063c582cae774d0a10565acd50568d9a8dfac7cf3dbb9ddaf32c6cbadef52b4"
EXPECTED_COUNTER_SHA = "a5fc2f8726ce04cc85c73a6fe33f6134f5c9bbd82b89dad2a98be0a22db2b0a6"
EXPECTED_CONCURRENCY_SHA = "add74d65236441a1c963c2a1badb6035193543755099943aea674227c57b50f9"

results = {
    "started_at": datetime.now(timezone.utc).isoformat(),
    "requested_revision": REV,
    "expected_tree": EXPECTED_TREE,
    "repo": REPO,
    "evidence_dir": HERE,
    "checks": [],
    "browser_checks": [],
    "burst_details": {},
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
    path = os.path.join(HERE, name)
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


def summarise(samples):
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


def body_json(response):
    return json.loads(response["body"].decode("utf-8"))


def is_json_content_type(response):
    return response["headers"].get("content-type", "").lower().startswith(
        "application/json"
    )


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


def add_browser_check(name, passed, expected, observed, latency_ms=None):
    results["browser_checks"].append(
        {
            "name": name,
            "passed": bool(passed),
            "expected": expected,
            "observed": observed,
            "latency_ms": latency_ms,
        }
    )


class RawPageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.elements = []
        self.resources = []
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        tag_name = tag.lower()
        attr_map = dict(attrs)
        self.elements.append((tag_name, attr_map))
        for key in ("src", "href"):
            if key in attr_map and attr_map[key] is not None:
                self.resources.append((tag_name, key, attr_map[key]))
        if tag_name == "script":
            self.scripts.append({"attrs": attr_map, "has_src": "src" in attr_map})

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


JS_DOM_STATE = """
(() => {
  const values = document.querySelectorAll('[data-testid="counter-value"]');
  const buttons = document.querySelectorAll('[data-testid="increment-button"]');
  const valueElement = values.length ? values[0] : null;
  const button = buttons.length ? buttons[0] : null;
  return {
    value: valueElement ? valueElement.textContent : null,
    valueCount: values.length,
    buttonCount: buttons.length,
    buttonTag: button ? button.tagName : null,
    readyState: document.readyState
  };
})()
"""

JS_EXTERNAL_RESOURCES = """
(() => {
  const nodes = Array.from(document.querySelectorAll('[src], [href]'));
  return nodes
    .map(function (node) {
      return node.getAttribute('src') || node.getAttribute('href');
    })
    .filter(function (value) {
      return value && !value.startsWith('data:');
    });
})()
"""

JS_RESOURCE_NAMES = """
performance.getEntriesByType('resource').map(function (entry) { return entry.name; })
"""

JS_WAIT_TEXT = """
(async () => {
  const expected = %s;
  const timeoutMs = %d;
  const element = document.querySelector('[data-testid="counter-value"]');
  const start = performance.now();
  return await new Promise((resolve) => {
    function check() {
      const elapsed = performance.now() - start;
      if (element && element.textContent === expected) {
        resolve({ok: true, ms: elapsed, text: element.textContent});
      } else if (elapsed > timeoutMs) {
        resolve({ok: false, ms: elapsed, text: element ? element.textContent : null});
      } else {
        setTimeout(check, 2);
      }
    }
    check();
  });
})()
"""

JS_CLICK_MEASURE = """
(async () => {
  const expected = %s;
  const timeoutMs = %d;
  const clicks = %d;
  const element = document.querySelector('[data-testid="counter-value"]');
  const button = document.querySelector('[data-testid="increment-button"]');
  const start = performance.now();
  for (let index = 0; index < clicks; index += 1) {
    button.click();
  }
  return await new Promise((resolve) => {
    function check() {
      const elapsed = performance.now() - start;
      if (element.textContent === expected) {
        resolve({ok: true, ms: elapsed, text: element.textContent});
      } else if (elapsed > timeoutMs) {
        resolve({ok: false, ms: elapsed, text: element.textContent});
      } else {
        setTimeout(check, 1);
      }
    }
    check();
  });
})()
"""


def dom_state(browser):
    return browser.cdp.evaluate(JS_DOM_STATE)


def click_and_measure(browser, expected, clicks=1, timeout_ms=3000):
    expression = JS_CLICK_MEASURE % (
        json.dumps(str(expected)),
        int(timeout_ms),
        int(clicks),
    )
    return browser.cdp.evaluate(expression, timeout=(timeout_ms / 1000.0) + 5)


def wait_for_text(browser, expected, timeout_ms=2000):
    expression = JS_WAIT_TEXT % (json.dumps(str(expected)), int(timeout_ms))
    return browser.cdp.evaluate(expression, timeout=(timeout_ms / 1000.0) + 5)


def wait_for_resource(browser, expected_path="/counter", timeout=2.0):
    deadline = time.time() + timeout
    names = []
    while time.time() < deadline:
        names = browser.cdp.evaluate(JS_RESOURCE_NAMES) or []
        paths = [urllib.parse.urlsplit(name).path for name in names]
        if expected_path in paths:
            return True, names
        time.sleep(0.01)
    return False, names


def reset_counter(port, value):
    return call(
        port,
        "POST",
        "/_test/reset",
        body={"value": value},
        headers={"Content-Type": "application/json"},
        timeout=10,
    )


def run_burst(port, base_seed, reset_value=None, clients=20):
    if reset_value is not None:
        reset_response = reset_counter(port, reset_value)
        if reset_response["status"] != 204:
            return {
                "passed": False,
                "base_seed": base_seed,
                "error": f"reset status {reset_response['status']}",
            }
    barrier = threading.Barrier(clients)
    results_by_client = [None] * clients
    transport_errors = []

    def worker(index):
        try:
            barrier.wait()
            started = time.perf_counter()
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                connection.request("POST", "/counter/increment", body=b"")
                response = connection.getresponse()
                data = response.read()
                status = response.status
            finally:
                connection.close()
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            results_by_client[index] = {
                "status": status,
                "body": data,
                "latency_ms": elapsed_ms,
            }
        except Exception as exc:
            transport_errors.append(f"{index}: {exc!r}")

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
    for item in results_by_client:
        if item is None:
            continue
        statuses.append(item["status"])
        latencies.append(item["latency_ms"])
        try:
            values.append(body_json(item)["value"])
        except Exception as exc:
            body_errors.append(repr(exc))
    final_read = call(port, "GET", "/counter")
    final_value = (
        body_json(final_read)["value"] if final_read["status"] == 200 else None
    )
    expected_values = list(range(base_seed + 1, base_seed + clients + 1))
    status_map = {str(code): statuses.count(code) for code in set(statuses)}
    passed = bool(
        not transport_errors
        and not body_errors
        and len(statuses) == clients
        and all(status == 200 for status in statuses)
        and sorted(values) == expected_values
        and final_value == base_seed + clients
    )
    max_client_latency = max(latencies) if latencies else None
    return {
        "passed": passed,
        "base_seed": base_seed,
        "reset_before_burst": reset_value,
        "clients": clients,
        "expected_final": base_seed + clients,
        "final_value": final_value,
        "statuses": status_map,
        "values_exact": sorted(values) == expected_values,
        "values_count": len(values),
        "transport_errors": transport_errors,
        "body_errors": body_errors,
        "wall_ms": wall_ms,
        "client_latency": summarise(latencies),
        "max_client_latency_ms": max_client_latency,
        "tail_gt_200ms": bool(
            max_client_latency is not None and max_client_latency > 200.0
        ),
        "tail_gt_500ms": bool(
            max_client_latency is not None and max_client_latency > 500.0
        ),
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
    max_client = max(
        item["max_client_latency_ms"]
        for item in burst_results
        if item.get("max_client_latency_ms") is not None
    )
    return {
        "seed": seed,
        "bursts": bursts,
        "reset_each": reset_each,
        "passed": bool(
            all(item.get("passed") for item in burst_results)
            and len(burst_results) == bursts
        ),
        "max_client_latency_ms": max_client,
        "tails_gt_200ms": sum(
            1 for item in burst_results if item.get("tail_gt_200ms")
        ),
        "tails_gt_500ms": sum(
            1 for item in burst_results if item.get("tail_gt_500ms")
        ),
        "results": burst_results,
    }


def main():
    if os.path.exists(CLONE):
        shutil.rmtree(CLONE)
    clone_result = run(["git", "clone", "--no-hardlinks", REPO, CLONE])
    if clone_result["returncode"] != 0:
        raise RuntimeError("git clone failed: " + clone_result["stderr"])
    checkout_result = run(["git", "-C", CLONE, "checkout", "--detach", REV])
    if checkout_result["returncode"] != 0:
        raise RuntimeError("git checkout failed: " + checkout_result["stderr"])

    head = run(["git", "-C", CLONE, "rev-parse", "HEAD"])["stdout"].strip()
    tree = run(["git", "-C", CLONE, "rev-parse", "HEAD^{tree}"])["stdout"].strip()
    status = run(["git", "-C", CLONE, "status", "--porcelain"])["stdout"].strip()
    log = run(["git", "-C", CLONE, "log", "-1", "--format=%H%n%an%n%ae%n%s"])[
        "stdout"
    ].strip().splitlines()
    page_sha = sha256_file(os.path.join(CLONE, "stage-3", "index.html"))
    counter_sha = sha256_file(os.path.join(CLONE, "stage-3", "counter.py"))
    concurrency_sha = sha256_file(
        os.path.join(CLONE, "stage-3", "concurrency.py")
    )
    results["revision"] = {
        "requested": REV,
        "head": head,
        "head_matches": head == REV,
        "tree": tree,
        "tree_matches": tree == EXPECTED_TREE,
        "clean_before_tests": status == "",
        "commit_metadata": log,
        "stage3_files": {
            name: sha256_file(os.path.join(CLONE, "stage-3", name))
            for name in sorted(os.listdir(os.path.join(CLONE, "stage-3")))
            if os.path.isfile(os.path.join(CLONE, "stage-3", name))
        },
        "stage3_page_sha256": page_sha,
        "stage3_page_sha256_matches": page_sha == EXPECTED_PAGE_SHA,
        "stage3_counter_sha256": counter_sha,
        "stage3_counter_sha256_matches": counter_sha == EXPECTED_COUNTER_SHA,
        "stage3_concurrency_sha256": concurrency_sha,
        "stage3_concurrency_sha256_matches": concurrency_sha
        == EXPECTED_CONCURRENCY_SHA,
    }

    unit_tests = {}
    for label, test_path in [
        ("stage3_test_concurrency", "stage-3/test_concurrency.py"),
        ("stage3_test_counter", "stage-3/test_counter.py"),
        ("stage3_test_page", "stage-3/test_page.py"),
        ("stage3_test_server", "stage-3/test_server.py"),
        ("stage2_test_counter", "stage-2/test_counter.py"),
        ("stage2_test_page", "stage-2/test_page.py"),
        ("stage2_test_server", "stage-2/test_server.py"),
        ("stage1_test_counter", "stage-1/test_counter.py"),
        ("stage1_test_server", "stage-1/test_server.py"),
    ]:
        test_result = run(["python3", test_path], cwd=CLONE, timeout=180)
        log_path = save_log(
            label + ".log", test_result["stdout"] + test_result["stderr"]
        )
        unit_tests[label] = {
            "path": test_path,
            "returncode": test_result["returncode"],
            "duration_ms": test_result["duration_ms"],
            "log": log_path,
            "tail": (test_result["stdout"] + test_result["stderr"])[-700:],
        }
    results["unit_tests"] = unit_tests

    build_result = run(
        ["docker", "build", "--pull=false", "-t", IMAGE, "stage-3"],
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
        "tail": (build_result["stdout"] + build_result["stderr"])[-1000:],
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

    response = call(port, "GET", "/health")
    add_check(
        "stage1 GET /health",
        response["status"] == 200
        and body_json(response) == {"status": "ok"}
        and is_json_content_type(response),
        {"status": 200, "json": {"status": "ok"}},
        {
            "status": response["status"],
            "body": body_json(response) if response["status"] == 200 else None,
        },
        response["latency_ms"],
    )
    response = call(port, "GET", "/counter")
    add_check(
        "stage1 GET /counter initial 0",
        response["status"] == 200 and body_json(response) == {"value": 0},
        {"status": 200, "json": {"value": 0}},
        {
            "status": response["status"],
            "body": body_json(response) if response["status"] == 200 else None,
        },
        response["latency_ms"],
    )
    inc1 = call(port, "POST", "/counter/increment", body=b"")
    inc2 = call(
        port,
        "POST",
        "/counter/increment",
        body=b"{}",
        headers={"Content-Type": "application/json"},
    )
    add_check(
        "stage1 increment empty and {} return 1 then 2",
        inc1["status"] == 200
        and body_json(inc1) == {"value": 1}
        and inc2["status"] == 200
        and body_json(inc2) == {"value": 2},
        {"values": [1, 2]},
        {
            "first": body_json(inc1) if inc1["status"] == 200 else None,
            "second": body_json(inc2) if inc2["status"] == 200 else None,
        },
        inc1["latency_ms"] + inc2["latency_ms"],
    )
    reset_latencies = []
    reset7 = reset_counter(port, 7)
    reset_latencies.append(reset7["latency_ms"])
    read7 = call(port, "GET", "/counter")
    inc8 = call(port, "POST", "/counter/increment", body=b"")
    inc9 = call(port, "POST", "/counter/increment", body=b"")
    read9 = call(port, "GET", "/counter")
    add_check(
        "stage1 reset 7 -> 204 empty; 8 then 9; read 9",
        reset7["status"] == 204
        and reset7["body"] == b""
        and read7["status"] == 200
        and body_json(read7) == {"value": 7}
        and body_json(inc8) == {"value": 8}
        and body_json(inc9) == {"value": 9}
        and body_json(read9) == {"value": 9},
        {"reset_status": 204, "reset_body_len": 0, "values": [7, 8, 9, 9]},
        {
            "reset_status": reset7["status"],
            "reset_body_len": len(reset7["body"]),
            "values": [
                body_json(read7),
                body_json(inc8),
                body_json(inc9),
                body_json(read9),
            ],
        },
        reset7["latency_ms"]
        + read7["latency_ms"]
        + inc8["latency_ms"]
        + inc9["latency_ms"]
        + read9["latency_ms"],
    )
    for seed in (0, 1000000, 3):
        reset_response = reset_counter(port, seed)
        reset_latencies.append(reset_response["latency_ms"])
        read_response = call(port, "GET", "/counter")
        add_check(
            f"stage1 repeated reset {seed} synchronous",
            reset_response["status"] == 204
            and reset_response["body"] == b""
            and body_json(read_response) == {"value": seed},
            {"reset_status": 204, "reset_body_len": 0, "read": {"value": seed}},
            {
                "reset_status": reset_response["status"],
                "reset_body_len": len(reset_response["body"]),
                "read": body_json(read_response),
            },
            reset_response["latency_ms"] + read_response["latency_ms"],
        )
    inc_after_max = call(port, "POST", "/counter/increment", body=b"")
    add_check(
        "stage1 increments beyond 1000000",
        inc_after_max["status"] == 200 and body_json(inc_after_max) == {"value": 4},
        {"status": 200, "json": {"value": 4}},
        {
            "status": inc_after_max["status"],
            "body": body_json(inc_after_max)
            if inc_after_max["status"] == 200
            else None,
        },
        inc_after_max["latency_ms"],
    )

    reset_page = reset_counter(port, 3)
    reset_latencies.append(reset_page["latency_ms"])
    page_response = call(port, "GET", "/")
    raw_page = page_response["body"].decode("utf-8", "replace")
    parser = RawPageParser()
    parser.feed(raw_page)
    parser.close()
    counter_values = [
        (tag, attrs)
        for tag, attrs in parser.elements
        if attrs.get("data-testid") == "counter-value"
    ]
    increment_buttons = [
        (tag, attrs)
        for tag, attrs in parser.elements
        if attrs.get("data-testid") == "increment-button"
    ]
    value_match = re.search(
        r'<([a-zA-Z0-9]+)\b[^>]*data-testid=["\']counter-value["\'][^>]*>(.*?)</\1>',
        raw_page,
        re.DOTALL,
    )
    value_text = value_match.group(2) if value_match else None
    external_refs = [
        ref
        for ref in parser.resources
        if not (
            ref[2].startswith("data:")
            or ("://" not in ref[2] and not ref[2].startswith("//"))
        )
    ]
    add_check(
        "stage2 GET / page structure and current value unchanged",
        page_response["status"] == 200
        and page_response["headers"]
        .get("content-type", "")
        .lower()
        .startswith("text/html")
        and len(counter_values) == 1
        and len(increment_buttons) == 1
        and increment_buttons[0][0] == "button"
        and value_text == "3"
        and external_refs == []
        and "http://" not in raw_page
        and "https://" not in raw_page
        and len(parser.scripts) == 1
        and parser.scripts[0]["has_src"] is False,
        {
            "status": 200,
            "counter_value_count": 1,
            "increment_button_count": 1,
            "value_text": "3",
            "external_refs": [],
            "inline_script_count": 1,
        },
        {
            "status": page_response["status"],
            "counter_value_count": len(counter_values),
            "increment_button_count": len(increment_buttons),
            "value_text": value_text,
            "external_refs": external_refs,
            "inline_script_count": len(parser.scripts),
        },
        page_response["latency_ms"],
    )

    reset_while_running = reset_counter(port, 500000)
    reset_latencies.append(reset_while_running["latency_ms"])
    immediate_read = call(port, "GET", "/counter")
    stop_reset_workers = threading.Event()
    reset_worker_errors = []

    def reset_worker():
        try:
            while not stop_reset_workers.is_set():
                response = call(port, "POST", "/counter/increment", body=b"")
                if response["status"] != 200:
                    reset_worker_errors.append(f"status {response['status']}")
        except Exception as exc:
            reset_worker_errors.append(repr(exc))

    reset_workers = [
        threading.Thread(target=reset_worker, daemon=True) for _ in range(4)
    ]
    for thread in reset_workers:
        thread.start()
    time.sleep(0.03)
    reset_during = reset_counter(port, 600000)
    reset_latencies.append(reset_during["latency_ms"])
    immediate_after_reset = call(port, "GET", "/counter")
    stop_reset_workers.set()
    for thread in reset_workers:
        thread.join(timeout=2.0)
    after_reset_zero = reset_counter(port, 0)
    reset_latencies.append(after_reset_zero["latency_ms"])
    after_zero_read = call(port, "GET", "/counter")
    immediate_after_value = (
        body_json(immediate_after_reset)["value"]
        if immediate_after_reset["status"] == 200
        else None
    )
    reset_concurrency_passed = bool(
        reset_while_running["status"] == 204
        and reset_during["status"] == 204
        and reset_during["body"] == b""
        and isinstance(immediate_after_value, int)
        and immediate_after_value >= 600000
        and not reset_worker_errors
        and after_reset_zero["status"] == 204
        and after_reset_zero["body"] == b""
        and body_json(after_zero_read) == {"value": 0}
    )
    add_check(
        "stage1 reset under concurrent increments synchronous",
        reset_concurrency_passed,
        {"reset_status": 204, "immediate_read_gte": 600000, "after_zero": {"value": 0}},
        {
            "reset_status": reset_during["status"],
            "reset_body_len": len(reset_during["body"]),
            "immediate_read": immediate_after_value,
            "worker_errors": reset_worker_errors[:3],
            "after_zero": body_json(after_zero_read)
            if after_zero_read["status"] == 200
            else None,
        },
        reset_during["latency_ms"],
    )

    burst_scenarios = [
        ("seed0_reset_each_3", 0, 3, True),
        ("seed7_reset_each_3", 7, 3, True),
        ("seed1000000_reset_each_3", 1000000, 3, True),
        ("seed42_reset_each_3", 42, 3, True),
        ("seed0_cumulative_3", 0, 3, False),
        ("seed7_cumulative_3", 7, 3, False),
    ]
    all_bursts = []
    for name, seed, bursts, reset_each in burst_scenarios:
        sequence = run_burst_sequence(port, seed, bursts, reset_each)
        results["burst_details"][name] = sequence
        for item in sequence["results"]:
            item["scenario"] = name
            all_bursts.append(item)
        add_check(
            f"stage3 bursts {name}",
            sequence["passed"],
            {
                "bursts": bursts,
                "clients": 20,
                "seed": seed,
                "reset_each": reset_each,
                "all_200": True,
                "values_consecutive_unique": True,
                "no_transport_errors": True,
                "no_5xx": True,
            },
            {
                "passed": sequence["passed"],
                "burst_count": len(sequence["results"]),
                "max_client_latency_ms": sequence["max_client_latency_ms"],
                "tails_gt_200ms": sequence["tails_gt_200ms"],
                "tails_gt_500ms": sequence["tails_gt_500ms"],
                "bursts": [
                    {
                        "burst_index": item.get("burst_index"),
                        "passed": item.get("passed"),
                        "base_seed": item.get("base_seed"),
                        "final_value": item.get("final_value"),
                        "statuses": item.get("statuses"),
                        "values_exact": item.get("values_exact"),
                        "transport_errors": item.get("transport_errors"),
                        "max_client_latency_ms": item.get("max_client_latency_ms"),
                    }
                    for item in sequence["results"]
                ],
            },
            sequence["max_client_latency_ms"],
        )

    browser = Browser()
    try:
        reset_browser = reset_counter(port, 7)
        reset_latencies.append(reset_browser["latency_ms"])
        browser.goto(f"http://127.0.0.1:{port}/?n=1")
        dom_at_load = dom_state(browser)
        external_resources = browser.cdp.evaluate(JS_EXTERNAL_RESOURCES)
        resource_ok, resource_names = wait_for_resource(
            browser, "/counter", timeout=2.0
        )
        resource_paths = [
            urllib.parse.urlsplit(name).path for name in resource_names
        ]
        add_browser_check(
            "browser stage2 load shows seeded 7 and reads GET /counter",
            dom_at_load["value"] == "7"
            and dom_at_load["valueCount"] == 1
            and dom_at_load["buttonCount"] == 1
            and dom_at_load["buttonTag"] == "BUTTON"
            and external_resources == []
            and resource_ok
            and "/counter" in resource_paths,
            {
                "value": "7",
                "valueCount": 1,
                "buttonCount": 1,
                "buttonTag": "BUTTON",
                "resource_/counter": True,
                "external_resources": [],
            },
            {
                "dom_at_load": dom_at_load,
                "external_resources": external_resources,
                "resource_paths": resource_paths,
            },
        )
        click_result = click_and_measure(browser, "8", clicks=1)
        time.sleep(0.05)
        dom_after_click = dom_state(browser)
        server_after_click = call(port, "GET", "/counter")
        add_browser_check(
            "browser stage2 single click displays returned 8",
            click_result["ok"]
            and dom_after_click["value"] == "8"
            and body_json(server_after_click) == {"value": 8},
            {"display": "8", "server": {"value": 8}},
            {
                "click": click_result,
                "dom": dom_after_click,
                "server": body_json(server_after_click)
                if server_after_click["status"] == 200
                else None,
            },
            click_result["ms"],
        )
        external_inc = call(port, "POST", "/counter/increment", body=b"")
        browser.goto(f"http://127.0.0.1:{port}/?n=2")
        dom_after_reload = dom_state(browser)
        reload_resource_ok, reload_names = wait_for_resource(
            browser, "/counter", timeout=2.0
        )
        reload_paths = [urllib.parse.urlsplit(name).path for name in reload_names]
        click_after_reload = click_and_measure(browser, "10", clicks=1)
        time.sleep(0.05)
        dom_after_second_click = dom_state(browser)
        server_after_second_click = call(port, "GET", "/counter")
        add_browser_check(
            "browser stage2 reload sees external increment and click displays 10",
            external_inc["status"] == 200
            and body_json(external_inc) == {"value": 9}
            and dom_after_reload["value"] == "9"
            and reload_resource_ok
            and "/counter" in reload_paths
            and click_after_reload["ok"]
            and dom_after_second_click["value"] == "10"
            and body_json(server_after_second_click) == {"value": 10},
            {
                "external_value": 9,
                "dom_at_reload": "9",
                "resource_/counter": True,
                "after_click_display": "10",
                "server": {"value": 10},
            },
            {
                "dom_at_reload": dom_after_reload,
                "reload_resource_paths": reload_paths,
                "click": click_after_reload,
                "dom_after_click": dom_after_second_click,
                "server": body_json(server_after_second_click)
                if server_after_second_click["status"] == 200
                else None,
            },
            click_after_reload["ms"],
        )
        reset_triple = reset_counter(port, 7)
        reset_latencies.append(reset_triple["latency_ms"])
        browser.goto(f"http://127.0.0.1:{port}/?n=3")
        loaded7 = wait_for_text(browser, "7", timeout_ms=2000)
        triple_result = click_and_measure(browser, "10", clicks=3)
        time.sleep(0.05)
        dom_after_triple = dom_state(browser)
        server_after_triple = call(port, "GET", "/counter")
        add_browser_check(
            "browser stage2 rapid triple click displays 10 and server is 10",
            loaded7["ok"]
            and triple_result["ok"]
            and dom_after_triple["value"] == "10"
            and body_json(server_after_triple) == {"value": 10},
            {"initial": "7", "clicks": 3, "display": "10", "server": {"value": 10}},
            {
                "triple": triple_result,
                "dom": dom_after_triple,
                "server": body_json(server_after_triple)
                if server_after_triple["status"] == 200
                else None,
            },
            triple_result["ms"],
        )
    finally:
        browser.close()

    sequential_get_latencies = []
    for _ in range(100):
        r = call(port, "GET", "/counter")
        sequential_get_latencies.append(r["latency_ms"])
    page_latencies = []
    for _ in range(20):
        r = call(port, "GET", "/")
        page_latencies.append(r["latency_ms"])

    results["performance"] = {
        "sequential_get_counter_100": summarise(sequential_get_latencies),
        "page_get_20": summarise(page_latencies),
        "bursts": {
            "total_bursts": len(all_bursts),
            "all_passed": all(item.get("passed") for item in all_bursts),
            "total_increments": len(all_bursts) * 20,
            "max_client_latency_ms": max(
                item["max_client_latency_ms"] for item in all_bursts
            ),
            "max_wall_ms": max(item["wall_ms"] for item in all_bursts),
            "tail_gt_200ms_count": sum(
                1 for item in all_bursts if item.get("tail_gt_200ms")
            ),
            "tail_gt_500ms_count": sum(
                1 for item in all_bursts if item.get("tail_gt_500ms")
            ),
            "client_latency_max_by_burst": [
                item["max_client_latency_ms"] for item in all_bursts
            ],
            "wall_ms_by_burst": [item["wall_ms"] for item in all_bursts],
        },
        "reset_latency": summarise(reset_latencies),
        "browser_click_latency": summarise(
            [
                check["latency_ms"]
                for check in results["browser_checks"]
                if check["latency_ms"] is not None
            ]
        ),
        "max_http_request_latency_ms": max(
            [
                max(item["max_client_latency_ms"] for item in all_bursts),
                max(sequential_get_latencies),
                max(page_latencies),
            ]
        ),
        "max_reset_latency_ms": max(reset_latencies),
    }
    results["performance"]["within_5s_per_request"] = (
        results["performance"]["max_http_request_latency_ms"] < 5000.0
    )
    results["performance"]["within_10s_reset"] = (
        results["performance"]["max_reset_latency_ms"] < 10000.0
    )

    logs_result = run(["docker", "logs", CONTAINER])
    results["container"]["logs"] = save_log(
        "container.log", logs_result["stdout"] + logs_result["stderr"]
    )

    all_unit = all(item["returncode"] == 0 for item in unit_tests.values())
    stage3_bursts_passed = all(item.get("passed") for item in all_bursts)
    results["passed"] = bool(
        results["revision"]["head_matches"]
        and results["revision"]["tree_matches"]
        and results["revision"]["clean_before_tests"]
        and results["revision"]["stage3_page_sha256_matches"]
        and results["revision"]["stage3_counter_sha256_matches"]
        and results["revision"]["stage3_concurrency_sha256_matches"]
        and all_unit
        and all(check["passed"] for check in results["checks"])
        and all(check["passed"] for check in results["browser_checks"])
        and stage3_bursts_passed
        and reset_concurrency_passed
        and results["performance"]["within_5s_per_request"]
        and results["performance"]["within_10s_reset"]
    )
    results["limitations"] = [
        "memory-only counter resets to 0 on process restart by design",
        "localhost-only timing inside Docker container with 2 CPUs and 3 GiB memory",
        "bursts open 20 fresh TCP connections simultaneously after a barrier; no persistent-connection or multi-instance test",
        "Docker base image python:3.12-slim is locally cached; build uses --pull=false",
        "browser checks use local headless Chromium against the container over localhost",
    ]
    run(["docker", "rm", "-f", CONTAINER])
    results["container"]["cleaned_up"] = True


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
            "revision": results.get("revision"),
            "unit_tests": {
                key: value["returncode"]
                for key, value in results.get("unit_tests", {}).items()
            },
            "docker_build_returncode": results.get("docker_build", {}).get("returncode"),
            "container": results.get("container"),
            "checks": [
                {"name": check["name"], "passed": check["passed"]}
                for check in results.get("checks", [])
            ],
            "browser_checks": [
                {
                    "name": check["name"],
                    "passed": check["passed"],
                    "latency_ms": check["latency_ms"],
                }
                for check in results.get("browser_checks", [])
            ],
            "performance": results.get("performance"),
        },
        indent=2,
        sort_keys=True,
    )
)
sys.exit(exit_code)
