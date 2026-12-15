import json
import os
import subprocess
import sys
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
EVAL = "/home/lab/work/band-work/checks/live/mltune/eval_http.py"
EVAL_PYTHON = "/home/lab/work/starfield-buildathon-2026/.venv/bin/python"


def wait_health(url, timeout=30.0):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url + "/health", timeout=1.0) as r:
                if r.status == 200:
                    return True
        except Exception as exc:
            last = exc
        time.sleep(0.1)
    raise RuntimeError("health timeout: %r" % (last,))


def run_one(mode, seed, port):
    app_dir = os.path.join(BASE, mode)
    data_dir = os.path.join(BASE, "data", "%s_%s_%s" % (mode, seed, time.time_ns()))
    os.makedirs(data_dir, exist_ok=False)
    log_path = os.path.join(data_dir, "server.log")
    env = dict(os.environ)
    env["PORT"] = str(port)
    env["DATA_DIR"] = data_dir
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    log = open(log_path, "w")
    server = subprocess.Popen(
        [sys.executable, "-u", "app.py"],
        cwd=app_dir,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    started = time.time()
    result = {"mode": mode, "seed": seed, "port": port, "data_dir": data_dir}
    try:
        wait_health("http://127.0.0.1:%d" % port)
        result["startup_s"] = time.time() - started
        t0 = time.time()
        proc = subprocess.run(
            [EVAL_PYTHON, EVAL, "http://127.0.0.1:%d" % port, str(seed)],
            capture_output=True,
            text=True,
            timeout=1800,
        )
        result["elapsed_s"] = time.time() - t0
        result["returncode"] = proc.returncode
        result["stdout"] = proc.stdout.strip()
        result["stderr"] = proc.stderr.strip()[-4000:]
        print(json.dumps(result), flush=True)
    except Exception as exc:
        result["error"] = repr(exc)
        print(json.dumps(result), flush=True)
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=5)
        log.close()
    return result


if __name__ == "__main__":
    mode = sys.argv[1]
    port = int(sys.argv[2])
    seeds = [int(x) for x in sys.argv[3:]]
    out = os.path.join(BASE, "results.jsonl")
    for seed in seeds:
        res = run_one(mode, seed, port)
        with open(out, "a") as fh:
            fh.write(json.dumps(res) + "\n")
