"""Run audited, 90-day development comparisons without touching the captured service."""
import argparse
import itertools
import json
import multiprocessing as mp
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / 'stage-1'), str(HERE.parents[1] / 'lab')]
import run
from exposure.planner import plan_state

STRATEGIES = {
    'original': ('gap', 90),
    'gap-short': ('gap', 1),
    'one-day': ('full', 1),
    'full': ('full', 90),
    'ties-original': ('gap', 90),
    'ties-one-day': ('full', 1),
}
HOLDOUT = ['starting', 'old', 'original', 'ties-one-day']


def evaluate(job):
    seed, name = job
    if name in ('starting', 'old'):
        policy = run.plan_starting if name == 'starting' else run.plan_day
    else:
        if name.startswith('ties-'):
            from newest.planner import plan_state as choose
        else:
            choose = plan_state
        mode, horizon = STRATEGIES[name]

        def policy(s):
            state = dict(s,
                         deployments={d['deployment_id']: d for d in s['deployments']},
                         advisories={a['advisory_id']: a for a in s['advisories']},
                         exposures=s['open_exposures'])
            return choose(state, mode=mode, horizon=horizon)

    records = run.play(seed, policy, full=True)
    if len(records) != 90:
        raise ValueError('incomplete quarter')
    return dict(seed=seed, policy=name, days=90, loss=records[-1][-1], audit=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('seeds', nargs='+', type=int)
    ap.add_argument('--holdout', action='store_true', help='Compare the two frozen candidates and two controls')
    args = ap.parse_args()
    if len(set(args.seeds)) != len(args.seeds):
        ap.error('duplicate seed')
    jobs = itertools.product(args.seeds, HOLDOUT if args.holdout else STRATEGIES)
    with TemporaryDirectory() as tmp:
        copied = Path(tmp) / 'newest'
        shutil.copytree(HERE / 'stage-1/exposure', copied, ignore=shutil.ignore_patterns('__pycache__'))
        planner = copied / 'planner.py'
        src = planner.read_text()
        test = 'active_full < best_full'
        if src.count(test) != 1:
            raise ValueError('planner version mismatch')
        planner.write_text(src.replace(test, 'active_full <= best_full'))
        sys.path.insert(0, tmp)
        with mp.Pool(4) as pool:
            for record in pool.imap(evaluate, jobs):
                print(json.dumps(record), flush=True)


if __name__ == '__main__':
    main()
