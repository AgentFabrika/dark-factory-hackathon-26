"""Replay independently of fast.py and check reported service state."""
import multiprocessing as mp,run
from experiment import policy
def audit(job):
    seed,name=job
    return seed,name,run.play(seed,policy(name),full=True)[-1][-1]
if __name__=='__main__':
    with mp.Pool(7) as pool:
        for row in pool.imap_unordered(audit,[(s,n) for s in range(340013,340037) for n in ['v4','fusion0.12']]):
            print(*row,flush=True)
