#!/usr/bin/env python3
"""Independent browser check that a fresh/inspected server page shows expected initial value."""
import argparse
import http.client
import json
import re
import sys
import time
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright


def get_json(base, path):
    u = urlparse(base)
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=10)
    try:
        conn.request("GET", path)
        r = conn.getresponse()
        raw = r.read()
        return r.status, json.loads(raw.decode())
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--expected", type=int, default=0)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()
    base = args.base_url.rstrip("/")
    base_netloc = urlparse(base).netloc
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "passed": bool(ok), "detail": str(detail)})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if detail and not ok else ""))

    st, doc = get_json(base, "/counter")
    check("GET /counter 200 integer %d" % args.expected,
          st == 200 and isinstance(doc, dict) and set(doc) == {"value"} and doc["value"] == args.expected,
          "status=%s body=%r" % (st, doc))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = browser.new_context()
        page = ctx.new_page()
        reqs = []
        external = []
        failed = []

        def handler(route, request):
            u = urlparse(request.url)
            if u.scheme in ("http", "https") and u.netloc != base_netloc:
                external.append(request.url)
                route.abort()
            else:
                route.continue_()

        ctx.route("**/*", handler)
        page.on("request", lambda r: reqs.append(
            {"method": r.method, "url": r.url, "path": urlparse(r.url).path}))
        page.on("requestfailed", lambda r: failed.append({"url": r.url, "failure": r.failure}))
        resp = page.goto(base + "/", wait_until="load", timeout=15000)
        check("GET / 200 HTML", resp is not None and resp.status == 200 and
              resp.headers.get("content-type", "").split(";")[0].strip().lower() == "text/html",
              "status=%s ct=%r" % (resp.status if resp else None,
                                   resp.headers.get("content-type") if resp else None))
        loc = page.locator('[data-testid="counter-value"]')
        deadline = time.monotonic() + 6
        last = None
        while time.monotonic() < deadline:
            try:
                last = loc.inner_text(timeout=500).strip()
            except Exception:
                last = None
            if last == str(args.expected):
                break
            time.sleep(0.05)
        check("page displays %d" % args.expected, last == str(args.expected), "observed=%r" % (last,))
        check("counter-value inner text is only digits %d" % args.expected,
              last == str(args.expected) and re.fullmatch(r"[0-9]+", last or "") is not None,
              "observed=%r" % (last,))
        check("exactly one counter-value element", loc.count() == 1, "count=%d" % loc.count())
        btn = page.locator('[data-testid="increment-button"]')
        check("exactly one increment-button element", btn.count() == 1, "count=%d" % btn.count())
        page.wait_for_timeout(300)
        gets = [r for r in reqs if r["method"] == "GET" and r["path"] == "/counter"]
        check("page load performed GET /counter", len(gets) >= 1, "requests=%r" % (reqs,))
        check("no external requests", len(external) == 0, "external=%r" % (external,))
        check("no failed requests", len(failed) == 0, "failed=%r" % (failed,))
        report = {"base_url": base, "expected": args.expected,
                  "passed": sum(1 for c in checks if c["passed"]), "total": len(checks),
                  "ok": all(c["passed"] for c in checks), "checks": checks,
                  "requests": reqs, "external_requests": external}
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        print("SUMMARY %d/%d passed -> %s" % (report["passed"], report["total"], args.report))
        browser.close()
        return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
