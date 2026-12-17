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

    dep = {}
    tgt = {}
    for r in rows:
        d = r.get("deployment_id")
        dep[d] = dep.get(d, 0) + 1
        for t in r.get("targets") or ():
            k = str(t)
            tgt[k] = tgt.get(k, 0) + 1

    shared = {}
    for r in rows:
        d = r.get("deployment_id")
        targets = r.get("targets") or ()
        shared[id(r)] = (
            dep.get(d, 1) - 1
            + sum(tgt.get(str(t), 1) - 1 for t in targets)
        )

    def rank(r):
        w = r.get("weight", 0)
        urgent = int(bool(r.get("exploited"))) + int(bool(r.get("overdue")))
        value = w * (1 + 0.5 * shared[id(r)] + 0.15 * urgent)
        return (
            -value,
            -w,
            -urgent,
            str(r.get("deployment_id", "")),
            str(r.get("advisory_id", "")),
        )

    order = sorted(rows, key=rank)
    return _run(state, order, lambda r: shared[id(r)] == 0)
