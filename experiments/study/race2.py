import second as trial,run,multiprocessing as mp,time
def go(item):
 seed,params=item
 trial.PROB, trial.HORIZON, trial.WINDOW=params
 data=run.play(seed,trial.plan_day,full=True)
 return seed,params,data[-1][-1]
if __name__=="__main__":
 with mp.Pool(6) as p:
  for x in p.imap_unordered(go,[(seed,params) for seed in [24617,24618,24619,701,702,703] for params in [(.75,3,.05),(.35,7,.08),(.8,7,.14)]]):
   print(*x,flush=True)
