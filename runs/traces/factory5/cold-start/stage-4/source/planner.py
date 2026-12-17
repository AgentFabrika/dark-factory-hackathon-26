def _run(state, order, newest):
    pick = state["select"]
    while True:
        moved = False
        for row in order:
            flag = newest(row) if callable(newest) else newest
            if pick(row, newest=flag):
                moved = True
        if moved:
            continue
        for row in order:
            flag = newest(row) if callable(newest) else newest
            if pick(row, bundle=True, newest=flag):
                moved = True
                break
        if not moved:
            return state["result"]


def choose(day, slots, state, reference=False):
    rows = state["options"]
    if reference:
        order = sorted(
            rows,
            key=lambda r: (-r["weight"], r["deployment_id"], r["advisory_id"]),
        )
        return _run(state, order, False)

    # Attribute a deployment's gain only to the release that closes it.
    # Each plain package consumes a slot independently. Reuse the stage 2
    # grouping idea for shared slots, then recheck every dependency edge.
    groups, local = {}, {}
    for row in rows:
        eco, name = row['ecosystem'], row['package']
        if eco == 'plain':
            local.setdefault((row['deployment_id'], name), []).append(row)
            continue
        for pos, target in enumerate(row['targets']):
            group = groups.setdefault((eco, name, target), [0, {}, 0])
            group[0] += row['weight']
            group[1].setdefault(row['deployment_id'], row)
            group[2] += pos

    candidates, cache = [], {}
    for (eco, name, version), (gain, members, penalty) in groups.items():
        candidates.append((-gain, -len(members), penalty, eco, name, version, members))

    for (did, name), members in local.items():
        key = tuple((row['weight'], tuple(row['targets'])) for row in members)
        if key not in cache:
            scores = {}
            for weight, targets in key:
                for pos, target in enumerate(targets):
                    score = scores.setdefault(target, [0, 0, 0])
                    score[0] -= weight
                    score[1] -= 1
                    score[2] += pos
            cache[key] = min((*score, target) for target, score in scores.items())
        gain, count, penalty, version = cache[key]
        row = next(r for r in members if version in r['targets'])
        candidates.append((gain, count, penalty, 'plain', name, version, {did: row}))

    pick = state['select']
    for *_, version, members in sorted(candidates, key=lambda c: c[:6]):
        for row in members.values():
            pick(row, target=version)

    order = sorted(rows, key=lambda r: (-r['weight'], r['deployment_id'], r['advisory_id']))
    return _run(state, order, False)
