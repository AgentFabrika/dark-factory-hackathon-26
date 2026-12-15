import multiprocessing as mp,sys,functools,time
import fast,second,candidate,planning
base={'trial2':second.plan_day,'start':planning.plan_starting,'original':planning.plan_day}
configs={'posterior':{},'next':dict(mode='next',w=.3),'fixed':dict(mode='fixed',h=10,w=0),'prevent':dict(mode='base',prevent=16),'popular':dict(mode='base',bonus=140),'weekend':dict(mode='base',crowd=.55),'single':dict(mode='base',urg=.45),'due':dict(mode='base',deadline=.6),'overdue':dict(mode='base',late=1.7),'scarcity':dict(w=.22,crowd=.45,urg=.25,h=10),'short':dict(w=.05,h=4),'long':dict(w=.05,h=15)}
def test(x):
    seed,name=x
    f=base[name] if name in base else functools.partial(candidate.choose,**configs[name])
    return seed,name,fast.play(seed,f)
def main(seeds,names):
    with mp.Pool(7) as pool:
        for r in pool.imap_unordered(test,[(s,n) for s in seeds for n in names]):print(*r,flush=True)
if __name__=='__main__':main([701,702,703,24617,24618,24619,73001,73002,73003,73004,73005,73006],['trial2','start',*configs])
