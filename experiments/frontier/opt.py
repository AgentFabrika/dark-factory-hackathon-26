import advanced,multiprocessing as mp,functools,fast,sys
params=advanced.DEFAULT
def variant(**kw):
    values=dict(zip('w weekend late h b carry discount busy skip cut flag agefactor terminal multi'.split(),params))
    values.update(kw)
    return tuple(values.values())
modes=dict(combo=params,high=variant(carry=.7),low=variant(carry=-.5),pends=variant(discount=.65),queue=variant(busy=.6),queue2=variant(busy=1.3,weekend=.6),shared=variant(skip=-.22),aged=variant(agefactor=.8),newest=variant(agefactor=-.55),price=variant(cut=-.5),hot=variant(cut=.6),end=variant(terminal=1),bundle=variant(multi=.4),spread=variant(multi=-.22),flag=variant(flag=.8),flagdown=variant(flag=-.5),greed=variant(h=3),cheap=variant(b=.08))
train=[701,702,703,24617,24618,24619,*range(73001,73007)]
def test(job):
    seed,n,par=job
    return seed,n,fast.play(seed,functools.partial(advanced.plan_day,params=par))
def run(seeds,modes):
    with mp.Pool(7) as pool:
        for r in pool.imap_unordered(test,[(s,n,p) for s in seeds for n,p in modes.items()]):print(*r,flush=True)
if __name__=='__main__':run(train,modes)
