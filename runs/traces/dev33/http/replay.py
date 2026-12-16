"""Verify the example exchanges locally, using only the standard library."""
import hashlib
import http.client
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SERVER = """
import app
server = app._Server(('127.0.0.1', 0), app.Handler, app.Service('replay.db'))
print(server.server_port, flush=True)
server.serve_forever()
"""


def start(source, directory):
    # The HTTP handler and service come directly from the archived commit.
    # Bind only to localhost and give this replay its own database.
    return subprocess.Popen(
        [sys.executable, "-I", "-B", "-c",
         "import sys; sys.path.insert(0, sys.argv[1])\n" + SERVER, str(source)],
        cwd=directory, stdout=subprocess.PIPE, text=True,
    )


def stop(child):
    child.kill()
    child.wait(timeout=5)
    child.stdout.close()


def exchange(port, event):
    req = event["request"]
    headers = {}
    if req["role"]:
        headers["Authorization"] = "Bearer " + req["role"]
    if "key" in req:
        headers["Idempotency-Key"] = req["key"]
    body = None
    if "body" in req:
        headers["Content-Type"] = "application/json"
        body = json.dumps(req["body"])
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request(req["method"], req["path"], body, headers)
        response = conn.getresponse()
        raw = response.read()
    finally:
        conn.close()
    digest = hashlib.sha256(raw).hexdigest()
    if req["path"] == "/dashboard":
        result = {"html_sha256": digest}
    else:
        result = json.loads(raw) if raw else None
    if (response.status, digest, result) != (event["status"], event["response_sha256"], event["response"]):
        raise ValueError(f"Unexpected status or body at step {event['step']} for {req['path']}")
    print(f"  {event['step']:2}  {response.status}  {req['method']} {req['path']}")


def replay(stage):
    data = json.loads((HERE / f"stage-{stage}.json").read_text())
    source = (HERE / data["runtime"]).resolve()
    print(f"Stage {stage} at {data['revision'][:7]}")
    with tempfile.TemporaryDirectory() as directory:
        child = start(source, directory)
        try:
            port = int(child.stdout.readline())
            for index, event in enumerate(data["events"], 1):
                if event["step"] != index:
                    raise ValueError("Non-consecutive trace")
                if "action" in event:
                    if event["action"] != "SIGKILL and restart with the same SQLite files":
                        raise ValueError("Unknown process action")
                    print(f"  {index:2}  {event['action']}")
                    stop(child)
                    child = start(source, directory)
                    port = int(child.stdout.readline())
                else:
                    exchange(port, event)
        finally:
            stop(child)


if __name__ == "__main__":
    for number in range(1, 5):
        replay(number)
