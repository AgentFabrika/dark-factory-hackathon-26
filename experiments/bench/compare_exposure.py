"""Compare audited stage-1 HTTP trials on the original 12 fixed, 90-day worlds.

Read only archived evidence. No server calls. Accept JSONL from judge/score.py.
"""
import argparse
import csv
import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE / 'results/exposure-a8227c8-340001.jsonl'
SEEDS = set(range(340001,340013))


def load(files):
    rows = {}
    for path in files:
        for line in Path(path).read_text().splitlines():
            x = json.loads(line)
            seed = x['seed']
            if seed in rows or seed not in SEEDS:
                raise ValueError(f'{path}: duplicate or unexpected seed {seed}')
            rows[seed] = x
    if set(rows) != SEEDS:
        raise ValueError(f'incomplete panel, missing {sorted(SEEDS-set(rows))}')
    return rows


def scores(rows, start):
    points = {}
    failures = []
    for seed, x in sorted(rows.items()):
        if ('error' in x or x.get('audit') is not True or x.get('days') != 90
                or not isinstance(x.get('peak'), (float,int)) or not 0 <= x['peak'] < 1
                or type(x.get('loss')) is not int or x['loss'] < 0
                or type(x.get('calls')) is not int or x['calls'] < 1):
            points[seed] = 0.0
            failures.append(seed)
        else:
            points[seed] = round(100*max(0.0,(start[seed]-x['loss'])/start[seed]),1)
    return points, failures


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('trials', type=Path, nargs='*', help='candidate score.py JSONL file(s)')
    args = ap.parse_args()
    with (HERE.parent/'ascent/Exposure-72.csv').open(newline='') as f:
        start = {int(x['seed']):int(x['start_loss']) for x in csv.DictReader(f) if x['panel']=='fresh_http'}
    if set(start)!=SEEDS or min(start.values())<=0:
        raise ValueError('invalid starting policy losses')
    old = load([ORIGINAL])
    base, bad = scores(old,start)
    if bad:
        raise ValueError(f'bad original {bad}')
    print(f'a8227c8: {mean(base.values()):.3f}, {sum(x["calls"] for x in old.values())} requests')
    if not args.trials:
        return
    trial = load(args.trials)
    got, failed = scores(trial,start)
    gap = {s:round(got[s]-base[s],1) for s in sorted(SEEDS)}
    print('seed     old    new  delta')
    for s,d in gap.items():
        print(f'{s} {base[s]:5.1f}  {got[s]:5.1f}  {d:+5.1f}', 'invalid' if s in failed else '')
    worst = min(gap,key=gap.get)
    print(f'candidate: {mean(got.values()):.3f}, mean paired change {mean(gap.values()):+.3f}')
    print('win/tie/loss',sum(d>0 for d in gap.values()),sum(d==0 for d in gap.values()),sum(d<0 for d in gap.values()))
    print(f'lowest delta {gap[worst]:+.1f} at {worst}')
    if failed:
        raise SystemExit(f'invalid quarters count as zero, inspect {failed}')
    print(f'max request {max(x["peak"] for x in trial.values())*1000:.1f} ms')


if __name__=='__main__':
    main()
