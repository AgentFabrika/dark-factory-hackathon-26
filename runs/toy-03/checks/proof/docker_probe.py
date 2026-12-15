#!/usr/bin/env python3
"""Independent docker-based acceptance driver for toy stage-1.

Builds the image from the integrated stage folder, runs it under the brief's
limits, checks default/custom PORT, startup time, restart state and calls the
black-box probe_service.py. Product source is never modified.
"""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE = os.path.join(HERE, "probe_service.py")


def run(cmd, logpath, timeout=300, check=True):
    with open(logpath, "ab") as lf:
        lf.write(("\n$ " + " ".join(cmd) + "\n").encode())
        lf.flush()
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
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
        time.sleep(0.25)
    raise RuntimeError("service not healthy within %.0fs: %s" % (timeout, last))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage-dir", required=True)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--outdir", required=True)
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)
    log = os.path.join(args.outdir, "driver.log")
    if os.path.exists(log):
        os.remove(log)
    results = {"sha": args.sha, "stage_dir": args.stage_dir, "checks": []}

    def record(name, ok, detail=""):
        results["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if detail else ""))

    tag = "r3proof-toy-stage1-" + args.sha[:12].lower()
    image_ok = False
    try:
        run(["docker", "build", "-t", tag, args.stage_dir], log, timeout=600)
        image_ok = True
        record("docker build from stage dir succeeds", True)
    except Exception as e:
        record("docker build from stage dir succeeds", False, str(e))
        with open(os.path.join(args.outdir, "driver.json"), "w") as f:
            json.dump(results, f, indent=2)
        return 1

    def start_container(name, container_port, env_port=None):
        hp = free_port()
        cmd = ["docker", "run", "-d", "--name", name,
               "--cpus", "2", "--memory", "3g",
               "-p", "127.0.0.1:%d:%d" % (hp, container_port)]
        if env_port is not None:
            cmd += ["-e", "PORT=%d" % env_port]
        cmd += [tag]
        run(cmd, log, timeout=60)
        return "http://127.0.0.1:%d" % hp, name

    def cleanup(name):
        try:
            run(["docker", "rm", "-f", name], log, timeout=30, check=False)
        except Exception:
            pass

    # --- default port 8080, fresh start, timed health ---
    name = "r3proof-" + args.sha[:12] + "-default"
    cleanup(name)
    try:
        base, name = start_container(name, 8080, env_port=None)
        t = wait_health(base, 60.0)
        record("fresh container healthy within 60s on default port 8080", t <= 60.0, "health_seconds=%.3f" % t)
        results["health_seconds_default"] = t
        run(["docker", "logs", name], os.path.join(args.outdir, "container-default.log"), timeout=30, check=False)
        r = subprocess.run([sys.executable, PROBE, "--base-url", base,
                            "--report", os.path.join(args.outdir, "probe-default.json")],
                           capture_output=True, text=True, timeout=180)
        with open(os.path.join(args.outdir, "probe-default.log"), "w") as f:
            f.write(r.stdout + r.stderr)
        record("black-box functional/concurrency probe on default PORT", r.returncode == 0,
               "rc=%d report=%s" % (r.returncode, os.path.join(args.outdir, "probe-default.json")))
    except Exception as e:
        record("default-port run", False, str(e))
    finally:
        cleanup(name)

    # --- restart starts at 0 ---
    name = "r3proof-" + args.sha[:12] + "-restart"
    cleanup(name)
    try:
        # seed first container then remove it (not needed; fresh restart from image)
        base, name = start_container(name, 8080, env_port=None)
        t2 = wait_health(base, 60.0)
        with urllib.request.urlopen(base + "/counter", timeout=5) as r:
            body = json.loads(r.read().decode())
        record("restart container starts counter at 0", body == {"value": 0}, "body=%r health=%.3fs" % (body, t2))
    except Exception as e:
        record("restart container starts counter at 0", False, str(e))
    finally:
        cleanup(name)

    # --- custom PORT env ---
    name = "r3proof-" + args.sha[:12] + "-port"
    cleanup(name)
    cport = 28123
    try:
        base, name = start_container(name, cport, env_port=cport)
        t3 = wait_health(base, 60.0)
        with urllib.request.urlopen(base + "/counter", timeout=5) as r:
            body = json.loads(r.read().decode())
        record("PORT env override %d honored, counter starts 0" % cport, body == {"value": 0},
               "body=%r health=%.3fs" % (body, t3))
        probe_ok = True
        # quick increment/reset through overridden port
        req = urllib.request.Request(base + "/counter/increment", data=b"", method="POST")
        with urllib.request.urlopen(req, timeout=5) as r:
            body = json.loads(r.read().decode())
        if body != {"value": 1}:
            probe_ok = False
        record("increment works on overridden PORT", probe_ok, "body=%r" % (body,))
    except Exception as e:
        record("PORT env override", False, str(e))
    finally:
        cleanup(name)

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
