import sys,json,time
import world_1 as w
for seed in map(int,sys.argv[1:]):
 h=w.Http("http://127.0.0.1:8080")
 if __import__("os").environ.get("CLOSE")=="1":h.client.headers["Connection"]="close"
 try:
  for i in range(25):
   try:
    if h.client.get("/health").status_code==200:break
   except Exception:pass
   time.sleep(.12)
  else:raise RuntimeError("health")
  env=w.World(w.make_quarter(seed),h,1)
  r=env.play()
  w.audit(env)
  print(json.dumps(dict(seed=seed,loss=r.loss,days=r.days,audit=True,calls=h.calls,peak=round(h.slowest,4))),flush=True)
 except Exception as e:
  print(json.dumps(dict(seed=seed,error=type(e).__name__,calls=h.calls,reason=("timeout" if "response within" in str(e) else "slow" if "took" in str(e) else "http" if "answered" in str(e) else "other"),peak=round(h.slowest,4))),flush=True)
  break
 finally:h.close()
