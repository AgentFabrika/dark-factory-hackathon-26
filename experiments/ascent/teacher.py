"""Generate prices and opportunity costs on training seeds only."""
import bound, multiprocessing as mp, sys, json
from pathlib import Path
def generate(seed):
    path=Path(f'cache/{seed}.txt')
    if not path.exists():
        prices,targets=bound.bound(seed,80)
        with path.open('w') as out:
            print(json.dumps(prices),file=out)
            for day,actions in enumerate(targets):
                for (i,p,v),value in actions.items():
                    if value:print(day,i,p,v,value,file=out)
    return seed

def read(seed):
    with open(f'cache/{seed}.txt') as f:
        prices=json.loads(next(f))
        actions=[{} for _ in prices]
        for l in f:
            t,i,p,v,value=l.split()
            actions[int(t)][i,p,v]=int(value)
        return prices,actions
if __name__=='__main__':
    Path('cache').mkdir(exist_ok=True)
    with mp.Pool(6) as pool:
        for seed in pool.imap_unordered(generate,range(300101,300101+int(sys.argv[1]))):
            print(seed,flush=True)
