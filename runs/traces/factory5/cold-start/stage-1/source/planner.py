import bisect

def _vt(v):
    a, b, c = v.split(".")
    return (int(a), int(b), int(c))

def _vstr(t):
    return f"{t[0]}.{t[1]}.{t[2]}"

def _merge_ranges(ranges):
    iv = []
    for r in ranges:
        lo = (0, 0, 0) if r.get("introduced") is None else _vt(r["introduced"])
        hi = None if r.get("fixed") is None else _vt(r["fixed"])
        iv.append((lo, hi))
    iv.sort(key=lambda x: x[0])
    out = []
    for lo, hi in iv:
        if out:
            plo, phi = out[-1]
            if phi is None or lo <= phi:
                if phi is None or hi is None:
                    out[-1] = (plo, None)
                elif hi > phi:
                    out[-1] = (plo, hi)
                continue
        out.append((lo, hi))
    return out

def _closing_oldest(versions, curr, merged):
    i = bisect.bisect_right(versions, curr)
    n = len(versions)
    while i < n:
        v = versions[i]
        hit = None
        for lo, hi in merged:
            if v < lo:
                break
            if hi is None or v < hi:
                hit = (lo, hi)
                break
        if hit is None:
            return i
        hi = hit[1]
        if hi is None:
            return None
        i = bisect.bisect_left(versions, hi, i + 1)
    return None

def _weight(day, crit, sev, exploited_day, fix_by):
    w = crit * sev
    if exploited_day is not None and exploited_day <= day:
        w *= 10
    if day > fix_by:
        w *= 5
    return w

def _benefit(day, crit, sev, exploited_day, fix_by):
    end = day + 90
    pts = [day, end]
    if exploited_day is not None and day < exploited_day < end:
        pts.append(exploited_day)
    b = fix_by + 1
    if day < b < end:
        pts.append(b)
    pts.sort()
    base = crit * sev
    total = 0
    for i in range(len(pts) - 1):
        a, z = pts[i], pts[i + 1]
        if a >= z:
            continue
        f = 10 if exploited_day is not None and exploited_day <= a else 1
        if a > fix_by:
            f *= 5
        total += (z - a) * base * f
    return total

def _indexes(state):
    deps = {}
    for d in state.get("deployments", []):
        pkgs = {p["package"]: _vt(p["version"]) for p in d.get("packages", [])}
        deps[d["deployment_id"]] = {
            "criticality": d["criticality"],
            "windows": set(d.get("windows", [])),
            "pkgs": pkgs,
        }
    advs = {}
    for a in state.get("advisories", []):
        advs[a["advisory_id"]] = {
            "package": a["package"],
            "severity": a["severity"],
            "exploited_day": a.get("exploited_day"),
            "merged": _merge_ranges(a.get("ranges", [])),
        }
    rels = {}
    for r in state.get("releases", []):
        rels.setdefault(r["package"], set()).add(_vt(r["version"]))
    for p in rels:
        rels[p] = sorted(rels[p])
    return deps, advs, rels

def _reference(day, slots, state):
    if slots <= 0:
        return []
    deps, advs, rels = _indexes(state)
    wd = day % 7
    cache = {}
    entries = []
    for e in state.get("exposures", []):
        did = e["deployment_id"]
        aid = e["advisory_id"]
        pkg = e["package"]
        dep = deps.get(did)
        if not dep or wd not in dep["windows"]:
            continue
        curr = dep["pkgs"].get(pkg)
        if curr is None:
            continue
        adv = advs.get(aid)
        if not adv:
            continue
        vs = rels.get(pkg)
        if not vs:
            continue
        key = (aid, pkg, curr)
        if key in cache:
            ci = cache[key]
        else:
            ci = _closing_oldest(vs, curr, adv["merged"])
            cache[key] = ci
        if ci is None:
            continue
        w = _weight(day, dep["criticality"], adv["severity"], adv["exploited_day"], e["fix_by"])
        entries.append((-w, did, aid, pkg, ci))
    entries.sort(key=lambda x: (x[0], x[1], x[2]))
    used = set()
    out = []
    for _, did, aid, pkg, ci in entries:
        if len(out) >= slots:
            break
        k = (did, pkg)
        if k in used:
            continue
        used.add(k)
        out.append({"deployment_id": did, "package": pkg, "version": _vstr(rels[pkg][ci])})
    return out

def _optimized(day, slots, state):
    if slots <= 0:
        return []
    deps, advs, rels = _indexes(state)
    wd = day % 7
    groups = {}
    for e in state.get("exposures", []):
        did = e["deployment_id"]
        pkg = e["package"]
        dep = deps.get(did)
        if not dep or wd not in dep["windows"]:
            continue
        curr = dep["pkgs"].get(pkg)
        if curr is None:
            continue
        adv = advs.get(e["advisory_id"])
        if not adv or not rels.get(pkg):
            continue
        b = _benefit(day, dep["criticality"], adv["severity"], adv["exploited_day"], e["fix_by"])
        groups.setdefault((did, pkg), []).append((b, adv["merged"]))
    options = []
    for (did, pkg), items in groups.items():
        curr = deps[did]["pkgs"][pkg]
        vs = rels[pkg]
        cand = vs[bisect.bisect_right(vs, curr):]
        n = len(cand)
        if n == 0:
            continue
        dw = [0] * (n + 1)
        dc = [0] * (n + 1)
        total_w = 0
        total_c = len(items)
        for b, merged in items:
            total_w += b
            for lo, hi in merged:
                l = bisect.bisect_left(cand, lo)
                r = n if hi is None else bisect.bisect_left(cand, hi)
                if l < r:
                    dw[l] += b
                    dw[r] -= b
                    dc[l] += 1
                    dc[r] -= 1
        cw = cc = 0
        best = None
        for i in range(n):
            cw += dw[i]
            cc += dc[i]
            if total_c - cc <= 0:
                continue
            benefit = total_w - cw
            if best is None or benefit > best[0]:
                best = (benefit, i)
        if best is not None:
            options.append((-best[0], did, pkg, _vstr(cand[best[1]])))
    options.sort(key=lambda x: (x[0], x[1], x[2]))
    return [
        {"deployment_id": did, "package": pkg, "version": ver}
        for _, did, pkg, ver in options[:slots]
    ]

def choose(day: int, slots: int, state: dict, reference: bool = False) -> list[dict]:
    if reference:
        return _reference(day, slots, state)
    return _optimized(day, slots, state)
