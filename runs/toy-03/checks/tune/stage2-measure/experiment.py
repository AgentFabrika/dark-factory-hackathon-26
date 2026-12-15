import argparse
import hashlib
import http.client
import http.server
import json
import os
import random
import re
import statistics
import sys
import threading
import time
import urllib.parse
from datetime import datetime, timezone

from chromium_cdp import Browser

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "/home/lab/rehearsal3/band-work/result"
DELIVERABLE_PAGE = os.path.join(REPO, "stage-2", "index.html")
BASELINE_PATH = os.path.join(HERE, "baseline.html")
ALTERNATIVE_PATH = os.path.join(HERE, "alternative.html")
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


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class TestState:
    def __init__(self):
        self.lock = threading.RLock()
        self.value = 0
        self.get_delay = 0.0
        self.post_delay = 0.0
        self.requests = []
        self.active = 0
        self.html = ""
        self.placeholder_override = None

    def configure(
        self,
        value,
        get_delay_ms,
        post_delay_ms,
        html,
        placeholder_override=None,
    ):
        with self.lock:
            self.value = value
            self.get_delay = float(get_delay_ms)
            self.post_delay = float(post_delay_ms)
            self.html = html
            self.placeholder_override = placeholder_override
            self.requests = []
            self.active = 0

    def begin(self):
        with self.lock:
            self.active += 1

    def end(self):
        with self.lock:
            self.active -= 1

    def log(self, entry):
        with self.lock:
            entry["t"] = time.monotonic()
            self.requests.append(entry)

    def wait_idle(self, timeout=5.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            with self.lock:
                if self.active == 0:
                    return True
            time.sleep(0.003)
        return False

    def has_request(self, method, path, phase="start"):
        with self.lock:
            return any(
                item["method"] == method
                and item["path"] == path
                and item.get("phase") == phase
                for item in self.requests
            )

    def requests_for(self, method, path, phase=None):
        with self.lock:
            return [
                dict(item)
                for item in self.requests
                if item["method"] == method
                and item["path"] == path
                and (phase is None or item.get("phase") == phase)
            ]

    def counts(self):
        return {
            "get_counter": len(self.requests_for("GET", "/counter", "start")),
            "post_increment": len(
                self.requests_for("POST", "/counter/increment", "start")
            ),
            "get_page": len(self.requests_for("GET", "/", "serve")),
        }

    def current_value(self):
        with self.lock:
            return self.value

    def reset_value(self, value):
        with self.lock:
            self.value = value


def make_handler(state):
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format, *args):
            pass

        def _send(self, status, content_type, body):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if body:
                self.wfile.write(body)

        def do_GET(self):
            path = urllib.parse.urlsplit(self.path).path
            if path == "/":
                with state.lock:
                    html = state.html
                    value = (
                        state.value
                        if state.placeholder_override is None
                        else state.placeholder_override
                    )
                body = html.replace("__COUNTER_VALUE__", str(value)).encode("utf-8")
                state.log({"method": "GET", "path": "/", "phase": "serve"})
                self._send(200, "text/html; charset=utf-8", body)
                return
            if path == "/counter":
                state.begin()
                try:
                    with state.lock:
                        captured = state.value
                        delay = state.get_delay
                    state.log(
                        {
                            "method": "GET",
                            "path": "/counter",
                            "phase": "start",
                            "value": captured,
                            "delay_ms": delay,
                        }
                    )
                    if delay > 0:
                        time.sleep(delay / 1000.0)
                    state.log(
                        {
                            "method": "GET",
                            "path": "/counter",
                            "phase": "end",
                            "value": captured,
                        }
                    )
                    body = json.dumps(
                        {"value": captured}, separators=(",", ":")
                    ).encode("utf-8")
                    self._send(200, "application/json", body)
                finally:
                    state.end()
                return
            state.log({"method": "GET", "path": path, "phase": "404"})
            self._send(404, "application/json", b'{"error":"not found"}')

        def do_POST(self):
            path = urllib.parse.urlsplit(self.path).path
            length_header = self.headers.get("Content-Length")
            try:
                length = int(length_header) if length_header else 0
            except ValueError:
                length = 0
            if length > 0:
                self.rfile.read(length)
            if path == "/counter/increment":
                state.begin()
                try:
                    with state.lock:
                        state.value += 1
                        new_value = state.value
                        delay = state.post_delay
                    state.log(
                        {
                            "method": "POST",
                            "path": "/counter/increment",
                            "phase": "start",
                            "value": new_value,
                            "delay_ms": delay,
                        }
                    )
                    if delay > 0:
                        time.sleep(delay / 1000.0)
                    state.log(
                        {
                            "method": "POST",
                            "path": "/counter/increment",
                            "phase": "end",
                            "value": new_value,
                        }
                    )
                    body = json.dumps(
                        {"value": new_value}, separators=(",", ":")
                    ).encode("utf-8")
                    self._send(200, "application/json", body)
                finally:
                    state.end()
                return
            if path == "/_test/reset":
                state.reset_value(0)
                self._send(204, "application/json", b"")
                return
            state.log({"method": "POST", "path": path, "phase": "404"})
            self._send(404, "application/json", b'{"error":"not found"}')

    return Handler


