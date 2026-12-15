"""Independent replay with the official stage-1 generator, in-process adapter and guard."""
import csv
import multiprocessing as mp
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'service'))
import frozen
import plan
from planning import plan_day, plan_starting, use_lean
from holdout import prior, patch, linear
from offline_service import LocalService
from world_1 import World, make_quarter, audit

SCENARIOS = {
    'short': dict(days=45, advisories=200),
    'long': dict(days=180, advisories=400),
    'dense': dict(days=90, advisories=600, deployments=300),
    'sparse': dict(days=90, advisories=200, deployments=100),
}

def trial(item):
    panel,seed=item
    row=[panel,seed]
    peak=guard=0
    def exact(s):
        nonlocal peak,guard
        peak=max(peak,len(s['open_exposures']))
        guard+=int(use_lean(s))
        return plan_day(s)
    for fn in [plan_starting,plan.plan_day,frozen.plan_day,exact,plan_day]:
        if fn is plan_day and panel!='long':
            row.append(row[-1])
            continue
        rank=linear.rank if fn is plan_day else prior['rank']
        with patch.object(linear,'rank',rank),patch.object(frozen,'rank',rank):
            w=World(make_quarter(seed,**SCENARIOS[panel]),LocalService(fn),1)
            w.play()
            audit(w)
            row.append(w.result.loss)
    return row+[round(100*max(0,1-v/row[2]),1) for v in row[3:]]+[peak,guard]

if __name__=='__main__':
    out=csv.writer(sys.stdout)
    out.writerow('panel seed start_loss v3_loss v4_loss v4plus_loss horizon_loss v3 v4 v4plus horizon peak guard_days'.split())
    with mp.Pool(5) as pool:
        for row in pool.imap(trial, [(p,475000+100*i+j) for i,p in enumerate(SCENARIOS) for j in range(1,7)]):
            out.writerow(row)
            sys.stdout.flush()
