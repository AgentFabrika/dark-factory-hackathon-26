"""Run unchanged stage 3 over HTTP on new worlds outside the BAND guest."""

import json
import sys
import time

import world_3 as w

seed, profile = int(sys.argv[1]), sys.argv[2]
client = w.Http("http://127.0.0.1:8080")
start = time.monotonic()
world = None


def record(event, **extras):
    print(
        json.dumps(
            dict(
                seed=seed,
                profile=profile,
                event=event,
                elapsed=round(time.monotonic() - start, 2),
                day=world.day if world else 0,
                calls=client.calls,
                peak_ms=round(client.slowest * 1000, 2),
                **extras,
            )
        ),
        flush=True,
    )


try:
    for _ in range(40):
        try:
            if client.client.get("/health").status_code == 200:
                break
        except Exception:
            pass
        time.sleep(0.1)
    else:
        raise RuntimeError("health")
    world = w.World(w.make_quarter(seed, profile=profile), client, 3)
    record("start")
    while not world.finished():
        world.step()
        if world.day % 15 == 0:
            record("progress", loss=world.result.loss)
    w.audit(world)
    record("audit_pass", loss=world.result.loss)
except Exception as e:
    record("error", kind=type(e).__name__, reason=str(e)[:140])
    raise
finally:
    client.close()
