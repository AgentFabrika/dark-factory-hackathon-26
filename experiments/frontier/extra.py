import multiprocessing as mp
from evaluate import test
if __name__=='__main__':
    with mp.Pool(7) as pool:
        for r in pool.imap_unordered(test,[(seed,n) for seed in range(108201,108225) for n in ('trial2','start','frontier','pends')]):print(*r,flush=True)
