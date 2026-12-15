"""Drive the local Docker instance only. Uses disposable synthetic state."""
import sys,world_1,json
for seed in map(int,sys.argv[1:]):
    h=world_1.Http("http://127.0.0.1:8080")
    h.client.headers['Connection']='close'
    try:
        w=world_1.World(world_1.make_quarter(seed),h,1)
        result=w.play()
        world_1.audit(w)
        print(json.dumps(dict(seed=seed,loss=result.loss,days=result.days,audit=True,calls=h.calls,peak=h.slowest)),flush=True)
    finally:
        h.close()
