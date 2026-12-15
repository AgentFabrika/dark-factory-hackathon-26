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
  q=w.make_quarter(seed);q["days"]=q["days"][:20];env=w.World(q,h,1)
  r=env.play()
  w.audit(env)
  print(json.dumps(dict(seed=seed,loss=r.loss,days=r.days,audit=True,calls=h.calls,peak=round(h.slowest,4))),flush=True)
 except Exception as e:
  print(json.dumps(dict(seed=seed,error=type(e).__name__,calls=h.calls)),flush=True)
  break
 finally:h.close()
