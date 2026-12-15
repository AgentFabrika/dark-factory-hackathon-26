"""Double-check the second holdout using the independent world engine, including audit."""
import multiprocessing as mp,run
from evaluate import cases
def audit(job):
    seed,name=job
    return seed,name,run.play(seed,cases[name],full=True)[-1][-1]
if __name__=='__main__':
    with mp.Pool(7) as pool:
        for row in pool.imap_unordered(audit,[(s,'frontier') for s in range(108201,108225)]):print(*row,flush=True)
