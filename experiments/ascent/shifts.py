"""Run from the Exposure-Ascent research checkout with the original Ascent inputs."""
import csv, multiprocessing as mp, sys
from experiment import policy
from offline_service import LocalService
from world_1 import World, make_quarter, audit

SCENARIOS = {
    'short': dict(days=45, advisories=200),
    'long': dict(days=180, advisories=400),
    'dense': dict(days=90, advisories=600, deployments=300),
    'sparse': dict(days=90, advisories=200, deployments=100),
}
def test(item):
    panel, seed=item
    row=[panel, seed]
    for name in ['start','v3','v4','fusion0.12']:
        q=make_quarter(seed, **SCENARIOS[panel])
        w=World(q,LocalService(policy(name)),1)
        w.play()
        audit(w)
        row.append(w.result.loss)
    return row+[round(max(0,100*(1-loss/row[2])),1) for loss in row[3:]]
if __name__=='__main__':
    out=csv.writer(sys.stdout)
    out.writerow('panel seed start_loss v3_loss v4_loss v4plus_loss v3 v4 v4plus'.split())
    with mp.Pool(5) as pool:
        for row in pool.imap_unordered(test, [(p,475000+100*i+j) for j in range(1,7) for i,p in enumerate(SCENARIOS)]):
            out.writerow(row)
            sys.stdout.flush()
