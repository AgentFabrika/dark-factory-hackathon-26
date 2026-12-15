#!/usr/bin/env python3
"""Independent black-box browser probe for toy stage-2 counter UI.

Run with the kickoff venv Python (has Playwright + cached Chromium):
  /home/lab/rehearsal3/starfield-buildathon-2026/.venv/bin/python probe_ui.py \
      --base-url http://127.0.0.1:8080 --report report.json

Derived only from the stage-2 brief. Does not read product source.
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
    t0 = time.monotonic()
    try:
        conn.request(method, path, body=data, headers=headers)
        r = conn.getresponse()
        raw = r.read()
        el = time.monotonic() - t0
        return r.status, {k.lower(): v for k, v in r.getheaders()}, raw, el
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
        st, hd, raw, el = api_request(base, "POST", "/_test/reset", {"value": v})
        return st == 204 and raw == b""

    def server_read():
        st, hd, raw, el = api_request(base, "GET", "/counter")
        if st != 200:
            raise RuntimeError("GET /counter status %s body %r" % (st, raw[:100]))
        d = json.loads(raw.decode())
        if not isinstance(d, dict) or set(d) != {"value"} or type(d["value"]) is not int:
            raise RuntimeError("GET /counter bad body %r" % (raw[:100],))
        return d["value"]

    def server_increment():
        st, hd, raw, el = api_request(base, "POST", "/counter/increment", b"")
        if st != 200:
            raise RuntimeError("POST /counter/increment status %s body %r" % (st, raw[:100]))
        d = json.loads(raw.decode())
        return d["value"]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
        context = browser.new_context()
        requests = []
        external = []
        failed = []

        def route_handler(route, request):
            u = urlparse(request.url)
            if u.scheme in ("http", "https") and u.netloc != base_netloc:
                route.abort()
            else:
                route.continue_()

        context.route("**/*", route_handler)
        page = context.new_page()

        def on_request(req):
            u = urlparse(req.url)
            rec = {"method": req.method, "url": req.url, "path": u.path, "netloc": u.netloc,
                   "resource_type": req.resource_type}
            requests.append(rec)
            if u.scheme in ("http", "https") and u.netloc != base_netloc:
                external.append(rec)

        page.on("request", on_request)
        page.on("requestfailed", lambda req: failed.append({"url": req.url, "failure": req.failure}))

        VAL = page.locator('[data-testid="counter-value"]')
        BTN = page.locator('[data-testid="increment-button"]')

        def display_text():
            try:
                return VAL.inner_text(timeout=500).strip()
            except Exception as e:
                return "<error:%r>" % (e,)

        def wait_display(expected, timeout=6.0):
            deadline = time.monotonic() + timeout
            last = None
            while time.monotonic() < deadline:
                last = display_text()
                if last == str(expected):
                    return True, last
                time.sleep(0.05)
            return False, last

        def check_elements(label):
            cv_count = VAL.count()
            btn_count = BTN.count()
            check(label + ": exactly one counter-value element", cv_count == 1, "count=%d" % cv_count)
            check(label + ": exactly one increment-button element", btn_count == 1, "count=%d" % btn_count)
            if cv_count == 1:
                try:
                    vis = VAL.is_visible()
                except Exception:
                    vis = False
                check(label + ": counter-value is visible", vis)
            if btn_count == 1:
                try:
                    vis = BTN.is_visible()
                    tag = BTN.evaluate("el => el.tagName")
                    role = BTN.get_attribute("role") or ""
                    typ = (BTN.get_attribute("type") or "").lower()
                    enabled = BTN.is_enabled()
                except Exception as e:
                    vis, tag, role, typ, enabled = False, "<err>", "", "", False
                button_like = (tag or "").lower() == "button" or role.lower() == "button" or \
                              ((tag or "").lower() == "input" and typ in ("button", "submit"))
                check(label + ": increment-button is a visible button", vis and button_like,
                      "tag=%s role=%r type=%r visible=%s" % (tag, role, typ, vis))
                check(label + ": increment-button is enabled", enabled)

        def check_display(label, expected):
            ok, last = wait_display(expected)
            detail = "" if ok else "expected=%r observed=%r" % (str(expected), last)
            check(label + ": counter-value visible text is only %r" % str(expected), ok, detail)
            if ok:
                raw = VAL.text_content() or ""
                stripped = raw.strip()
                only_digits = bool(re.fullmatch(r"[0-9]+", last or "")) and int(last) == expected
                check(label + ": counter-value text is only integer digits",
                      only_digits and stripped == str(expected),
                      "inner_text=%r text_content=%r" % (last, raw))
            return ok

        def clear_reqs():
            requests.clear()
            external.clear()

        def path_requests(method, path):
            return [r for r in requests if r["method"] == method and r["path"] == path]

        def click_once(label, expected_server_after):
            pre = server_read()
            clear_reqs()
            try:
                with page.expect_response(
                    lambda r: r.request.method == "POST" and urlparse(r.url).path == "/counter/increment",
                    timeout=6000,
                ) as ri:
                    BTN.click(timeout=5000)
                resp = ri.value
            except Exception as e:
                check(label + ": click triggers POST /counter/increment response", False, repr(e))
                return None
            time.sleep(0.35)
            posts = path_requests("POST", "/counter/increment")
            check(label + ": click makes exactly one POST /counter/increment", len(posts) == 1,
                  "post_count=%d requests=%r" % (len(posts), requests))
            try:
                rjson = resp.json()
            except Exception as e:
                rjson = {"<parse_error>": repr(e)}
            returned = rjson.get("value") if isinstance(rjson, dict) else None
            check(label + ": response 200 JSON int value = pre+1",
                  resp.status == 200 and type(returned) is int and returned == pre + 1,
                  "status=%s body=%r pre=%r expected=%r" % (resp.status, rjson, pre, expected_server_after))
            if returned != expected_server_after:
                check(label + ": server returned expected %r" % expected_server_after, False,
                      "returned=%r" % (returned,))
            time.sleep(0.1)
            actual_server = server_read()
            check(label + ": server state is %r after click" % expected_server_after,
                  actual_server == expected_server_after, "server=%r" % (actual_server,))
            okd, last = wait_display(returned)
            check(label + ": UI displays returned value %r (not stale loaded+1)" % (returned,), okd,
                  "observed=%r" % (last,))
            if okd:
                raw = VAL.text_content() or ""
                check(label + ": counter-value text is only digits %r" % str(returned),
                      re.fullmatch(r"[0-9]+", last or "") is not None and raw.strip() == str(returned),
                      "inner_text=%r text_content=%r" % (last, raw))
            return returned

        # --- Scenario A: fresh load seeded 7, elements, GET /counter on load ---
        check("seed reset 7", server_reset(7))
        clear_reqs()
        try:
            resp = page.goto(base + "/", wait_until="load", timeout=15000)
        except Exception as e:
            resp = None
            check("GET / loads page", False, repr(e))
        if resp is not None:
            ct = resp.headers.get("content-type", "").split(";")[0].strip().lower()
            check("GET / returns 200 HTML", resp.status == 200 and ct == "text/html",
                  "status=%s content-type=%r" % (resp.status, resp.headers.get("content-type")))
        check_elements("initial page")
        check_display("initial page seeded 7", 7)
        gets = path_requests("GET", "/counter")
        check("page load reads GET /counter", len(gets) >= 1, "requests=%r" % (requests,))
        check("no external/CDN requests during initial load", len(external) == 0, "external=%r" % (external,))

        # --- Scenario B: two successive clicks 7 -> 8 -> 9 ---
        r1 = click_once("click 1 from 7", 8)
        r2 = click_once("click 2 from 8", 9)
        check("two successive increments display 9 and server reads 9",
              r1 == 8 and r2 == 9 and server_read() == 9 and display_text() == "9",
              "r1=%r r2=%r server=%r display=%r" % (r1, r2, server_read(), display_text()))

        # --- Scenario C: another client increments/resets; reload shows current ---
        inc = server_increment()
        check("external client increment from 9 -> 10", inc == 10, "returned=%r" % (inc,))
        clear_reqs()
        page.reload(wait_until="load", timeout=15000)
        check_display("reload after another client increment", 10)
        check("reload reads GET /counter", len(path_requests("GET", "/counter")) >= 1,
              "requests=%r" % (requests,))
        check("no external/CDN requests during reload", len(external) == 0, "external=%r" % (external,))

        check("external reset 123456", server_reset(123456))
        clear_reqs()
        page.reload(wait_until="load", timeout=15000)
        check_display("reload after external reset 123456", 123456)

        # --- Scenario D: boundary 0 and 1,000,000 ---
        check("external reset 0", server_reset(0))
        page.reload(wait_until="load", timeout=15000)
        check_display("reload after reset 0", 0)
        click_once("click from 0", 1)

        check("external reset 1000000", server_reset(1000000))
        page.reload(wait_until="load", timeout=15000)
        check_display("reload after reset 1000000", 1000000)
        click_once("click from 1000000", 1000001)
        click_once("second click from 1000001", 1000002)

        # --- Scenario E: click after server changed externally without reload ---
        check("external reset 7 before stale click", server_reset(7))
        page.reload(wait_until="load", timeout=15000)
        check_display("load 7 before stale click", 7)
        ext = server_increment()
        check("external increment to 8 while page loaded", ext == 8, "returned=%r" % (ext,))
        click_once("click after external change 7->8", 9)

        check("external reset 50 before click", server_reset(50))
        click_once("click while page had old 9, server 50", 51)

        # --- Scenario F: two pages share server across reloads ---
        check("external reset 7 before two pages", server_reset(7))
        page.reload(wait_until="load", timeout=15000)
        check_display("page1 load 7", 7)
        page2 = context.new_page()
        page2_requests = []
        page2.on("request", lambda req: page2_requests.append({"method": req.method, "url": req.url}))
        page2.goto(base + "/", wait_until="load", timeout=15000)
        # wait page2 display 7
        deadline = time.monotonic() + 6
        p2txt = None
        while time.monotonic() < deadline:
            try:
                p2txt = page2.locator('[data-testid="counter-value"]').inner_text(timeout=500).strip()
            except Exception:
                p2txt = None
            if p2txt == "7":
                break
            time.sleep(0.05)
        check("page2 loads shared server value 7", p2txt == "7", "observed=%r" % (p2txt,))
        # page1 click 7 -> 8
        with page.expect_response(
            lambda r: r.request.method == "POST" and urlparse(r.url).path == "/counter/increment",
            timeout=6000,
        ) as ri:
            BTN.click(timeout=5000)
        check("page1 click from 7 -> 8", ri.value.status == 200, "status=%s" % ri.value.status)
        ok1, last1 = wait_display(8)
        check("page1 displays 8 after its click", ok1, "observed=%r" % (last1,))
        page2.reload(wait_until="load", timeout=15000)
        deadline = time.monotonic() + 6
        p2txt = None
        while time.monotonic() < deadline:
            try:
                p2txt = page2.locator('[data-testid="counter-value"]').inner_text(timeout=500).strip()
            except Exception:
                p2txt = None
            if p2txt == "8":
                break
            time.sleep(0.05)
        check("page2 reload shows another client's increment 8", p2txt == "8", "observed=%r" % (p2txt,))
        # page2 click 8 -> 9
        p2btn = page2.locator('[data-testid="increment-button"]')
        with page2.expect_response(
            lambda r: r.request.method == "POST" and urlparse(r.url).path == "/counter/increment",
            timeout=6000,
        ) as ri2:
            p2btn.click(timeout=5000)
        check("page2 click from 8 -> 9", ri2.value.status == 200, "status=%s" % ri2.value.status)
        time.sleep(0.2)
        page.reload(wait_until="load", timeout=15000)
        check_display("page1 reload shows page2 increment 9", 9)
        check("shared server reads 9 after two pages", server_read() == 9, "server=%r" % (server_read(),))
        page2.close()

        # --- Scenario G: no external/CDN requests over whole run ---
        check("no external/CDN requests during entire UI run", len(external) == 0, "external=%r" % (external,))

        report = {"base_url": base, "passed": sum(1 for c in checks if c["passed"]),
                  "total": len(checks), "ok": all(c["passed"] for c in checks),
                  "checks": checks, "external_requests": external, "failed_requests": failed,
                  "total_requests": len(requests)}
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        print("SUMMARY %d/%d passed -> %s" % (report["passed"], report["total"], args.report))
        browser.close()
        return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
