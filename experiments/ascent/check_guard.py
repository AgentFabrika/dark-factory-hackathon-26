"""Verify the final implementation against both recorded test panels."""
import hybrid,fast,sys,multiprocessing as mp
def audit(seed):
    sizes=[];guard=[]
    def act(s):
        sizes.append(len(s['open_exposures']))
        guard.append(hybrid.use_lean(s))
        return hybrid.plan_day(s)
    loss=fast.play(seed,act)
    return seed,loss,max(sizes),sum(guard)
if __name__=='__main__':
    with mp.Pool(7) as pool:
        for row in pool.imap_unordered(audit,[*range(340001,340037),*range(93501,93513),*range(108201,108225)]):
            print(*row,flush=True)
