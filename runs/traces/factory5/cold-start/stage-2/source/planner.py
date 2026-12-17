def _cap(unit, version):
    dep, eco, pkg = unit
    if eco == "plain":
        return ("plain", dep, pkg)
    return (eco, pkg, version)


def choose(day, slots, state, reference=False):
    options = state.get("options", [])

    if reference:
        used = set()
        paid = set()
        out = []
        ordered = sorted(
            options,
            key=lambda o: (-o["weight"], o["deployment_id"], o["advisory_id"]),
        )
        for o in ordered:
            unit = (o["deployment_id"], o["ecosystem"], o["package"])
            if unit in used:
                continue
            for v in o.get("targets", ()):
                k = _cap(unit, v)
                if k in paid or len(paid) < slots:
                    paid.add(k)
                    used.add(unit)
                    out.append({
                        "deployment_id": o["deployment_id"],
                        "ecosystem": o["ecosystem"],
                        "package": o["package"],
                        "version": v,
                    })
                    break
        return out

    units = {}
    for o in options:
        unit = (o["deployment_id"], o["ecosystem"], o["package"])
        units.setdefault(unit, []).append(o)

    udata, memo = {}, {}
    for unit, os in units.items():
        key = tuple((o['weight'], o['exploited'], tuple(o['targets'])) for o in os)
        if key in memo:
            udata[unit] = memo[key]
            continue
        vm = {}
        for o in os:
            w = o.get("weight", 0)
            ex = 1 if o.get("exploited") else 0
            for pos, v in enumerate(o.get("targets", ())):
                d = vm.setdefault(v, [0, 0, 0, 0])
                d[0] += w
                d[1] += ex
                d[2] += 1
                d[3] += pos
        if vm:
            udata[unit] = memo[key] = vm

    used = set()
    paid = set()
    out = []

    def add(unit, v):
        used.add(unit)
        out.append({
            "deployment_id": unit[0],
            "ecosystem": unit[1],
            "package": unit[2],
            "version": v,
        })

    # The contribution of each unit is fixed until another target wins it.
    # Recompute only the leading group, since all its scores can only fall.
    import heapq
    groups = {}
    for unit, vm in udata.items():
        if unit[1] == "plain":
            vs = [max(vm, key=lambda v: (vm[v][0], vm[v][1], vm[v][2], -vm[v][3]))]
        else:
            vs = vm
        for v in vs:
            k = _cap(unit, v)
            groups.setdefault(k, []).append((unit, v))

    def rank(k):
        w = x = c = p = 0
        for unit, v in groups[k]:
            if unit in used:
                continue
            a, b, d, e = udata[unit][v]
            w += a
            x += b
            c += d
            p += e
        return (-w, -x, -c, p, str(k), k)

    queue = [rank(k) for k in groups]
    heapq.heapify(queue)
    while queue and len(paid) < slots:
        top = heapq.heappop(queue)
        k = top[-1]
        now = rank(k)
        if now[2] == 0:
            continue
        if now != top:
            heapq.heappush(queue, now)
            continue
        paid.add(k)
        for unit, v in groups[k]:
            if unit not in used:
                add(unit, v)

    for unit, vm in udata.items():
        if unit in used or unit[1] == "plain":
            continue
        eco, pkg = unit[1], unit[2]
        best_v = None
        best_score = None
        for v, d in vm.items():
            if (eco, pkg, v) not in paid:
                continue
            score = (d[0], d[1], d[2], -d[3])
            if (
                best_score is None
                or score > best_score
                or (score == best_score and str(v) < str(best_v))
            ):
                best_score = score
                best_v = v
        if best_v is not None:
            add(unit, best_v)

    return out
