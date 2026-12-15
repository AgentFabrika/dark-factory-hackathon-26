import features,fast,plan,second,sys,multiprocessing as mp,importlib
def policy(name):
    if name=='v4':
        import frozen
        return frozen.plan_day
    if name.startswith('fusion'):
        from schedule import blend
        return blend(float(name[6:]),True)
    if name.startswith('extended'):
        import linear,json,functools
        params={r['gen']:r['params'] for r in json.load(open('expanded.json'))}
        return functools.partial(linear.rank,params=params[int(name[8:])])
    if name.startswith('mix'):
        from schedule import blend
        return blend(float(name[3:]))
    if name.startswith('auction'):
        from schedule import auction
        return auction(float(name[7:]))
    if name.startswith('evo'):
        import linear,json,functools
        params={r['gen']:r['params'] for r in json.load(open('history.json'))}
        return functools.partial(linear.rank,params=params[int(name[3:])])
    if name=='v3':return plan.plan_day
    if name=='start':return second.plan_starting
    score=importlib.import_module(name).score
    def run(s):
        k,x=features.options(s)
        return features.pick(k,[score(row) for row in x],s['slots'])
    return run

def work(job):
    seed,name=job
    return seed,name,fast.play(seed,policy(name))
def evaluate(seeds,names):
    with mp.Pool(7) as pool:
        for row in pool.imap_unordered(work,[(s,n) for s in seeds for n in names]):print(*row,flush=True)
if __name__=='__main__':
    start,count=map(int,sys.argv[1:3])
    evaluate(range(start,start+count),sys.argv[3:])
