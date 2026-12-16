"""Vary the exposure weight only. The planner, validator and simulator stay fixed."""
from pathlib import Path
from shutil import copytree
import math

MODES = ('wait', 'deadline', 'forecast', 'discount')


def value(mode, adv, dep, day, fix_by, weight, exploited):
    gap = min((w - day - 1) % 7 + 1 for w in dep['windows'])
    if mode == 'wait':
        return weight * gap * (5 if day > fix_by else 1)
    if mode == 'deadline':
        return weight * (gap + 4 * min(gap, max(0, day + gap - 1 - fix_by)))
    p = adv['likelihood'] / 1000
    survival = p * math.exp(-.1 * (day - adv['published_day']))
    q = 0 if exploited else survival / max(1e-15, 1 - p + survival)
    gamma = .75 if mode == 'discount' else 1
    mult = sum(gamma**t * (5 if day + t > fix_by else 1)
               * (1 + 9*q*(1 - math.exp(-t / 10))) for t in range(gap))
    return round(weight * mult * 1000000)


def setup():
    old = '        if day > fix_by:\n            weight *= 5'
    for mode in MODES:
        dst = Path('r'+mode)
        copytree('r86ffb52', dst)
        p = dst / 'planner.py'
        s = p.read_text()
        assert s.count(old) == 1
        new = f"""        from ablate import value
        weight = value({mode!r}, advisories[exp["advisory_id"]], dep, day, fix_by, weight, explo == 10)"""
        p.write_text(s.replace(old, new))


if __name__ == '__main__':
    setup()
