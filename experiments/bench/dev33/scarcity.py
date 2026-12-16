"""Re-rank the original candidate targets. Keep the same legal moves and validator."""
from pathlib import Path
from shutil import copytree
from math import exp

MODES = ('capacity', 'residual', 'both', 'horizon')


def priority(mode, dep, value, still_open):
    # The published development simulation has 36 weekday slots and 12 weekend slots.
    constrained = not any(w < 5 for w in dep['windows'])
    if mode != 'residual' and constrained:
        value *= 3
    if mode != 'capacity' and still_open:
        value /= 3
    return value


def ahead(adv, day, due, weight, known):
    p = adv['likelihood'] / 1000
    survive = p * exp(-.1 * (day - adv['published_day']))
    q = 0 if known else survive / max(1e-15, 1 - p + survive)
    # 14-day horizon, closed form for each part of the deadline split.
    def cost(n):
        return n + 9*q*(n - (1-exp(-.1*n))/(1-exp(-.1)))
    early = max(0, min(14, due-day+1))
    return round(weight * (5*cost(14) - 4*cost(early)) * 1000000)


def setup():
    old = '            ranked.append((-best[1], dep_id, package, best[0]))'
    for mode in MODES:
        dst = Path('r'+mode)
        copytree('r86ffb52', dst)
        p = dst / 'planner.py'
        s = p.read_text()
        assert s.count(old) == 1
        new = f"""            from scarcity import priority
            key = (package, best[0])
            if key not in residual:
                residual[key] = any(a["package"] == package and
                    _in_union(_at(best[0]), union_by_id[adv_info[i][2]]) for i, a in advisories.items())
            score = priority({mode!r}, deployments[dep_id], best[1], residual[key])
            ranked.append((-score, dep_id, package, best[0]))"""
        s = s.replace('    ranked = []', '    residual = {}\n    ranked = []').replace(old, new)
        if mode == 'horizon':
            old_weight = '        if day > fix_by:\n            weight *= 5'
            assert s.count(old_weight) == 1
            s = s.replace(old_weight, """        from scarcity import ahead
        weight = ahead(advisories[exp["advisory_id"]], day, fix_by, weight, explo == 10)""")
        p.write_text(s)


if __name__ == '__main__':
    setup()
