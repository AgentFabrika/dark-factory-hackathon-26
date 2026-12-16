"""Replay archived policy decisions under Linux. Only temporary copies are edited."""
import argparse
import csv
import hashlib
import importlib
import json
import multiprocessing
import os
from pathlib import Path
from shutil import copyfile, copytree
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import ablate
import dev32
import scarcity

HERE = Path(__file__).resolve().parent
ASCENT = HERE.parents[1] / 'ascent'
sys.path.insert(0, str(ASCENT))
import world_1
from offline_service import LocalService
from planning import plan_starting


def trial(job):
    seed, kind = job
    if kind == 'starting':
        choose = plan_starting
    elif kind == 'v4plus':
        sys.path.insert(0, str(ASCENT / 'plus'))
        from plus.planning import plan_day as choose
    elif kind == 'd68a843':
        def choose(s):
            for d in s['deployments']:
                d['packages'] = [dict(package=p, version=v) for p, v in sorted(d['packages'].items())]
            return dev32.build_plan(s)
    else:
        service = importlib.import_module('r' + kind + '.service')
        planner = importlib.import_module('r' + kind + '.planner')

        def choose(s):
            s['exposures'] = s.pop('open_exposures')
            original = planner.make_plan(s)
            adapter = SimpleNamespace(store=SimpleNamespace(list_open_exposures=lambda: s['exposures']))
            return service.Service._normalize_plan(adapter, s['day'], s['slots'], s, original)

    api = LocalService(choose)
    world = world_1.World(world_1.make_quarter(seed), api, 1)
    result = world.play()
    world_1.audit(world)
    plans = hashlib.sha256(json.dumps(api.plans, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return seed, kind, result.days, result.loss, plans


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--jobs', type=int, choices=range(1, 6), default=3)
    parser.add_argument('--all', action='store_true', help='replay the entire panel')
    args = parser.parse_args()
    with (HERE / 'worlds.csv').open(newline='') as f:
        records = list(csv.DictReader(f))
    sample = {1, 340001, 962241}
    wanted = {(int(r['seed']), r['rev']): (int(r['days']), int(r['loss']), r['plans'])
              for r in records if args.all or int(r['seed']) in sample}
    if len(wanted) != (198 if args.all else 19):
        raise ValueError('Incomplete records')
    with TemporaryDirectory() as tmp:
        os.chdir(tmp)
        sys.path.insert(0, tmp)
        for rev in ('84b59e2', '86ffb52'):
            copytree(HERE / 'stage-1/exposure', 'r' + rev)
        copyfile(HERE / 'initial.py', 'r84b59e2/planner.py')
        ablate.setup()
        scarcity.setup()
        with multiprocessing.get_context('fork').Pool(args.jobs) as pool:
            for seed, rev, days, loss, plans in pool.imap_unordered(trial, list(wanted)):
                if wanted.pop((seed, rev)) != (days, loss, plans):
                    raise ValueError(f'Decision or loss mismatch at {seed} for {rev}')
        if wanted:
            raise ValueError('Incomplete replay')
        os.chdir(HERE)
    print('All decision hashes and losses match.')


if __name__ == '__main__':
    main()
