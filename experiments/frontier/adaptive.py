from opt import train,variant
import advanced,fast,multiprocessing as mp,functools
methods={}
for a in [0,.6,1.5,3,6]:
 for d in [0,5,10,20]:
    methods[f'forecast{a}-{d}']=dict(aging=a,delay=d)
for price in [2500,6000,10500,20000]:
 for mix in [.5,1]:
    methods[f'stop{price}-{mix}']=dict(model=mix,price=price,aging=1.5,delay=10)
params=variant(discount=.65,cut=-.35)
def test(job):
    seed,n=job
    return seed,n,fast.play(seed,functools.partial(advanced.plan_day,params=params,**methods[n]))
if __name__=='__main__':
    with mp.Pool(7) as pool:
        for r in pool.imap_unordered(test,[(s,n) for s in train for n in methods]):print(*r,flush=True)
