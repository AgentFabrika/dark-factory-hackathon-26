"""Use only a disposable localhost service, resets its state."""
import json
from world_1 import Http, World, make_quarter, audit

for seed, days in [(496002,180),(496001,120),(340001,90)]:
    h=Http('http://127.0.0.1:8080')
    h.client.headers['Connection']='close'
    try:
        w=World(make_quarter(seed,days=days),h,1)
        w.play()
        audit(w)
        print(json.dumps(dict(seed=seed, days=days, loss=w.result.loss, audit=True,
                              calls=h.calls,peak=h.slowest)),flush=True)
    finally:
        h.close()
