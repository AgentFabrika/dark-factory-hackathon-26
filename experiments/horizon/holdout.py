"""Paired replication on a disjoint set, including a shorter extension."""
import csv
import multiprocessing as mp
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / 'service'))
import linear
from planning import plan_day, plan_starting
from offline_service import LocalService
from world_1 import World, make_quarter, audit

# Construct the previous ranker from the new one, changing one term only.
before = Path(linear.__file__).read_text()
assert before.count('end=max(0,(day-69)/20) if day < 90 else 0') == 1
prior = {}
exec(before.replace('end=max(0,(day-69)/20) if day < 90 else 0',
                    'end=min(1,max(0,(day-69)/20))'), prior)
after = linear.rank

def evaluate(job):
    seed,days=job
    row=[seed,days]
    first=[]
    for name,rank in [('start',after),('v4plus',prior['rank']),('horizon',after)]:
        service=LocalService(plan_starting if name=='start' else plan_day)
        with patch.object(linear,'rank',rank), patch('frozen.rank',rank):
            world=World(make_quarter(seed,days=days),service,1)
            world.play()
            audit(world)
        row.append(world.result.loss)
        if name!='start':
            first.append([service.plans[d] for d in range(min(days,90))])
    assert first[0] == first[1]
    return row + [round(100*max(0,1-v/row[2]),1) for v in row[3:]]

if __name__=='__main__':
    writer=csv.writer(sys.stdout)
    writer.writerow('seed days start_loss v4plus_loss horizon_loss v4plus horizon'.split())
    with mp.Pool(5) as pool:
        for row in pool.imap_unordered(evaluate,[(496000+i,120 if i%2 else 180) for i in range(1,13)]):
            writer.writerow(row)
            sys.stdout.flush()
