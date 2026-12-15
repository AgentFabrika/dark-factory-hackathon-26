import fast,second,sys,multiprocessing as mp,advanced
from opt import variant
from functools import partial
from plan import plan_day
cases={'frontier':plan_day,'combo':partial(advanced.plan_day,params=variant()),'pends':partial(advanced.plan_day,params=variant(discount=.65)),'start':second.plan_starting,'trial2':second.plan_day}
def test(x):
    seed,name=x
    return seed,name,fast.play(seed,cases[name])
if __name__=='__main__':
    with mp.Pool(6) as pool:
        for r in pool.imap_unordered(test,[(seed,n) for seed in [*range(93501,93513),*range(81201,81207),*range(73001,73007)] for n in cases]):print(*r,flush=True)