def start_server(state):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, server.server_address[1]


def page_url(port, sequence_id):
    return f"http://127.0.0.1:{port}/?n={sequence_id}"


def external_increment(port):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("POST", "/counter/increment", body=b"")
        response = connection.getresponse()
        data = response.read()
        if response.status != 200:
            raise RuntimeError(f"external increment status {response.status}")
        return json.loads(data.decode("utf-8"))["value"]
    finally:
        connection.close()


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
    buttonText: button ? button.textContent : null,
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
  const element = document.querySelector('[data-testid="counter-value"]');
  const button = document.querySelector('[data-testid="increment-button"]');
  const start = performance.now();
  button.click();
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

JS_DOUBLE_CLICK_MEASURE = """
(async () => {
  const expected = %s;
  const timeoutMs = %d;
  const element = document.querySelector('[data-testid="counter-value"]');
  const button = document.querySelector('[data-testid="increment-button"]');
  const start = performance.now();
  button.click();
  button.click();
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


def wait_for_text(browser, expected, timeout_ms=2000):
    expression = JS_WAIT_TEXT % (json.dumps(str(expected)), int(timeout_ms))
    return browser.cdp.evaluate(expression, timeout=(timeout_ms / 1000.0) + 5)


def click_and_measure(browser, expected, timeout_ms=3000):
    expression = JS_CLICK_MEASURE % (json.dumps(str(expected)), int(timeout_ms))
    return browser.cdp.evaluate(expression, timeout=(timeout_ms / 1000.0) + 5)


def double_click_and_measure(browser, expected, timeout_ms=3000):
    expression = JS_DOUBLE_CLICK_MEASURE % (
        json.dumps(str(expected)),
        int(timeout_ms),
    )
    return browser.cdp.evaluate(expression, timeout=(timeout_ms / 1000.0) + 5)


def wait_for_get_start(state, timeout=2.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if state.has_request("GET", "/counter", "start"):
            return True
        time.sleep(0.001)
    return False


def run_early_click_trial(
    browser,
    port,
    state,
    html,
    sequence_id,
    value,
    get_delay_ms,
    post_delay_ms,
    timeout_ms=3000,
):
    state.wait_idle(timeout=2.0)
    state.configure(value, get_delay_ms, post_delay_ms, html)
    browser.goto(page_url(port, sequence_id))
    get_started = wait_for_get_start(state, timeout=2.0)
    result = click_and_measure(browser, value + 1, timeout_ms=timeout_ms)
    state.wait_idle(timeout=(get_delay_ms / 1000.0) + 5.0)
    dom = dom_state(browser)
    counts = state.counts()
    get_values = [
        item.get("value")
        for item in state.requests_for("GET", "/counter", "start")
    ]
    return {
        "ok": bool(
            get_started
            and result["ok"]
            and dom["value"] == str(value + 1)
            and counts["post_increment"] == 1
        ),
        "get_started_before_click": get_started,
        "display_ms": result["ms"],
        "observed_text": result["text"],
        "final_text": dom["value"],
        "post_count": counts["post_increment"],
        "get_values": get_values,
        "stale_get_captured_old": value in get_values,
        "server_value": state.current_value(),
    }


def run_structure_and_load(browser, port, state, html, sequence_id, value=7):
    state.wait_idle(timeout=2.0)
    state.configure(value, 0, 0, html)
    browser.goto(page_url(port, sequence_id))
    get_started = wait_for_get_start(state, timeout=2.0)
    result = wait_for_text(browser, value, timeout_ms=2000)
    dom = dom_state(browser)
    external_resources = browser.cdp.evaluate(JS_EXTERNAL_RESOURCES)
    counts = state.counts()
    passed = bool(
        get_started
        and result["ok"]
        and dom["valueCount"] == 1
        and dom["buttonCount"] == 1
        and dom["buttonTag"] == "BUTTON"
        and re.fullmatch(r"\d+", dom["value"] or "") is not None
        and external_resources == []
        and counts["get_counter"] >= 1
    )
    return {
        "passed": passed,
        "dom": dom,
        "display_ms": result["ms"],
        "request_counts": counts,
        "external_resources": external_resources,
    }


def run_load_reads_counter_with_stale_placeholder(
    browser, port, state, html, sequence_id, value=7
):
    state.wait_idle(timeout=2.0)
    state.configure(value, 0, 0, html, placeholder_override=123)
    browser.goto(page_url(port, sequence_id))
    get_started = wait_for_get_start(state, timeout=2.0)
    result = wait_for_text(browser, value, timeout_ms=2000)
    counts = state.counts()
    return {
        "passed": bool(get_started and result["ok"] and counts["get_counter"] >= 1),
        "display_ms": result["ms"],
        "observed_text": result["text"],
        "request_counts": counts,
    }


def run_single_click(browser, port, state, html, sequence_id, value=7):
    state.wait_idle(timeout=2.0)
    state.configure(value, 0, 0, html)
    browser.goto(page_url(port, sequence_id))
    get_started = wait_for_get_start(state, timeout=2.0)
    loaded = wait_for_text(browser, value, timeout_ms=2000)
    result = click_and_measure(browser, value + 1, timeout_ms=3000)
    state.wait_idle(timeout=2.0)
    dom = dom_state(browser)
    counts = state.counts()
    return {
        "passed": bool(
            get_started
            and loaded["ok"]
            and result["ok"]
            and dom["value"] == str(value + 1)
            and counts["post_increment"] == 1
            and state.current_value() == value + 1
        ),
        "display_ms": result["ms"],
        "request_counts": counts,
        "final_text": dom["value"],
        "server_value": state.current_value(),
    }


def run_double_click(
    browser, port, state, html, sequence_id, value, get_delay_ms, post_delay_ms
):
    state.wait_idle(timeout=2.0)
    state.configure(value, get_delay_ms, post_delay_ms, html)
    browser.goto(page_url(port, sequence_id))
    get_started = wait_for_get_start(state, timeout=2.0)
    loaded = wait_for_text(browser, value, timeout_ms=2000)
    result = double_click_and_measure(browser, value + 2, timeout_ms=3000)
    state.wait_idle(timeout=3.0)
    dom = dom_state(browser)
    counts = state.counts()
    return {
        "passed": bool(
            get_started
            and loaded["ok"]
            and result["ok"]
            and dom["value"] == str(value + 2)
            and counts["post_increment"] == 2
            and state.current_value() == value + 2
        ),
        "display_ms": result["ms"],
        "request_counts": counts,
        "final_text": dom["value"],
        "server_value": state.current_value(),
    }


def run_external_reload(
    browser,
    port,
    state,
    html,
    sequence_id,
    value,
    external_increments,
    click_after_reload,
):
    state.wait_idle(timeout=2.0)
    state.configure(value, 0, 0, html)
    browser.goto(page_url(port, sequence_id))
    get_started = wait_for_get_start(state, timeout=2.0)
    loaded = wait_for_text(browser, value, timeout_ms=2000)
    external_values = []
    for _ in range(external_increments):
        external_values.append(external_increment(port))
    state.wait_idle(timeout=2.0)
    server_after_external = state.current_value()
    gets_before_reload = state.counts()["get_counter"]
    browser.goto(page_url(port, sequence_id + 100000))
    dom_at_load = dom_state(browser)
    get_started_reload = wait_for_get_start(state, timeout=2.0)
    reloaded = wait_for_text(browser, server_after_external, timeout_ms=2000)
    counts_after_reload = state.counts()
    click_result = {"ok": True, "ms": 0.0, "text": dom_at_load["value"]}
    final_dom = dom_state(browser)
    if click_after_reload:
        click_result = click_and_measure(
            browser, server_after_external + 1, timeout_ms=3000
        )
        state.wait_idle(timeout=2.0)
        final_dom = dom_state(browser)
    passed = bool(
        get_started
        and loaded["ok"]
        and reloaded["ok"]
        and dom_at_load["value"] == str(server_after_external)
        and get_started_reload
        and counts_after_reload["get_counter"] >= gets_before_reload + 1
        and (
            not click_after_reload
            or (
                click_result["ok"]
                and final_dom["value"] == str(server_after_external + 1)
                and state.current_value() == server_after_external + 1
            )
        )
    )
    return {
        "passed": passed,
        "external_values": external_values,
        "dom_at_load": dom_at_load["value"],
        "server_after_external": server_after_external,
        "reload_display_ms": reloaded["ms"],
        "gets_before_reload": gets_before_reload,
        "gets_after_reload": counts_after_reload["get_counter"],
        "click": click_result,
        "final_text": final_dom["value"],
        "server_value": state.current_value(),
    }


def run_dev_correctness(browser, port, state, label, html, sequence):
    checks = {}
    checks["structure_and_load"] = run_structure_and_load(
        browser, port, state, html, next(sequence)
    )
    checks[
        "load_fetch_reads_counter_over_stale_placeholder"
    ] = run_load_reads_counter_with_stale_placeholder(
        browser, port, state, html, next(sequence)
    )
    checks["single_click"] = run_single_click(
        browser, port, state, html, next(sequence)
    )
    checks["rapid_double_click"] = run_double_click(
        browser, port, state, html, next(sequence), 7, 0, 40
    )
    checks["reload_after_external_increment"] = run_external_reload(
        browser, port, state, html, next(sequence), 7, 1, True
    )
    checks["early_click_delayed_stale_get"] = run_early_click_trial(
        browser, port, state, html, next(sequence), 7, 400, 20
    )
    passed = all(item.get("passed", item.get("ok", False)) for item in checks.values())
    return {"label": label, "passed": passed, "checks": checks}


def paired_summary(trials):
    differences = [
        trial["baseline"]["display_ms"] - trial["alternative"]["display_ms"]
        for trial in trials
    ]
    ratios = [
        trial["alternative"]["display_ms"] / trial["baseline"]["display_ms"]
        for trial in trials
    ]
    regressions_ms = [
        trial["alternative"]["display_ms"] - trial["baseline"]["display_ms"]
        for trial in trials
    ]
    regressions_ratio = [
        trial["alternative"]["display_ms"] / trial["baseline"]["display_ms"]
        for trial in trials
    ]
    return {
        "improvement_ms": {
            "min": min(differences),
            "median": statistics.median(differences),
            "max": max(differences),
        },
        "alt_over_baseline_ratio": {
            "min": min(ratios),
            "median": statistics.median(ratios),
            "max": max(ratios),
        },
        "worst_regression_ms": max(regressions_ms),
        "worst_regression_ratio": max(regressions_ratio),
        "alt_faster_count": sum(1 for value in differences if value > 0),
        "alt_improved_200ms_count": sum(1 for value in differences if value >= 200),
        "trials": len(trials),
    }


def run_selection():
    baseline_html = open(BASELINE_PATH, "r", encoding="utf-8").read()
    alternative_html = open(ALTERNATIVE_PATH, "r", encoding="utf-8").read()
    state = TestState()
    server, port = start_server(state)
    browser = Browser()
    sequence = iter(range(1, 100000))
    try:
        correctness = {
            "baseline": run_dev_correctness(
                browser, port, state, "baseline", baseline_html, sequence
            ),
            "alternative": run_dev_correctness(
                browser, port, state, "alternative", alternative_html, sequence
            ),
        }
        if not correctness["baseline"]["passed"]:
            raise SystemExit("baseline failed dev correctness; refusing selection")
        if not correctness["alternative"]["passed"]:
            raise SystemExit("alternative failed dev correctness; invalid alternative rejected")

        trial_count = 8
        order_rng = random.Random(515151)
        trials = []
        for trial_index in range(trial_count):
            order = ["baseline", "alternative"]
            order_rng.shuffle(order)
            results = {}
            for name in order:
                html = baseline_html if name == "baseline" else alternative_html
                results[name] = run_early_click_trial(
                    browser,
                    port,
                    state,
                    html,
                    next(sequence),
                    7,
                    400,
                    20,
                )
            trials.append(
                {
                    "trial": trial_index,
                    "order": order,
                    "baseline": results["baseline"],
                    "alternative": results["alternative"],
                }
            )
        summary = paired_summary(trials)
        both_ok = all(
            trial["baseline"]["ok"] and trial["alternative"]["ok"]
            for trial in trials
        )
        h1_holds = bool(
            correctness["baseline"]["passed"]
            and correctness["alternative"]["passed"]
            and both_ok
            and summary["improvement_ms"]["median"] >= 200.0
            and summary["alt_faster_count"] > trial_count / 2
            and summary["worst_regression_ms"] <= 20.0
        )
        choice = "alternative" if h1_holds else "baseline"
        selection = {
            "measured_at": datetime.now(timezone.utc).isoformat(),
            "protocol": os.path.join(HERE, "PROTOCOL.md"),
            "candidate_sha256": {
                "baseline": sha256_file(BASELINE_PATH),
                "alternative": sha256_file(ALTERNATIVE_PATH),
            },
            "correctness": correctness,
            "scenario": {
                "value": 7,
                "get_delay_ms": 400,
                "post_delay_ms": 20,
                "drag": "click immediately after page load before delayed GET returns",
                "trials": trial_count,
                "order_rng_seed": 515151,
            },
            "hypothesis_H1": "alternative reduces click-to-display median by >=200ms, faster in majority, worst regression <=20ms, all correctness checks pass",
            "both_correct_in_all_trials": both_ok,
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
            "decision_rule": "choose alternative only if both pass dev correctness and H1 holds; otherwise baseline",
            "paired_summary": summary,
            "both_correct_in_all_trials": both_ok,
            "chosen_candidate_sha256": selection["candidate_sha256"][choice],
            "baseline_sha256": selection["candidate_sha256"]["baseline"],
            "alternative_sha256": selection["candidate_sha256"]["alternative"],
            "selection_results": SELECTION_OUT,
            "reserved_cases_untouched": RESERVED_PATH,
        }
        with open(DECISION_OUT, "w", encoding="utf-8") as handle:
            json.dump(decision, handle, indent=2, sort_keys=True)
        print(json.dumps(decision, indent=2, sort_keys=True))
    finally:
        browser.close()
        server.shutdown()
        server.server_close()


def run_case(browser, port, state, html, case, sequence):
    kind = case["kind"]
    if kind == "early_click":
        return run_early_click_trial(
            browser,
            port,
            state,
            html,
            next(sequence),
            case["value"],
            case["get_delay_ms"],
            case["post_delay_ms"],
        )
    if kind == "double_click":
        return run_double_click(
            browser,
            port,
            state,
            html,
            next(sequence),
            case["value"],
            case["get_delay_ms"],
            case["post_delay_ms"],
        )
    if kind == "external_reload":
        return run_external_reload(
            browser,
            port,
            state,
            html,
            next(sequence),
            case["value"],
            case["external_increments"],
            case.get("click_after_reload", True),
        )
    raise SystemExit("unsupported case kind for single dispatch: " + kind)


def run_reserved():
    if not os.path.exists(DECISION_OUT):
        raise SystemExit("decision.json missing; freeze choice before reserved cases")
    with open(DECISION_OUT, "r", encoding="utf-8") as handle:
        decision = json.load(handle)
    deliverable_sha = sha256_file(DELIVERABLE_PAGE)
    if deliverable_sha != decision["chosen_candidate_sha256"]:
        raise SystemExit(
            "deliverable stage-2/index.html does not match frozen chosen SHA; update deliverable first"
        )
    baseline_html = open(BASELINE_PATH, "r", encoding="utf-8").read()
    alternative_html = open(ALTERNATIVE_PATH, "r", encoding="utf-8").read()
    candidates = {"baseline": baseline_html, "alternative": alternative_html}
    with open(RESERVED_PATH, "r", encoding="utf-8") as handle:
        reserved = json.load(handle)

    state = TestState()
    server, port = start_server(state)
    browser = Browser()
    sequence = iter(range(500001, 900000))
    try:
        cases_out = []
        for case in reserved["cases"]:
            if case["kind"] == "paired_performance":
                order_rng = random.Random(case.get("order_seed", 717171))
                trials = []
                for trial_index in range(case["trials"]):
                    order = ["baseline", "alternative"]
                    order_rng.shuffle(order)
                    results = {}
                    for name in order:
                        results[name] = run_early_click_trial(
                            browser,
                            port,
                            state,
                            candidates[name],
                            next(sequence),
                            case["value"],
                            case["get_delay_ms"],
                            case["post_delay_ms"],
                        )
                    trials.append(
                        {
                            "trial": trial_index,
                            "order": order,
                            "baseline": results["baseline"],
                            "alternative": results["alternative"],
                        }
                    )
                cases_out.append(
                    {
                        "id": case["id"],
                        "kind": case["kind"],
                        "paired_summary": paired_summary(trials),
                        "baseline_passed": all(t["baseline"]["ok"] for t in trials),
                        "alternative_passed": all(
                            t["alternative"]["ok"] for t in trials
                        ),
                        "trials": trials,
                    }
                )
            else:
                results = {}
                for name in ("baseline", "alternative"):
                    results[name] = run_case(
                        browser, port, state, candidates[name], case, sequence
                    )
                baseline_passed = results["baseline"].get(
                    "passed", results["baseline"].get("ok", False)
                )
                alternative_passed = results["alternative"].get(
                    "passed", results["alternative"].get("ok", False)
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
                        "baseline": results["baseline"],
                        "alternative": results["alternative"],
                        "baseline_passed": baseline_passed,
                        "alternative_passed": alternative_passed,
                    }
                )
        chosen = decision["choice"]
        chosen_passed = all(
            item.get(
                "baseline_passed"
                if chosen == "baseline"
                else "alternative_passed",
                False,
            )
            for item in cases_out
        )
        payload = {
            "ran_at": datetime.now(timezone.utc).isoformat(),
            "decision": decision,
            "deliverable_page_sha256": deliverable_sha,
            "frozen_choice_matches_deliverable": True,
            "cases": cases_out,
            "chosen": chosen,
            "chosen_all_reserved_passed": chosen_passed,
        }
        with open(RESERVED_OUT, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
        print(json.dumps(payload, indent=2, sort_keys=True))
    finally:
        browser.close()
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["select", "reserved"])
    arguments = parser.parse_args()
    if arguments.phase == "select":
        run_selection()
    else:
        run_reserved()
