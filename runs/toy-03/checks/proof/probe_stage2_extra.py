#!/usr/bin/env python3
"""Independent stage-2 browser probes beyond the prescribed suite.

Scenarios (derived from the stage-2 brief and the claimed early-click behavior):
1. Three synchronous rapid clicks: exactly three POST /counter/increment requests,
   final displayed value equals server state, no stale overwrite.
2. Delayed initial GET /counter and one click before it completes: the POST must
   not wait for the load GET; the late stale GET must not overwrite the newer clicked value.
3. Delayed initial GET /counter and two clicks before it completes: two POSTs,
   final display matches server, late stale GET ignored.

The server is always the real stage-2 service; only the initial GET /counter
response is held via browser request interception to simulate a slow load read.
"""
import argparse
import http.client
import json
import re
import sys
import time
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright


def api_request(base, method, path, body=None, timeout=10.0):
    u = urlparse(base)
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
    headers = {}
    if isinstance(body, (dict, list)):
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif isinstance(body, str):
        data = body.encode("utf-8")
    else:
        data = body
    try:
        conn.request(method, path, body=data, headers=headers)
        r = conn.getresponse()
        raw = r.read()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, raw
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()
    base = args.base_url.rstrip("/")
    base_netloc = urlparse(base).netloc
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "passed": bool(ok), "detail": str(detail)})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if detail and not ok else ""))

    def server_reset(v):
        st, hd, raw = api_request(base, "POST", "/_test/reset", {"value": v})
        return st == 204 and raw == b""

    def server_read():
        st, hd, raw = api_request(base, "GET", "/counter")
        if st != 200:
            raise RuntimeError("GET /counter status %s body %r" % (st, raw[:120]))
        d = json.loads(raw.decode())
        if not isinstance(d, dict) or set(d) != {"value"} or type(d["value"]) is not int:
            raise RuntimeError("bad counter body %r" % (raw[:120],))
        return d["value"]

    def wait_value(page, expected, timeout=6.0):
        loc = page.locator('[data-testid="counter-value"]')
        deadline = time.monotonic() + timeout
        last = None
        while time.monotonic() < deadline:
            try:
                last = loc.inner_text(timeout=500).strip()
            except Exception:
                last = None
            if last == str(expected):
                return True, last
            time.sleep(0.05)
        return False, last

    def display(page):
        try:
            return page.locator('[data-testid="counter-value"]').inner_text(timeout=500).strip()
        except Exception as e:
            return "<error:%r>" % (e,)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox"])

        # ---------- Scenario 1: three rapid synchronous clicks from 7 ----------
        check("scenario1 reset 7", server_reset(7))
        ctx = browser.new_context()
        page = ctx.new_page()
        reqs = []
        external = []
        failed = []

        def handler1(route, request):
            u = urlparse(request.url)
            if u.scheme in ("http", "https") and u.netloc != base_netloc:
                external.append(request.url)
                route.abort()
            else:
                route.continue_()

        ctx.route("**/*", handler1)
        page.on("request", lambda r: reqs.append(
            {"method": r.method, "url": r.url, "path": urlparse(r.url).path}))
        page.on("requestfailed", lambda r: failed.append({"url": r.url, "failure": r.failure}))
        page.goto(base + "/", wait_until="load", timeout=15000)
        ok7, obs7 = wait_value(page, 7)
        check("scenario1 initial load displays seeded 7", ok7, "observed=%r" % (obs7,))
        reqs.clear()
        external.clear()
        page.evaluate(
            """() => {
                 const b = document.querySelector('[data-testid="increment-button"]');
                 b.click(); b.click(); b.click();
               }"""
        )
        ok10, obs10 = wait_value(page, 10, 8.0)
        check("scenario1 three rapid clicks reach displayed 10", ok10, "observed=%r" % (obs10,))
        page.wait_for_timeout(500)
        posts = [r for r in reqs if r["path"] == "/counter/increment"]
        check("scenario1 exactly three POST /counter/increment requests",
              len(posts) == 3, "post_count=%d requests=%r" % (len(posts), reqs))
        check("scenario1 final display is 10 and only digits",
              display(page) == "10" and re.fullmatch(r"[0-9]+", display(page) or "") is not None,
              "display=%r" % (display(page),))
        check("scenario1 server state is 10 after rapid clicks", server_read() == 10,
              "server=%r" % (server_read(),))
        # one more single click after settling confirms returned value is next
        with page.expect_response(
            lambda r: r.request.method == "POST" and urlparse(r.url).path == "/counter/increment",
            timeout=6000,
        ) as ri:
            page.locator('[data-testid="increment-button"]').click(timeout=5000)
        check("scenario1 post-rapid single click returns 11",
              ri.value.status == 200 and ri.value.json().get("value") == 11,
              "status=%s body=%r" % (ri.value.status, ri.value.text()))
        ok11, obs11 = wait_value(page, 11)
        check("scenario1 post-rapid single click displays 11", ok11, "observed=%r" % (obs11,))
        check("scenario1 no external requests", len(external) == 0, "external=%r" % (external,))
        check("scenario1 no failed requests", len(failed) == 0, "failed=%r" % (failed,))
        ctx.close()

        # ---------- Helper for delayed initial GET scenarios ----------
        def run_delayed(label, seed, clicks, expected):
            check(label + " reset %d" % seed, server_reset(seed))
            ctx2 = browser.new_context()
            page2 = ctx2.new_page()
            pending = []
            reqs2 = []
            external2 = []

            def handler2(route, request):
                u = urlparse(request.url)
                if request.method == "GET" and u.path == "/counter":
                    pending.append((route, request.url))
                    return
                if u.scheme in ("http", "https") and u.netloc != base_netloc:
                    external2.append(request.url)
                    route.abort()
                else:
                    route.continue_()

            ctx2.route("**/*", handler2)
            page2.on("request", lambda r: reqs2.append(
                {"method": r.method, "url": r.url, "path": urlparse(r.url).path}))
            page2.goto(base + "/", wait_until="commit", timeout=15000)
            btn2 = page2.locator('[data-testid="increment-button"]')
            try:
                btn2.wait_for(state="visible", timeout=5000)
                check(label + " page button visible while load GET pending", True)
            except Exception as e:
                check(label + " page button visible while load GET pending", False, repr(e))
                ctx2.close()
                return
            deadline = time.monotonic() + 5
            while not pending and time.monotonic() < deadline:
                page2.wait_for_timeout(20)
            if not pending:
                check(label + " initial GET /counter captured pending", False, "requests=%r" % (reqs2,))
                ctx2.close()
                return
            check(label + " initial GET /counter captured pending", True)
            route, _url = pending[0]
            snap = route.fetch(timeout=5000)
            snap_body = snap.body()
            snap_val = json.loads(snap_body.decode()).get("value")
            check(label + " stale load snapshot captured value %d" % seed, snap_val == seed,
                  "snapshot=%r" % (snap_val,))
            reqs2.clear()
            t0 = time.monotonic()
            try:
                with page2.expect_response(
                    lambda r: r.request.method == "POST" and urlparse(r.url).path == "/counter/increment",
                    timeout=3000,
                ) as ri2:
                    for _ in range(clicks):
                        btn2.click(timeout=4000)
                first_resp = ri2.value
                first_val = first_resp.json().get("value")
            except Exception as e:
                check(label + " click starts POST without waiting for pending load GET", False, repr(e))
                route.continue_()
                ctx2.close()
                return
            elapsed_click = time.monotonic() - t0
            check(label + " click starts POST while load GET still pending (fast)",
                  elapsed_click < 2.0, "elapsed=%.3fs first_returned=%r" % (elapsed_click, first_val))
            okd, lastd = wait_value(page2, expected, 8.0)
            check(label + " display reaches %d" % expected, okd, "observed=%r" % (lastd,))
            srv = server_read()
            check(label + " server state is %d" % expected, srv == expected, "server=%r" % (srv,))
            # Now release the delayed stale load GET response.
            route.fulfill(status=snap.status, headers={"Content-Type": "application/json"}, body=snap_body)
            page2.wait_for_timeout(600)
            final_disp = display(page2)
            check(label + " stale load GET %r does not overwrite displayed %d" % (snap_val, expected),
                  final_disp == str(expected), "display=%r" % (final_disp,))
            check(label + " server still %d after stale load released" % expected,
                  server_read() == expected, "server=%r" % (server_read(),))
            posts2 = [r for r in reqs2 if r["method"] == "POST" and r["path"] == "/counter/increment"]
            check(label + " exactly %d POST /counter/increment for %d click(s)" % (clicks, clicks),
                  len(posts2) == clicks, "post_count=%d requests=%r" % (len(posts2), reqs2))
            check(label + " no external requests", len(external2) == 0, "external=%r" % (external2,))
            ctx2.close()

        run_delayed("scenario2 delayed-load one click", 7, 1, 8)
        run_delayed("scenario3 delayed-load two clicks", 30, 2, 32)

        report = {"base_url": base, "passed": sum(1 for c in checks if c["passed"]),
                  "total": len(checks), "ok": all(c["passed"] for c in checks),
                  "checks": checks}
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        print("SUMMARY %d/%d passed -> %s" % (report["passed"], report["total"], args.report))
        browser.close()
        return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
