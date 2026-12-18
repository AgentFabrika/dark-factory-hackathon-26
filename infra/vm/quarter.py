"""Run one private simulated quarter inside the organizer runner container."""

import importlib
import json
import sys
import time


def timing(finished, peak, error):
    # The simulator updates slowest only for requests that got a response.
    detail = dict(
        completed_peak_s=round(peak, 5), request_timeout=False if finished else None
    )
    method = error.partition(" ")[0]
    if (
        not finished
        and method in {"POST", "GET", "PUT", "PATCH", "DELETE"}
        and ": no response within " in error
    ):
        detail.update(request_timeout=True, method=method)
    return detail


def run(url, stage, profile, seed):
    world = importlib.import_module(f"world_{stage}")
    client = world.Http(url)
    error = ""
    finished = False
    try:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            try:
                health = client.client.get("/health")
                if health.status_code == 200 and health.json().get("status") == "ok":
                    break
            except Exception:
                pass
            time.sleep(0.25)
        else:
            raise ValueError("health")
        kwargs = {"profile": profile} if stage >= 3 else {}
        sim = world.World(world.make_quarter(seed, **kwargs), client, stage)
        sim.play()
        world.audit(sim)
        finished = True
        ok = client.slowest <= 1 and sim.result.days == 90
        result = dict(
            loss=sim.result.loss if ok else None, days=sim.result.days, passed=ok
        )
        if not ok:
            result["reason"] = "deadline" if client.slowest > 1 else "incomplete"
    except Exception as exc:
        error = str(exc)
        result = dict(passed=False, reason=type(exc).__name__, loss=None)
    finally:
        client.close()
    result.update(
        calls=client.calls,
        peak=round(client.slowest, 5),
        **timing(finished, client.slowest, error),
    )
    return result


if __name__ == "__main__":
    _, url, stage, profile, seed = sys.argv
    print(json.dumps(run(url, int(stage), profile, int(seed))))
