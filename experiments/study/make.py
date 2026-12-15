from pathlib import Path
s=Path("planning.py").read_text()
i=s.index('    """Select upgrades maximizing')
j=s.index('    day = snapshot',i)
s=s[:i]+'''    """Rank patch choices by the expected risk avoided until the next window."""
'''+s[j:]
i=s.index('        other = []')
j=s.index('            key = (net',i)
s=s[:i]+'''        wait = min((weekday - day - 1) % 7 + 1 for weekday in deployment["windows"])
        def cost(adv, due):
            # Forecast only from facts visible on decision day.
            exploited = adv["exploited_day"] is not None and adv["exploited_day"] <= day
            severity = adv["severity"]
            age = max(0, day - adv["published_day"])
            risk = 10 if exploited else 1 + PROB * 9 * adv["likelihood"] / 1000 / (1 + age / 7)
            late = min(1, max(0, (HORIZON - 1 - (due - day)) / HORIZON))
            return severity * criticality * risk * (1 + 4 * late)
        exposed = [(advisories[e["advisory_id"]],cost(advisories[e["advisory_id"]],e["fix_by"]))
                   for e in pair_exposures]
        other = [(a, cost(a, day + 7 if a["severity"] >= 90 else day + 30))
                 for a in advisories_by_package.get(package, ()) if a["advisory_id"] not in open_ids]
        best = None
        for target in versions:
            closed = [value for a, value in exposed if not _in_ranges(target, a["ranges"])]
            if not closed:
                continue
            new_cost = sum(value for a,value in other if _in_ranges(target, a["ranges"]))
            net = (sum(closed) - new_cost) * (1 + (wait - 1) * WINDOW)
'''+s[j:]
Path('trial.py').write_text(s+"\nPROB, HORIZON, WINDOW = 0.6, 5, 0.06\n")

