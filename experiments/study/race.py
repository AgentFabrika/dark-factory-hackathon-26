import trial,run,multiprocessing as mp,time
def go(item):
 seed,params=item
 trial.PROB, trial.HORIZON, trial.WINDOW=params
 data=run.play(seed,trial.plan_day,full=True)
 return seed,params,data[-1][-1]
if __name__=="__main__":
 with mp.Pool(6) as p:
  for x in p.imap_unordered(go,[(seed,params) for seed in [701,702,703] for params in [(0.6,5,.06),(1,7,.2),(0,5,0),(0,1,.06),(1,1,0),(0.5,7,0)]]):
   print(*x,flush=True)
