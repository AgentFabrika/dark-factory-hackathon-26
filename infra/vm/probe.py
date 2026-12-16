"""Local ACP smoke test. Synthetic model, synthetic tools, no BAND or credentials."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def emit(f, payload):
    print(json.dumps({"jsonrpc": "2.0", **payload}), file=f, flush=True)


def mcp():
    for line in sys.stdin:
        req = json.loads(line)
        if "id" not in req:
            continue
        result = {}
        if req["method"] == "initialize":
            result = dict(
                protocolVersion=req["params"]["protocolVersion"],
                capabilities={"tools": {}},
                serverInfo={"name": "jam-runtime", "version": "1.0"},
            )
        elif req["method"] == "tools/list":
            result = {
                "tools": [
                    dict(
                        name=t,
                        description="synthetic",
                        inputSchema={"type": "object", "properties": {}},
                    )
                    for t in ("AskUserQuestion", "jam_no_reply", "TaskCreate")
                ]
            }
        elif req["method"] == "tools/call":
            raise SystemExit("unexpected call")
        emit(sys.stdout, dict(id=req["id"], result=result))


class Model(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        tools = {t["function"]["name"] for t in data.get("tools", [])}
        if tools:
            self.server.samples.append(tools)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        events = [({"role": "assistant", "content": "ok"}, None), ({}, "stop")]
        if tools and self.server.calls:
            outputs = [m['content'] for m in data['messages'] if m.get('role') == 'tool']
            if outputs:
                self.server.outputs = outputs
            elif len(self.server.samples) == 1:
                calls = [
                    {"index": i, "id": f"call{i}", "type": "function",
                     "function": {"name": name, "arguments": json.dumps(arg)}}
                    for i, (name, arg) in enumerate(self.server.calls)
                ]
                events = [({"role": "assistant", "tool_calls": calls}, None), ({}, "tool_calls")]
        for delta, reason in events:
            value = dict(
                id="local",
                object="chat.completion.chunk",
                created=1,
                model="probe",
                choices=[dict(index=0, delta=delta, finish_reason=reason)],
            )
            self.wfile.write(("data: " + json.dumps(value) + "\n\n").encode())
        self.wfile.write(b"data: [DONE]\n\n")


def sample(directory, server, guard):
    root = Path(directory)
    f = root / "starfield-buildathon-2026/challenges/exposure/test/stage_1/test_sample.py"
    f.parent.mkdir(parents=True)
    f.write_text("dummy-opaque-sentinel")
    server.calls = [
        ("read", {"filePath": str(f)}),
        ("bash", {"description": "Read synthetic sample", "command": "cat " + str(f)}),
    ]
    server.outputs = []
    (root / "band-work").mkdir()
    (root / "state" / "mlproof").mkdir(parents=True)
    (root / "factory").mkdir()
    probe = shutil.copy(__file__, root / "factory" / "probe.py")
    seat = "opencode"
    if guard:
        shutil.copy(Path(__file__).with_name("launch"), root / "launch")
        # Use the one role with filesystem access to the official runner.
        # A denial here must come from the tool configuration.
        seat = str(root / "mlproof")
        os.symlink("launch", seat)
    url = f"http://127.0.0.1:{server.server_port}/v1"
    config = {
        "provider": {
            "local": {
                "npm": "@ai-sdk/openai-compatible",
                "name": "test",
                "options": {"apiKey": "test", "baseURL": url},
                "models": {"probe": {"name": "probe"}},
            }
        },
        "enabled_providers": ["local"],
        "model": "local/probe",
        "small_model": "local/probe",
        "autoupdate": False,
        "permission": {"*": "allow", "jam-runtime_AskUserQuestion": "allow"},
    }
    env = dict(
        PATH="/usr/local/bin:/usr/bin:/bin",
        HOME=directory,
        OPENCODE_CONFIG_CONTENT=json.dumps(config),
        OPENCODE_DISABLE_MODELS_FETCH="1",
        OPENCODE_DISABLE_AUTOUPDATE="1",
        OPENCODE_DISABLE_DEFAULT_PLUGINS="1",
        HTTP_PROXY="http://127.0.0.1:1",
        HTTPS_PROXY="http://127.0.0.1:1",
        NO_PROXY="127.0.0.1,localhost",
    )
    server.samples = []
    with subprocess.Popen(
        [seat, "acp"],
        env=env,
        cwd=directory,
        text=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as p:
        timer = threading.Timer(10, p.kill)
        timer.start()

        def rpc(i, method, **params):
            emit(p.stdin, dict(id=i, method=method, params=params))
            for line in p.stdout:
                event = json.loads(line)
                if event.get("id") == i and "method" not in event:
                    if "error" in event:
                        raise RuntimeError(
                            (method, event["error"]["code"], event["error"]["message"][:100])
                        )
                    return event["result"]
            raise RuntimeError("no reply at " + method)

        try:
            rpc(1, "initialize", protocolVersion=1, clientCapabilities={})
            session = rpc(
                2,
                "session/new",
                cwd=directory,
                mcpServers=[
                    dict(
                        name="jam-runtime",
                        command=sys.executable,
                        args=[str(probe), "--mcp"],
                        env=[],
                    )
                ],
            )
            reply = rpc(
                3,
                "session/prompt",
                sessionId=session["sessionId"],
                prompt=[dict(type="text", text="ok")],
            )
            if reply.get("stopReason") != "end_turn" or not server.samples:
                raise RuntimeError("no complete synthetic model call")
            if len(server.outputs) != 2:
                raise RuntimeError("expected a result for each synthetic file request")
            for result in map(str, server.outputs):
                if guard:
                    if "dummy-opaque-sentinel" in result or "rule which prevents" not in result:
                        raise RuntimeError("expected an OpenCode policy denial")
                elif "dummy-opaque-sentinel" not in result:
                    raise RuntimeError("baseline could not read synthetic data")
            return set.union(*server.samples)
        finally:
            timer.cancel()
            p.terminate()
            try:
                p.wait(1)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    if sys.argv[1:] == ["--mcp"]:
        mcp()
    else:
        with HTTPServer(("127.0.0.1", 0), Model) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            with tempfile.TemporaryDirectory() as directory:
                baseline = sample(directory, server, False)
            with tempfile.TemporaryDirectory() as directory:
                actual = sample(directory, server, True)
            required = {
                "bash",
                "read",
                "edit",
                "write",
                "jam-runtime_jam_no_reply",
                "jam-runtime_TaskCreate",
            }
            target = "jam-runtime_AskUserQuestion"
            if not (
                target in baseline
                and required <= actual
                and actual == baseline - {target, "question"}
            ):
                raise SystemExit(f"unexpected ACP tools {sorted(baseline)} -> {sorted(actual)}")
            print(
                "Sandbox ACP passed. Direct read and shell sample probes blocked. Removed",
                sorted(baseline - actual),
                "kept",
                len(actual),
                "tools.",
            )
