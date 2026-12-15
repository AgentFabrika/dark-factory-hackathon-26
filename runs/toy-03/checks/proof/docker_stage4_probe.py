#!/usr/bin/env python3
"""Independent Docker + browser acceptance driver for toy stage 4.

Verifies packaging/RUN.md, constrained 2 CPU / 3 GiB runtime, default/custom PORT,
fresh/restart page state 0, offline (--network none) serving, stages 1-3 regression,
by-semantics, 20-client count bursts, 20-client amount bursts, and latency sampling.
Does not modify the product repo.
"""
import argparse
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE_UI = os.path.join(HERE, "probe_ui.py")
PROBE_EXTRA = os.path.join(HERE, "probe_stage2_extra.py")
PROBE_FRESH = os.path.join(HERE, "probe_fresh_page.py")
PROBE_SERVICE = os.path.join(HERE, "probe_service.py")
PROBE_RACE = os.path.join(HERE, "reset_race_probe.py")
PROBE_BURST = os.path.join(HERE, "probe_burst.py")
PROBE_BY = os.path.join(HERE, "probe_by.py")
PROBE_TIMING = os.path.join(HERE, "probe_timing.py")


def run(cmd, logpath, timeout=300, check=True, cwd=None):
    with open(logpath, "ab") as lf:
        lf.write(("\n$ " + " ".join(cmd) + "\n").encode())
        lf.flush()
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=timeout, cwd=cwd)
        lf.write(p.stdout)
        lf.flush()
    if check and p.returncode != 0:
        raise RuntimeError("command failed rc=%d: %s (log %s)" % (p.returncode, " ".join(cmd), logpath))
    return p


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def wait_health(base, timeout=60.0):
    t0 = time.monotonic()
    last = None
    while time.monotonic() - t0 < timeout:
        try:
            with urllib.request.urlopen(base + "/health", timeout=2) as r:
                body = r.read()
                if r.status == 200 and json.loads(body.decode()) == {"status": "ok"}:
                    return time.monotonic() - t0
                last = "status=%s body=%r" % (r.status, body[:100])
        except Exception as e:
            last = repr(e)
        time.sleep(0.2)
    raise RuntimeError("service not healthy within %.0fs: %s" % (timeout, last))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clone", required=True)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--outdir", required=True)
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)
    log = os.path.join(args.outdir, "driver.log")
    if os.path.exists(log):
        os.remove(log)
    results = {"sha": args.sha, "clone": args.clone, "checks": [], "reports": {}}

    def record(name, ok, detail=""):
        results["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if detail else ""))

    def cleanup(name):
        try:
            run(["docker", "rm", "-f", name], log, timeout=30, check=False)
        except Exception:
            pass

    tag = "r3proof-stage4-" + args.sha[:12].lower()

    def start_container(name, container_port, host_port=None, env_port=None, constrained=True):
        hp = host_port if host_port is not None else free_port()
        cmd = ["docker", "run", "-d", "--name", name]
        if constrained:
            cmd += ["--cpus", "2", "--memory", "3g"]
        cmd += ["-p", "127.0.0.1:%d:%d" % (hp, container_port)]
        if env_port is not None:
            cmd += ["-e", "PORT=%d" % env_port]
        cmd += [tag]
        run(cmd, log, timeout=60)
        return "http://127.0.0.1:%d" % hp

    def run_probe(script, extra, report_name, timeout=300):
        report = os.path.join(args.outdir, report_name)
        plog = report[:-5] + ".log"
        p = run([sys.executable, script] + extra + ["--report", report],
                plog, timeout=timeout, check=False)
        results["reports"][report_name] = report
        return p.returncode == 0, p.returncode, report

    planted = set()

    try:
        # ---------- 1. RUN.md exact build and start command ----------
        stage_dir = os.path.join(args.clone, "stage-4")
        existing = subprocess.run(["docker", "ps", "-q", "--filter", "ancestor=toy-counter-stage4"],
                                  capture_output=True, text=True, timeout=30).stdout.split()
        if existing:
            record("RUN.md check skipped because a toy-counter-stage4 container is already running",
                   False, "existing=%r" % existing)
        else:
            runmd_log = os.path.join(args.outdir, "runmd.log")
            if os.path.exists(runmd_log):
                os.remove(runmd_log)
            try:
                run(["docker", "build", "-t", "toy-counter-stage4", "stage-4"],
                    runmd_log, timeout=600, cwd=args.clone)
                record("RUN.md build command succeeds verbatim from clone root", True)
                before = set(subprocess.run(
                    ["docker", "ps", "-aq", "--filter", "ancestor=toy-counter-stage4"],
                    capture_output=True, text=True, timeout=30).stdout.split())
                lf = open(runmd_log, "ab")
                lf.write(b"\n$ docker run --rm -e PORT=8080 -p 8080:8080 toy-counter-stage4\n")
                lf.flush()
                proc = subprocess.Popen(
                    ["docker", "run", "--rm", "-e", "PORT=8080", "-p", "8080:8080",
                     "toy-counter-stage4"],
                    stdout=lf, stderr=subprocess.STDOUT, cwd=args.clone)
                try:
                    t = wait_health("http://127.0.0.1:8080", 60.0)
                    record("RUN.md start command healthy on 8080 within 60s", t <= 60.0,
                           "health_seconds=%.3f" % t)
                    results["runmd_health_seconds"] = t
                    ok, rc, rep = run_probe(PROBE_FRESH, ["--base-url", "http://127.0.0.1:8080",
                                                          "--expected", "0"],
                                            "runmd-fresh-page.json")
                    record("RUN.md container page shows 0 on fresh start", ok,
                           "rc=%d report=%s" % (rc, rep))
                finally:
                    after = set(subprocess.run(
                        ["docker", "ps", "-aq", "--filter", "ancestor=toy-counter-stage4"],
                        capture_output=True, text=True, timeout=30).stdout.split())
                    for cid in sorted(after - before):
                        run(["docker", "rm", "-f", cid], runmd_log, timeout=30, check=False)
                    proc.terminate()
                    try:
                        proc.wait(timeout=15)
                    except Exception:
                        proc.kill()
                    lf.close()
            except Exception as e:
                record("RUN.md build/start check", False, str(e))

        # ---------- 2. build our own tag and constrained default-PORT runtime ----------
        try:
            run(["docker", "build", "-t", tag, stage_dir], log, timeout=600)
            record("docker build from fresh clone stage-4 succeeds", True)
        except Exception as e:
            record("docker build from fresh clone stage-4 succeeds", False, str(e))
            raise
        planted.add(tag)

        name = "r3proof-s4-default-" + args.sha[:8]
        cleanup(name)
        try:
            base = start_container(name, 8080, host_port=None, env_port=None, constrained=True)
            insp = json.loads(subprocess.run(["docker", "inspect", name], capture_output=True,
                                             text=True, timeout=30).stdout)[0]
            hc = insp["HostConfig"]
            ok_cpu = hc.get("NanoCpus") == 2_000_000_000
            ok_mem = hc.get("Memory") == 3_221_225_472
            record("constrained container has 2 CPU / 3 GiB limits", ok_cpu and ok_mem,
                   "NanoCpus=%r Memory=%r" % (hc.get("NanoCpus"), hc.get("Memory")))
            t = wait_health(base, 60.0)
            record("fresh constrained container healthy on default 8080 within 60s", t <= 60.0,
                   "health_seconds=%.3f" % t)
            results["health_seconds_default"] = t
            run(["docker", "logs", name], os.path.join(args.outdir, "container-default.log"),
                timeout=30, check=False)

            ok, rc, rep = run_probe(PROBE_FRESH, ["--base-url", base, "--expected", "0"],
                                    "fresh-page.json")
            record("fresh container page displays 0", ok, "rc=%d report=%s" % (rc, rep))

            ok, rc, rep = run_probe(PROBE_UI, ["--base-url", base], "probe-ui.json")
            record("independent stage-2 browser UI probe", ok, "rc=%d report=%s" % (rc, rep))

            ok, rc, rep = run_probe(PROBE_EXTRA, ["--base-url", base], "probe-extra.json")
            record("independent rapid-click and delayed-load browser probe", ok,
                   "rc=%d report=%s" % (rc, rep))

            reset_req = urllib.request.Request(
                base + "/_test/reset", data=b'{"value":0}',
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(reset_req, timeout=5) as r:
                reset_ok = r.status == 204 and r.read() == b""
            record("reset counter to 0 before stage-1 API probe", reset_ok)

            ok, rc, rep = run_probe(PROBE_SERVICE, ["--base-url", base], "probe-service.json")
            record("independent stage-1 API/regression probe", ok, "rc=%d report=%s" % (rc, rep))

            ok, rc, rep = run_probe(PROBE_RACE, ["--base-url", base], "reset-race.json", timeout=300)
            record("independent concurrent reset-vs-increment linearizability probe", ok,
                   "rc=%d report=%s" % (rc, rep))

            ok, rc, rep = run_probe(PROBE_BY, ["--base-url", base], "probe-by.json")
            record("independent by-semantics probe", ok, "rc=%d report=%s" % (rc, rep))

            ok, rc, rep = run_probe(PROBE_BURST,
                                    ["--base-url", base, "--clients", "20",
                                     "--seeds", "0,7,123456,1000000",
                                     "--modes", "reset,back-to-back", "--bursts", "3"],
                                    "probe-burst-count.json", timeout=300)
            record("independent stage-3 20-client count burst probe", ok,
                   "rc=%d report=%s" % (rc, rep))

            amounts = ",".join(str(x) for x in range(1, 21))
            ok, rc, rep = run_probe(PROBE_BURST,
                                    ["--base-url", base, "--clients", "20",
                                     "--seeds", "0,7,123456,1000000",
                                     "--modes", "reset,back-to-back", "--bursts", "3",
                                     "--amounts", amounts],
                                    "probe-burst-amounts.json", timeout=300)
            record("independent stage-4 20-client distinct-amount burst probe", ok,
                   "rc=%d report=%s" % (rc, rep))

            ok, rc, rep = run_probe(PROBE_TIMING, ["--base-url", base], "timing.json", timeout=300)
            record("independent latency sampling", ok, "rc=%d report=%s" % (rc, rep))

            with urllib.request.urlopen(base + "/", timeout=10) as r:
                html = r.read().decode("utf-8")
                ctype = r.headers.get("Content-Type")
                status = r.status
            ext_refs = re.findall(r'(?:src|href)\s*=\s*["\'](?:https?:)?//[^"\']*', html)
            html_checks = {
                "status": status,
                "content_type": ctype,
                "external_refs": ext_refs,
                "script_src_tags": len(re.findall(r"<script[^>]*\bsrc\s*=", html, re.I)),
                "counter_value_testids": len(re.findall(
                    r'<[^>]*\bdata-testid="counter-value"', html)),
                "increment_button_testids": len(re.findall(
                    r'<[^>]*\bdata-testid="increment-button"', html)),
                "has_link_rel_icon_data_uri": ('rel="icon" href="data:,"' in html),
            }
            with open(os.path.join(args.outdir, "html-check.json"), "w") as f:
                json.dump(html_checks, f, indent=2)
            record("GET / 200 text/html with one exact testid each and no external refs",
                   status == 200 and ctype and "text/html" in ctype.lower() and
                   len(ext_refs) == 0 and html_checks["script_src_tags"] == 0 and
                   html_checks["counter_value_testids"] == 1 and
                   html_checks["increment_button_testids"] == 1,
                   json.dumps(html_checks))
        except Exception as e:
            record("constrained default-port runtime checks", False, str(e))
        finally:
            cleanup(name)

        # ---------- 3. restart/fresh container page shows 0 ----------
        name = "r3proof-s4-restart-" + args.sha[:8]
        cleanup(name)
        try:
            base = start_container(name, 8080, host_port=None, env_port=None, constrained=True)
            wait_health(base, 60.0)
            req = urllib.request.Request(base + "/_test/reset", data=b'{"value":999}',
                                         headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=5) as r:
                _ = r.read()
            run(["docker", "rm", "-f", name], log, timeout=30, check=False)
            base = start_container(name, 8080, host_port=None, env_port=None, constrained=True)
            t = wait_health(base, 60.0)
            ok, rc, rep = run_probe(PROBE_FRESH, ["--base-url", base, "--expected", "0"],
                                    "restart-fresh-page.json")
            record("fresh container after prior seeded state shows page 0", ok,
                   "rc=%d health=%.3fs report=%s" % (rc, t, rep))
        except Exception as e:
            record("restart fresh container page shows 0", False, str(e))
        finally:
            cleanup(name)

        # ---------- 4. PORT override 28123 ----------
        name = "r3proof-s4-port-" + args.sha[:8]
        cleanup(name)
        try:
            base = start_container(name, 28123, host_port=None, env_port=28123, constrained=True)
            t = wait_health(base, 60.0)
            with urllib.request.urlopen(base + "/counter", timeout=5) as r:
                start = json.loads(r.read().decode())
            ok, rc, rep = run_probe(PROBE_FRESH, ["--base-url", base, "--expected", "0"],
                                    "port-override-page.json")
            req = urllib.request.Request(base + "/counter/increment", data=b"", method="POST")
            with urllib.request.urlopen(req, timeout=5) as r:
                inc = json.loads(r.read().decode())
            record("PORT=28123 override honored with counter 0 and increment 1 and page 0",
                   start == {"value": 0} and inc == {"value": 1} and ok,
                   "start=%r inc=%r page_ok=%s health=%.3fs" % (start, inc, ok, t))
        except Exception as e:
            record("PORT override 28123", False, str(e))
        finally:
            cleanup(name)

        # ---------- 5. offline container (--network none) ----------
        name = "r3proof-s4-offline-" + args.sha[:8]
        cleanup(name)
        try:
            run(["docker", "run", "-d", "--name", name, "--cpus", "2", "--memory", "3g",
                 "--network", "none", tag], log, timeout=60)
            t0 = time.monotonic()
            healthy = False
            while time.monotonic() - t0 < 60:
                p = subprocess.run(
                    ["docker", "exec", name, "python3", "-c",
                     "import urllib.request;"
                     "print(urllib.request.urlopen('http://127.0.0.1:8080/health',timeout=2).read().decode())"],
                    capture_output=True, text=True, timeout=10)
                if p.returncode == 0 and '"status":"ok"' in p.stdout.replace(" ", ""):
                    healthy = True
                    break
                time.sleep(0.2)
            t_off = time.monotonic() - t0
            record("offline --network none container healthy on loopback within 60s", healthy,
                   "health_seconds=%.3f" % t_off)
            offline_script = r'''
import http.client, json, re, sys
def req(method, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", 8080, timeout=5)
    headers = {}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    c.request(method, path, body=data, headers=headers)
    r = c.getresponse()
    raw = r.read()
    out = (r.status, {k.lower(): v for k, v in r.getheaders()}, raw)
    c.close()
    return out
checks = []
def check(name, ok, detail=""):
    checks.append({"name": name, "passed": bool(ok), "detail": str(detail)})
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if detail and not ok else ""))
st, h, raw = req("GET", "/health")
check("offline health", st == 200 and json.loads(raw) == {"status": "ok"}, "status=%s body=%r" % (st, raw[:80]))
st, h, raw = req("GET", "/")
html = raw.decode()
check("offline GET / 200 html", st == 200 and "text/html" in h.get("content-type", ""), "status=%s ct=%r" % (st, h.get("content-type")))
check("offline page exact testids", len(re.findall(r'<[^>]*\bdata-testid="counter-value"', html)) == 1 and len(re.findall(r'<[^>]*\bdata-testid="increment-button"', html)) == 1)
check("offline page has no external refs", re.search(r'(?:src|href)\s*=\s*["\'](?:https?:)?//', html) is None and "<script src" not in html)
st, h, raw = req("GET", "/counter")
check("offline counter 0", st == 200 and json.loads(raw) == {"value": 0}, "status=%s body=%r" % (st, raw[:80]))
st, h, raw = req("POST", "/counter/increment")
check("offline increment 1", st == 200 and json.loads(raw) == {"value": 1}, "status=%s body=%r" % (st, raw[:80]))
st, h, raw = req("POST", "/counter/increment", {"by": 5})
check("offline increment by 5 -> 6", st == 200 and json.loads(raw) == {"value": 6}, "status=%s body=%r" % (st, raw[:80]))
st, h, raw = req("POST", "/_test/reset", {"value": 7})
check("offline reset 7 -> 204 empty", st == 204 and raw == b"", "status=%s body=%r" % (st, raw[:80]))
st, h, raw = req("GET", "/counter")
check("offline read 7", st == 200 and json.loads(raw) == {"value": 7}, "status=%s body=%r" % (st, raw[:80]))
st, h, raw = req("GET", "/")
check("offline page renders current server value 7", re.search(r'data-testid="counter-value">7<', raw.decode()) is not None)
print("SUMMARY %d/%d" % (sum(1 for c in checks if c["passed"]), len(checks)))
sys.exit(0 if all(c["passed"] for c in checks) else 1)
'''
            p = subprocess.run(["docker", "exec", "-i", name, "python3", "-"],
                               input=offline_script.encode(), capture_output=True, timeout=90)
            with open(os.path.join(args.outdir, "offline-network-none.log"), "wb") as f:
                f.write(p.stdout + p.stderr)
            record("offline --network none serving and page checks", p.returncode == 0,
                   "rc=%d log=%s" % (p.returncode, os.path.join(args.outdir, "offline-network-none.log")))
        except Exception as e:
            record("offline --network none serving checks", False, str(e))
        finally:
            cleanup(name)

    finally:
        for name in ["r3proof-s4-default-" + args.sha[:8],
                     "r3proof-s4-restart-" + args.sha[:8],
                     "r3proof-s4-port-" + args.sha[:8],
                     "r3proof-s4-offline-" + args.sha[:8]]:
            cleanup(name)
        if planted:
            try:
                run(["docker", "rmi", "-f", tag], log, timeout=60, check=False)
            except Exception:
                pass

    passed = sum(1 for c in results["checks"] if c["ok"])
    total = len(results["checks"])
    results["passed"] = passed
    results["total"] = total
    results["ok"] = passed == total
    with open(os.path.join(args.outdir, "driver.json"), "w") as f:
        json.dump(results, f, indent=2)
    print("DRIVER SUMMARY %d/%d" % (passed, total))
    return 0 if results["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
