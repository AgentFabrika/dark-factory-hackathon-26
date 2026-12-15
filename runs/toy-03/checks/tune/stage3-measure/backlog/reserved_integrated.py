import hashlib
import http.server
import importlib.util
import json
import os
import sys
import threading
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "/home/lab/rehearsal3/band-work/result"
STAGE3_DIR = os.path.join(REPO, "stage-3")
STAGE3_SERVER = os.path.join(STAGE3_DIR, "server.py")
DECISION_PATH = os.path.join(HERE, "decision.json")
RESERVED_PATH = os.path.join(HERE, "reserved_cases.json")
OUT_PATH = os.path.join(HERE, "reserved_integrated_results.json")

import experiment as exp


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


if STAGE3_DIR not in sys.path:
    sys.path.insert(0, STAGE3_DIR)
spec = importlib.util.spec_from_file_location("r3core_stage3_server", STAGE3_SERVER)
stage3_server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage3_server)
Stage3Handler = stage3_server.Handler
Stage3Counter = stage3_server.Counter
Stage3CounterHTTPServer = stage3_server.CounterHTTPServer


def start_server(server_class, label):
    handler_class = type(
        "Stage3Handler_" + label,
        (Stage3Handler,),
        {"counter": Stage3Counter()},
    )
    server = server_class(("127.0.0.1", 0), handler_class)
    thread = threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 0.01},
        daemon=True,
    )
    thread.start()
    return server, thread, server.server_address[1]


def main():
    with open(DECISION_PATH, "r", encoding="utf-8") as handle:
        decision = json.load(handle)
    if decision["choice"] != "alternative":
        raise SystemExit("frozen choice is not backlog alternative; nothing to validate")
    with open(RESERVED_PATH, "r", encoding="utf-8") as handle:
        reserved = json.load(handle)

    baseline_server, baseline_thread, baseline_port = start_server(
        http.server.ThreadingHTTPServer, "baseline_integrated"
    )
    alternative_server, alternative_thread, alternative_port = start_server(
        Stage3CounterHTTPServer, "alternative_integrated"
    )
    try:
        cases_out = []
        for case in reserved["cases"]:
            if case["kind"] == "burst_sequence":
                baseline_result = exp.run_burst_sequence(
                    baseline_port, case["seed"], case["bursts"], case["reset_each"]
                )
                alternative_result = exp.run_burst_sequence(
                    alternative_port, case["seed"], case["bursts"], case["reset_each"]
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
                        "baseline": baseline_result,
                        "alternative": alternative_result,
                        "baseline_passed": baseline_result["passed"],
                        "alternative_passed": alternative_result["passed"],
                    }
                )
            elif case["kind"] == "paired_performance":
                trials = exp.run_paired_trials(
                    baseline_port,
                    alternative_port,
                    case["seeds"],
                    order_seed=case.get("order_seed", 818181),
                )
                summary = exp.paired_summary(trials)
                baseline_passed = all(t["baseline"]["passed"] for t in trials)
                alternative_passed = all(
                    t["alternative"]["passed"] for t in trials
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
                        "baseline_passed": baseline_passed,
                        "alternative_passed": alternative_passed,
                        "paired_summary": summary,
                        "trials": trials,
                    }
                )
            else:
                raise SystemExit("unknown reserved case kind: " + case["kind"])
        chosen_passed = all(
            item.get("alternative_passed", False) for item in cases_out
        ) and all(
            item.get("paired_summary", {}).get(
                "alternative_tail_gt_200ms_count", 0
            )
            == 0
            for item in cases_out
        )
        payload = {
            "ran_at": datetime.now(timezone.utc).isoformat(),
            "decision": decision,
            "note": "Reserved validation ran against actual integrated R3Core server class CounterHTTPServer (request_queue_size=256) instead of the measured candidate module concurrency.py (128); frozen choice was backlog increase, adopted by R3Core in server.py at 5f29d70.",
            "deliverable_server_py_sha256": sha256_file(STAGE3_SERVER),
            "baseline_server_class": "http.server.ThreadingHTTPServer",
            "baseline_request_queue_size": getattr(
                http.server.ThreadingHTTPServer, "request_queue_size", None
            ),
            "alternative_server_class": "stage-3 server.CounterHTTPServer",
            "alternative_request_queue_size": getattr(
                Stage3CounterHTTPServer, "request_queue_size", None
            ),
            "cases": cases_out,
            "chosen": "alternative_backlog_adopted_in_server_py",
            "chosen_all_reserved_passed": chosen_passed,
        }
        with open(OUT_PATH, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
        print(json.dumps(payload, indent=2, sort_keys=True))
        if not chosen_passed:
            raise SystemExit(1)
    finally:
        exp.stop_server(baseline_server, baseline_thread)
        exp.stop_server(alternative_server, alternative_thread)


if __name__ == "__main__":
    main()
