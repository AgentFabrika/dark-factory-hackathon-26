"""Compare the exact guarded policy and an ablation on the longer horizon."""
import csv,sys,multiprocessing as mp
import plus.planning as deployed
from shifts import SCENARIOS, LocalService, World, make_quarter, audit
from frozen import PARAMS
from unittest.mock import patch

def run(job):
    panel,seed,mode=job
    q=make_quarter(seed,**SCENARIOS[panel])
    peak=0
    switches=0
    # These six terms all contain the day 69-89 terminal ramp.
    weights=[0 if j in [23,24,25,37,38,39] else v for j,v in enumerate(PARAMS)]
    def score(s):
        nonlocal peak,switches
        peak=max(peak,len(s["open_exposures"]))
        switches+=int(deployed.use_lean(s))
        if mode=='ablate' and s['day']>=90:
            with patch.object(deployed,'PARAMS',weights):
                return deployed.plan_day(s)
        return deployed.plan_day(s)
    w=World(q,LocalService(score),1)
    w.play()
    audit(w)
    return panel,seed,mode,w.result.loss,peak,switches

if __name__=='__main__':
    jobs=[(p,475000+100*i+j,mode) for j in range(1,7) for i,p in enumerate(SCENARIOS)
          for mode in (['exact','ablate'] if p=='long' else ['exact'])]
    with mp.Pool(5) as pool:
        out=csv.writer(sys.stdout)
        out.writerow(('panel','seed','mode','loss','peak','guard_days'))
        for row in pool.imap_unordered(run,jobs):
            out.writerow(row)
            sys.stdout.flush()
