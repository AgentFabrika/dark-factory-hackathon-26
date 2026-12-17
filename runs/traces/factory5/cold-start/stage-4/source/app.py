import copy, functools, hashlib, json, os, re, sqlite3, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import planner

STAGE = 4
lock = threading.RLock()


class ApiError(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code


def error(status, code):
    return (status, {"error": {"code": code, "message": code}})


def fail(status, code):
    raise ApiError(status, code)


def require(condition, status=422, code="validation_failed"):
    if not condition:
        raise ApiError(status, code)


def integer(x, lo=0, hi=None):
    if isinstance(x, bool) or not isinstance(x, int):
        return False
    if x < lo:
        return False
    if hi is not None and x > hi:
        return False
    return True


def token(x):
    return isinstance(x, str) and len(x) > 0


def ident(x):
    return isinstance(x, str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,64}", x) is not None


def pkg(x):
    return isinstance(x, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", x) is not None


def fields(obj, required, optional=""):
    require(isinstance(obj, dict))
    req = set(required.split()) if required else set()
    opt = set(optional.split()) if optional else set()
    keys = set(obj.keys())
    require(keys <= (req | opt))
    require(req <= keys)


def ver(text, eco="plain"):
    require(isinstance(text, str) and len(text) <= 64)
    if eco == "plain":
        return _ver_plain(text)
    if eco == "wren":
        return _ver_wren(text)
    if eco == "heron":
        return _ver_heron(text)
    if eco == "crane":
        return _ver_crane(text)
    require(False)


@functools.lru_cache(maxsize=8192)
def _ver_plain(text):
    n = r"(?:0|[1-9][0-9]{0,8})"
    m = re.fullmatch(rf"({n})\.({n})\.({n})", text)
    require(m is not None)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


@functools.lru_cache(maxsize=8192)
def _ver_wren(text):
    n = r"(?:0|[1-9][0-9]{0,8})"
    pat = rf"({n})\.({n})\.({n})(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    m = re.fullmatch(pat, text)
    require(m is not None)

    pre = m.group(4)
    if pre is None:
        pre_key = (1,)
    else:
        ids = []
        for ident in pre.split("."):
            if all("0" <= c <= "9" for c in ident):
                require(re.fullmatch(r"0|[1-9][0-9]{0,8}", ident) is not None)
                ids.append((1, int(ident)))
            else:
                ids.append((0, ident))
        pre_key = (0, tuple(ids))

    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), pre_key)


@functools.lru_cache(maxsize=8192)
def _ver_heron(text):
    n = r"(?:0|[1-9][0-9]{0,8})"
    pat = rf"(?:({n})!)?({n}(?:\.{n}){{0,4}})(?:(rc|a|b)({n})|\.(post|dev)({n}))?"
    m = re.fullmatch(pat, text)
    require(m is not None)

    epoch = int(m.group(1)) if m.group(1) is not None else 0
    release = tuple(int(x) for x in m.group(2).split("."))
    release = release + (0,) * (5 - len(release))

    if m.group(3) is not None:
        kind = m.group(3)
        suffix_num = int(m.group(4))
        rank = {"a": 1, "b": 2, "rc": 3}[kind]
    elif m.group(5) is not None:
        kind = m.group(5)
        suffix_num = int(m.group(6))
        rank = 0 if kind == "dev" else 5
    else:
        rank = 4
        suffix_num = 0

    return (epoch, release, rank, suffix_num)


@functools.lru_cache(maxsize=8192)
def _ver_crane(text):
    pat = r"(?:([0-9]+):)?([0-9][0-9A-Za-z.+~]*)(?:-([0-9A-Za-z.+~]+))?"
    m = re.fullmatch(pat, text)
    require(m is not None)

    ep = m.group(1)
    if ep is None:
        epoch = 0
    else:
        require(re.fullmatch(r"0|[1-9][0-9]{0,8}", ep) is not None)
        epoch = int(ep)

    up = m.group(2)
    rev = m.group(3)
    require(re.search(r"[0-9]{10}", up) is None)

    if rev is None:
        rev = "0"
    else:
        require(re.search(r"[0-9]{10}", rev) is None)

    return (epoch, _crane_part(up), _crane_part(rev))


@functools.lru_cache(maxsize=8192)
def _crane_part(part):
    pairs = []
    i = 0
    ln = len(part)

    while i < ln:
        start = i
        while i < ln and not ("0" <= part[i] <= "9"):
            i += 1
        non_digits = part[start:i]

        start = i
        while i < ln and "0" <= part[i] <= "9":
            i += 1
        digits = part[start:i]

        weights = []
        for ch in non_digits:
            if ch == "~":
                weights.append(-1)
            elif ("A" <= ch <= "Z") or ("a" <= ch <= "z"):
                weights.append(ord(ch))
            elif ch == ".":
                weights.append(128)
            elif ch == "+":
                weights.append(129)
            else:
                require(False)
        weights.append(0)

        pairs.append((tuple(weights), int(digits) if digits else 0))

    default = ((0,), 0)
    pairs.append(default)
    return tuple(pairs)


def reset(b):
    require(isinstance(b, dict))
    fields(b, "teams deployments feed_token scanner_token ops_token")
    require(isinstance(b["teams"], list) and isinstance(b["deployments"], list))
    seen_ids = set()
    seen_tokens = set()
    teams = {}
    for t in b["teams"]:
        require(isinstance(t, dict))
        fields(t, "team_id token")
        require(ident(t["team_id"]) and token(t["token"]))
        require(t["team_id"] not in seen_ids and t["token"] not in seen_tokens)
        seen_ids.add(t["team_id"])
        seen_tokens.add(t["token"])
        teams[t["team_id"]] = t["token"]
    for k in ("feed_token", "scanner_token", "ops_token"):
        require(token(b[k]))
        require(b[k] not in seen_tokens)
        seen_tokens.add(b[k])
    deps = {}
    for d in b["deployments"]:
        require(isinstance(d, dict))
        fields(d, "deployment_id team_id criticality windows")
        require(ident(d["deployment_id"]) and ident(d["team_id"]))
        require(d["deployment_id"] not in seen_ids)
        require(d["team_id"] in teams)
        require(integer(d["criticality"], 1, 5))
        w = d["windows"]
        require(isinstance(w, list) and len(w) > 0)
        for x in w:
            require(integer(x, 0, 6))
        require(len(set(w)) == len(w))
        seen_ids.add(d["deployment_id"])
        deps[d["deployment_id"]] = {
            "deployment_id": d["deployment_id"],
            "team_id": d["team_id"],
            "criticality": d["criticality"],
            "windows": list(w),
            "packages": [],
            "last_scan_day": None,
        }
    return {
        "day": 0,
        "teams": teams,
        "feed_token": b["feed_token"],
        "scanner_token": b["scanner_token"],
        "ops_token": b["ops_token"],
        "used": set(seen_tokens),
        "deps": deps,
        "adv": {},
        "rel": {},
        "exp": {},
        "plans": {}, "installed": {}, "yanks": set(), "freezes": [],
        "seq": 0, "scans": {}, "revisions": [], "acceptances": {},
    }

def _val_obj(x, required, optional=''):
    require(type(x) is dict)
    for k in x:
        require(type(k) is str)
    fields(x, required, optional)


def _val_int(x, lo=0, hi=None):
    require(type(x) is int)
    require(integer(x, lo, hi))
    return x




def _val_windows(x):
    require(type(x) is list)
    require(len(x) >= 1)
    seen = set()
    for w in x:
        _val_int(w, 0, 6)
        require(w not in seen)
        seen.add(w)




def _val_tokens(b):
    require(type(b) is dict)
    has_tid = 'team_id' in b
    has_role = 'role' in b
    require(has_tid != has_role)
    if has_tid:
        _val_obj(b, 'team_id token day')
        require(ident(b['team_id']))
    else:
        _val_obj(b, 'role token day')
        require(b['role'] in ('feed', 'scanner'))
    require(token(b['token']))
    _val_int(b['day'], 0)


ECOSYSTEMS = ('plain', 'wren', 'heron', 'crane')


def coords(p):
    return p.get('ecosystem', 'plain'), p['package']


def release_key(p):
    eco, name = coords(p)
    require(eco in ECOSYSTEMS and pkg(name))
    return eco, name, ver(p['version'], eco)


def check_ranges(ranges, eco):
    require(isinstance(ranges, list) and 1 <= len(ranges) <= 10)
    for r in ranges:
        fields(r, 'introduced fixed')
        lo, hi = r['introduced'], r['fixed']
        lo = None if lo is None else ver(lo, eco)
        hi = None if hi is None else ver(hi, eco)
        require(lo is None or hi is None or lo < hi)


def inside(value, r, eco):
    return ((r['introduced'] is None or value >= ver(r['introduced'], eco))
            and (r['fixed'] is None or value < ver(r['fixed'], eco)))


def affected(value, a):
    return any(inside(value, r, a['ecosystem']) for r in a['ranges'])


def validate(op, b, key):
    if op in ('releases', 'yanks'):
        fields(b, 'package version day', 'ecosystem requires' if op == 'releases' else 'ecosystem')
        eco, name, _ = release_key(b)
        reqs = b.get('requires', [])
        require(isinstance(reqs, list) and len(reqs) <= 10)
        used = {name}
        for req in reqs:
            fields(req, 'package range')
            require(pkg(req['package']) and req['package'] not in used)
            check_ranges([req['range']], eco)
            used.add(req['package'])
    elif op == 'advisories':
        fields(b, 'advisory_id package ranges severity likelihood day', 'ecosystem')
        eco, name = coords(b)
        require(eco in ECOSYSTEMS and pkg(name) and ident(b['advisory_id']))
        check_ranges(b['ranges'], eco)
        _val_int(b['severity'], 0, 100)
        _val_int(b['likelihood'], 0, 1000)
    elif op == 'scans':
        fields(b, 'day packages')
        require(isinstance(b['packages'], list))
        seen = set()
        for p in b['packages']:
            fields(p, 'package version', 'ecosystem')
            pair = release_key(p)[:2]
            require(pair not in seen)
            seen.add(pair)
    elif op == 'freezes':
        fields(b, 'day deployment_id from until')
        require(ident(b['deployment_id']))
        _val_int(b['until'], _val_int(b['from'], _val_int(b['day'])))
    elif op == 'exploited':
        fields(b, 'day', 'since')
        if 'since' in b:
            _val_int(b['since'], 0, _val_int(b['day']))
    elif op == 'withdrawal':
        fields(b, 'day')
    elif op == 'amendments':
        fields(b, 'day', 'ranges severity')
        require('severity' in b or 'ranges' in b)
        if 'severity' in b:
            _val_int(b['severity'], 0, 100)
        if 'ranges' in b:
            check_ranges(b['ranges'], s['adv'][key]['ecosystem'])
    elif op == 'acceptances':
        fields(b, 'deployment_id advisory_id day until')
        require(ident(b['deployment_id']) and ident(b['advisory_id']))
        _val_int(b['until'], _val_int(b['day']))
    elif op == 'tokens':
        _val_tokens(b)
    elif op == 'changes':
        fields(b, 'day', 'criticality windows')
        require('criticality' in b or 'windows' in b)
        if 'criticality' in b:
            _val_int(b['criticality'], 1, 5)
        if 'windows' in b:
            _val_windows(b['windows'])
    elif op == 'plans':
        fields(b, 'day slots')
        _val_int(b['slots'], 0, 1000)
    _val_int(b['day'])


def refresh(s, day, dep=None, aid=None):
    if dep is not None:
        installed = {coords(p): p['version'] for p in s['deps'][dep]['packages']}
        s['installed'][dep] = installed
        pairs = ((dep, k) for k in s['adv'])
    else:
        pairs = ((k, aid) for k in s['installed'])
    for did, a_id in pairs:
        a = s['adv'][a_id]
        v = s['installed'][did].get(coords(a))
        if v is not None and a['withdrawn_day'] is None and affected(ver(v, a['ecosystem']), a):
            s['exp'].setdefault((did, a_id), day)
        else:
            s['exp'].pop((did, a_id), None)


def exposures(s, day):
    if s.get('cached_day') == day:
        return s['cached_rows']
    rows, roots = [], {}
    for did, aid in sorted(s['exp']):
        a = s['adv'][aid]
        opened = s['exp'][did, aid]
        severity = a['severity']
        due = opened + (7 if severity >= 90 else 30 if severity >= 70 else 90 if severity >= 40 else 180)
        flag = a['exploited_day']
        row = dict(deployment_id=did, advisory_id=aid, ecosystem=a['ecosystem'],
                   package=a['package'], version=s['installed'][did][coords(a)],
                   opened_day=opened, fix_by=due, exploited=flag is not None and flag <= day,
                   overdue=day > due)
        until = s['acceptances'].get((did, aid))
        row['accepted_until'] = until if until is not None and until >= day else None
        if row['accepted_until'] is not None:
            row['overdue'] = False
        if did not in roots:
            roots[did] = via(s['installed'][did], dependencies(s, did))
        row['via'] = roots[did][coords(a)]
        rows.append(row)
    s['cached_day'], s['cached_rows'] = day, rows
    return rows


def weight(s, e):
    if e['accepted_until'] is not None:
        return 0
    a = s['adv'][e['advisory_id']]
    d = s['deps'][e['deployment_id']]
    return d['criticality'] * a['severity'] * (10 if e['exploited'] else 1) * (5 if e['overdue'] else 1)


def available(s, day):
    blocked = {f['deployment_id'] for f in s['freezes'] if f['from'] <= day <= f['until']}
    return {k for k, d in s['deps'].items() if day % 7 in d['windows'] and k not in blocked}


def options(s, day):
    eligible = available(s, day)
    releases = {}
    for k, r in s['rel'].items():
        if k not in s['yanks']:
            releases.setdefault(k[:2], []).append((k[2], r['version']))
    for group in releases.values():
        group.sort()
    out, cache = [], {}
    for e in exposures(s, day):
        did, aid = e['deployment_id'], e['advisory_id']
        if did not in eligible or e['accepted_until'] is not None:
            continue
        a = s['adv'][aid]
        v = ver(e['version'], e['ecosystem'])
        if (v, aid) not in cache:
            cache[v, aid] = [t for k, t in releases.get(coords(e), ()) if k > v and not affected(k, a)]
        if cache[v, aid]:
            out.append(dict(e, targets=cache[v, aid], weight=weight(s, e), severity=a['severity'],
                            criticality=s['deps'][did]['criticality']))
    return out



def via(installed, requirements):
    adj = {k: [] for k in installed}
    incoming = {k: set() for k in installed}
    for key in installed:
        eco, _ = key
        for dep in requirements.get(key, ()):
            target = (eco, dep)
            if target in installed:
                adj[key].append(target)
                if target != key:
                    incoming[target].add(key)

    tops = [k for k in installed if not incoming[k]]
    reached = {k: set() for k in installed}

    for root in tops:
        stack = [root]
        seen = set()
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            reached[node].add(root[1])
            stack.extend(adj[node])

    return {k: sorted(v) for k, v in reached.items()}


def dependencies(s, did):
    installed = s['installed'][did]
    return {pair: [q['package'] for q in s['rel'][(*pair, ver(v, pair[0]))]['requires']]
            for pair, v in installed.items()}


def plan_state(s, day, slots):
    rows = options(s, day)
    result = []
    paid, fixed = set(), {}
    groups = {}
    for rk, release in s['rel'].items():
        if rk not in s['yanks']:
            groups.setdefault(rk[:2], []).append((rk[2], release['version']))
    for group in groups.values():
        group.sort()
    constrained = {rk[0] for rk, r in s['rel'].items() if r['requires']}
    catalogs = {}

    def slot(did, eco, name, v):
        return (did, name) if eco == 'plain' else (eco, name, v)

    def bundles(did, eco, focus, targets, bundle, newest):
        address = did, eco
        current = fixed.setdefault(address, {})
        if focus in current:
            return None
        budget = slots - len(paid)
        if budget == 0 and eco == 'plain':
            return None
        if address not in catalogs:
            catalogs[address] = {p: v for (e, p), v in s['installed'][did].items() if e == eco}
        base = catalogs[address]

        def conflict(extra):
            if eco not in constrained:
                return None
            after = {**base, **current, **extra}
            for name, v in after.items():
                for req in s['rel'][eco, name, ver(v, eco)]['requires']:
                    other = req['package']
                    if name not in extra and other not in extra:
                        continue
                    if other in after and inside(ver(after[other], eco), req['range'], eco):
                        continue
                    # If both ends were chosen, this branch has no completion.
                    if name in extra:
                        return other
                    return name
            return None

        # Breadth first by number of new upgrades. Only a conflicting endpoint
        # can repair a violated edge. Both directions and cycles are checked.
        queue = [{focus: t} for t in (reversed(targets) if newest else targets)]
        for extra in queue:
            if sum(slot(did, eco, k, t) not in paid for k, t in extra.items()) > budget:
                continue
            name = conflict(extra)
            if name is None:
                return extra
            if not bundle or name in extra or name in current or name not in base:
                continue
            older = ver(base[name], eco)
            for k, t in groups.get((eco, name), ()):
                if k > older:
                    queue.append({**extra, name: t})
        return None

    def select(row, bundle=False, newest=False, target=None):
        did, eco, name = row['deployment_id'], row['ecosystem'], row['package']
        if target is not None and target not in row['targets']:
            return False
        moves = bundles(did, eco, name, [target] if target is not None else row['targets'], bundle, newest)
        if not moves:
            return False
        fixed[did, eco].update(moves)
        for package, v in moves.items():
            paid.add(slot(did, eco, package, v))
            result.append(dict(deployment_id=did, ecosystem=eco, package=package, version=v))
        return True

    return dict(options=rows, result=result, select=select)


def project(s, day, events):
    # Project only version changes. Each currently open pair walks its two
    # timelines backwards to the first moment of continuous coverage.
    view = reset(seed_state)
    view.update(day=day, rel=s['rel'])
    runs, revisions = {}, {}
    for seq, (op, key, b) in enumerate(events):
        moment = (b['day'], seq)
        if op == 'scans':
            packages = [dict(p, ecosystem=coords(p)[0]) for p in b['packages']]
            view['deps'][key].update(last_scan_day=b['day'], packages=sorted(packages, key=coords))
            old = view['installed'].get(key, {})
            now = {coords(p): p['version'] for p in packages}
            for pair in old.keys() | now.keys():
                if old.get(pair) != now.get(pair):
                    runs.setdefault((key, pair), []).append((moment, now.get(pair)))
            view['installed'][key] = now
        elif op == 'changes':
            for attr in ('criticality', 'windows'):
                if attr in b:
                    view['deps'][key][attr] = b[attr]
        elif op == 'advisories':
            aid = b['advisory_id']
            a = dict(b, ecosystem=coords(b)[0], exploited_day=None)
            view['adv'][aid] = a
            revisions[aid] = [(moment, a)]
        elif op == 'exploited':
            view['adv'][key]['exploited_day'] = b.get('since', b['day'])
        elif op == 'acceptances':
            pair = b['deployment_id'], b['advisory_id']
            view['acceptances'][pair] = max(b['until'], view['acceptances'].get(pair, -1))
        elif op in ('amendments', 'withdrawal'):
            a = dict(view['adv'][key])
            if op == 'withdrawal':
                a['withdrawn_day'] = b['day']
            else:
                for attr in ('ranges', 'severity'):
                    if attr in b:
                        a[attr] = b[attr]
            view['adv'][key] = a
            revisions[key].append((moment, a))
    by_package = {}
    for aid, a in view['adv'].items():
        if a.get('withdrawn_day') is None:
            by_package.setdefault(coords(a), []).append(aid)
    for did, installed in view['installed'].items():
        for pair in installed:
            for aid in by_package.get(pair, ()):
                scans, changes = runs[did, pair], revisions[aid]
                j, k = len(scans)-1, len(changes)-1
                opening = None
                while j >= 0 and k >= 0:
                    scan, version = scans[j]
                    revision, a = changes[k]
                    if version is None or not affected(ver(version, pair[0]), a):
                        break
                    opening = max(scan, revision)[0]
                    if scan > revision:
                        j -= 1
                    else:
                        k -= 1
                if opening is not None:
                    view['exp'][did, aid] = opening
    return view


def cutoff(history, as_of, known):
    selected = []
    for op, key, b in history:
        day = b['day']
        if day > known:
            break
        if day <= as_of:
            selected.append((op, key, b))
        elif op == 'exploited' and b.get('since', day) <= as_of:
            selected.append((op, key, b))
    return sorted(selected, key=lambda item: item[2]['day'])


def historical(s, q):
    if 'as_of' not in q:
        require('known' not in q)
        return s
    floor = s.get('floor', 0)

    def query_day(text, lo):
        require(len(text) <= 4300 and re.fullmatch('[0-9]+', text))
        index = int(text)
        require(lo <= index <= s['day'])
        return index

    day = query_day(q['as_of'], floor)
    known = query_day(q['known'], day) if 'known' in q else s['day']
    if day == s['day']:
        return s
    if (day, known) in s.get('views', {}):
        return s['views'][day, known]
    view = project(s, day, cutoff(history, day, known))
    views = s.setdefault('views', {})
    if len(views) >= 3:
        del views[next(iter(views))]
    views[day, known] = view
    return view


def update_advisory(s, day, aid, record):
    s['adv'][aid] = record
    s['seq'] += 1
    s['revisions'].append((day, s['seq'], aid, record))
    refresh(s, day, aid=aid)


def scan_backfill(s, did):
    # Replay only the affected deployment, preserving acceptance order on ties.
    records = {}
    installed = {}
    opened = {}
    events = s['revisions'] + s['scans'][did]

    def update(aid, a, day):
        version = installed.get(coords(a))
        if (version is not None and a['withdrawn_day'] is None
                and affected(ver(version, a['ecosystem']), a)):
            opened.setdefault(aid, day)
        else:
            opened.pop(aid, None)

    for day, _, aid, data in sorted(events):
        if aid is None:
            installed = {coords(p): p['version'] for p in data}
            for k, a in records.items():
                update(k, a, day)
        else:
            records[aid] = data
            update(aid, data, day)
    for aid in records:
        s['exp'].pop((did, aid), None)
    s['exp'].update({(did, aid): first for aid, first in opened.items()})
    s['installed'][did] = installed
    latest = max(s['scans'][did])
    s['deps'][did].update(packages=latest[3], last_scan_day=latest[0])




def read_api(s, op, key, q, team):
    q = q or {}
    if op in ('deployment', 'summary'):
        s = historical(s, q)
    deps = s.get('deps', {})
    advs = s.get('adv', {})
    day = s.get('day', 0)
    if op == 'summary':
        if team is not None:
            fail(403, 'forbidden')
        exps = exposures(s, day)
        return 200, dict(day=day, open_exposures=len(exps), overdue=sum(e['overdue'] for e in exps),
                         exploited_open=sum(e['exploited'] for e in exps), risk=sum(weight(s, e) for e in exps))

    if op == 'deployment':
        d = deps.get(key) if key is not None else None
        if d is None or not isinstance(d, dict):
            fail(404, 'not_found')
        if isinstance(d.get('deployment'), dict):
            d = d['deployment']
        if team is not None and d.get('team_id') != team:
            fail(404, 'not_found')
        resp = dict(d)


        return 200, {"deployment": resp}
    if op == 'advisory':
        if team is not None:
            fail(403, 'forbidden')
        a = advs.get(key) if key is not None else None
        if a is None or not isinstance(a, dict):
            fail(404, 'not_found')
        if isinstance(a.get('advisory'), dict):
            a = a['advisory']
        return 200, {"advisory": a}
    if op == 'exposures':
        raw_dep = q.get('deployment_id')
        if raw_dep is not None:
            d = deps.get(raw_dep)
            if d is None or not isinstance(d, dict):
                fail(404, 'not_found')
            if isinstance(d.get('deployment'), dict):
                d = d['deployment']
            if team is not None and d.get('team_id') != team:
                fail(404, 'not_found')
        raw_limit = q.get('limit')
        if raw_limit is None:
            limit = 100
        else:
            if not isinstance(raw_limit, str) or not re.fullmatch(r'[0-9]+', raw_limit):
                fail(422, 'validation_failed')
            try:
                limit = int(raw_limit)
            except ValueError:
                fail(422, 'validation_failed')
            require(integer(limit, 1, 500))
        raw_after = q.get('after')
        after = None
        if raw_after is not None:
            if not isinstance(raw_after, str):
                fail(422, 'validation_failed')
            parts = raw_after.split('/')
            require(len(parts) == 2 and ident(parts[0]) and ident(parts[1]))
            after = (parts[0], parts[1])
        s = historical(s, q)
        exps = exposures(s, s['day'])
        if 'ecosystem' in q:
            require(q['ecosystem'] in ECOSYSTEMS)
            exps = [e for e in exps if e['ecosystem'] == q['ecosystem']]
        if raw_dep is not None:
            exps = [e for e in exps if e['deployment_id'] == raw_dep]
        if team is not None:
            scoped = []
            for e in exps:
                d = deps.get(e['deployment_id'])
                if isinstance(d, dict) and isinstance(d.get('deployment'), dict):
                    d = d['deployment']
                if isinstance(d, dict) and d.get('team_id') == team:
                    scoped.append(e)
            exps = scoped
        if after is not None:
            exps = [e for e in exps if (e['deployment_id'], e['advisory_id']) > after]
        has_more = len(exps) > limit
        return 200, {"exposures": exps[:limit], "has_more": has_more}
    fail(404, 'not_found')

def apply(s, op, key, b):
    day = b["day"]
    s.pop("cached_day", None)
    s.pop('views', None)

    if op == "tokens":
        role = b.get("role")
        tok = b.get("token")
        if role is None:
            role = "team"
        active = set(s["teams"].values()) | s["used"]
        for name in ("feed_token", "scanner_token", "ops_token"):
            val = s.get(name)
            if val is not None:
                active.add(val)
        if tok in active:
            fail(409, "token_taken")
        if role == "team":
            tid = b["team_id"]
            if tid not in s["teams"]:
                fail(404, "not_found")
            old = s["teams"][tid]
            if old is not None:
                s["used"].add(old)
            s["teams"][tid] = tok
            return 200, {"token": {"team_id": tid, "day": day}}
        old = s.get(role + "_token")
        if old is not None:
            s["used"].add(old)
        s[role + "_token"] = tok
        return 200, {"token": {"role": role, "day": day}}

    if op == "releases":
        rk = release_key(b)
        require(rk not in s["rel"], 409, "already_released")
        rec = dict(b, ecosystem=rk[0], requires=b.get('requires', []))
        s["rel"][rk] = rec
        return 201, {"release": rec}

    if op == "yanks":
        rk = release_key(b)
        require(rk in s['rel'], 409, 'unknown_release')
        require(rk not in s['yanks'], 409, 'already_yanked')
        s['yanks'].add(rk)
        return 200, {'yank': dict(b, ecosystem=rk[0], version=s['rel'][rk]['version'])}

    if op == "freezes":
        s['freezes'].append(b)
        return 201, {'freeze': b}

    if op == "advisories":
        aid = b["advisory_id"]
        if aid in s["adv"]:
            fail(409, "already_exists")
        rec = {
            "advisory_id": aid,
            "package": b["package"],
            "ranges": copy.deepcopy(b["ranges"]),
            "severity": b["severity"],
            "likelihood": b["likelihood"],
            "published_day": day, "ecosystem": coords(b)[0],
            "exploited_day": None, "amended_day": None, "withdrawn_day": None,
        }
        update_advisory(s, day, aid, rec)
        return 201, {"advisory": rec}

    if op in ("exploited", "amendments", "withdrawal"):
        rec = dict(s["adv"][key])
        require(rec["withdrawn_day"] is None, 409, "withdrawn")
        if op == "exploited":
            require(rec["exploited_day"] is None, 409, "already_exploited")
            since = b.get("since", day)
            require(since >= rec["published_day"], 409, "before_publication")
            rec["exploited_day"] = since
            s["adv"][key] = rec
        else:
            if op == "withdrawal":
                rec["withdrawn_day"] = day
            else:
                rec["amended_day"] = day
                for k in ("ranges", "severity"):
                    if k in b:
                        rec[k] = b[k]
            update_advisory(s, day, key, rec)
        return 200, {"advisory": rec}

    if op == "acceptances":
        pair = (b['deployment_id'], b['advisory_id'])
        s['acceptances'][pair] = max(s['acceptances'].get(pair, -1), b['until'])
        return 201, {"acceptance": {"deployment_id": pair[0], "advisory_id": pair[1],
                                    "from": day, "until": b["until"]}}

    if op == "scans":
        pkgs = []
        for p in b["packages"]:
            rk = release_key(p)
            require(rk in s["rel"], 409, "unknown_release")
            pkgs.append(dict(p, ecosystem=rk[0]))
        pkgs.sort(key=coords)

        dep = s["deps"][key]
        s['seq'] += 1
        s['scans'].setdefault(key, []).append((day, s['seq'], None, pkgs))
        if day < s['day']:
            scan_backfill(s, key)
        else:
            dep["packages"] = pkgs
            dep["last_scan_day"] = day
            refresh(s, day, dep=key)
        return 200, {"deployment": dep}

    if op == "changes":
        if key not in s["deps"]:
            fail(404, "not_found")
        dep = s["deps"][key]
        if "criticality" in b:
            dep["criticality"] = b["criticality"]
        if "windows" in b:
            dep["windows"] = list(b["windows"])
        return 200, {"deployment": dep}

    if op == "plans":
        if day in s["plans"]:
            fail(409, "already_planned")
        upgrades = planner.choose(day, b['slots'], plan_state(s, day, b['slots']))
        plan = dict(day=day, slots=b['slots'], upgrades=upgrades)

        s["plans"][day] = plan
        return 201, {"plan": plan}

    fail(404, "not_found")

directory = os.getenv("EXPOSURE_DATA_DIR", ".")
os.makedirs(directory, exist_ok=True)
db = sqlite3.connect(os.path.join(directory, "state.sqlite3"), check_same_thread=False)
db.execute("PRAGMA journal_mode=WAL")
db.execute("PRAGMA synchronous=FULL")
db.execute("CREATE TABLE IF NOT EXISTS log(entry TEXT NOT NULL)")
s, seed_state = None, None
memo, history, journal = {}, [], []


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def store(op, key, b, caller, idem, path, status, response):
    row = [op, key, b, caller, idem, path, status, response]
    with db:
        db.execute("INSERT INTO log VALUES (?)", (encode(row),))
    journal.append(row)
    memo[caller, idem] = (path, b, status, response)
    if status in (200, 201):
        history.append((op, key, b))
        s['day'] = max(s['day'], b['day'])


def snapshot():
    doc = dict(stage=STAGE, reset=seed_state, journal=journal, floor=s.get('floor', 0))
    doc['digest'] = hashlib.sha256(encode(doc).encode()).hexdigest()
    return doc


def reconstruct(body, rows):
    state = reset(body)
    saved, accepted = {}, []
    for op, key, b, caller, idem, path, status, response in rows:
        saved[caller, idem] = (path, b, status, response)
        if status not in (200, 201):
            continue
        if op == 'plans':
            state['plans'][b['day']] = response['plan']
        else:
            apply(state, op, key, b)
        accepted.append((op, key, b))
        state['day'] = max(state['day'], b['day'])
    return state, saved, accepted


def restore(doc, is_import, boot=False):
    global s, memo, history, seed_state, journal
    try:
        if is_import:
            if not boot:
                fields(doc,'stage reset journal digest','floor')
                require(type(doc['stage']) is int and doc['stage'] in (STAGE, max(1, STAGE-1)))
                header = {k:v for k,v in doc.items() if k != 'digest'}
                require(doc['digest'] == hashlib.sha256(encode(header).encode()).hexdigest())
            body, rows = doc['reset'], doc['journal']
            require(isinstance(rows,list))
        else:
            body, rows = doc, []
        loaded = reconstruct(body, rows)
        floor = (doc.get('floor', 0) if boot or doc.get('stage') == STAGE else loaded[0]['day']) if is_import else 0
        require(integer(floor, 0, loaded[0]['day']))
        loaded[0]['floor'] = floor
    except (ApiError, TypeError, ValueError, IndexError, KeyError, AttributeError):
        fail(422,'validation_failed')
    if not boot:
        with db:
            db.execute("DELETE FROM log")
            db.executemany("INSERT INTO log VALUES (?)", ((encode(x),) for x in [dict(initial=body, floor=floor)]+rows))
    s, memo, history = loaded
    seed_state, journal = body, rows


def load_db():
    entries = [json.loads(v) for v, in db.execute("SELECT entry FROM log ORDER BY rowid")]
    if entries:
        restore(dict(reset=entries[0]['initial'], floor=entries[0]['floor'], journal=entries[1:]), True, True)

def _auth_header(headers, name):
    try:
        value = headers.get(name)
        if value is not None:
            return value
    except Exception:
        pass
    try:
        for key, value in headers.items():
            if isinstance(key, str) and key.lower() == name.lower():
                return value
    except Exception:
        pass
    return None


def _auth_identity(headers):
    raw = _auth_header(headers, 'Authorization')
    if not isinstance(raw, str) or not raw.startswith('Bearer '):
        fail(401, 'unauthenticated')
    tok = raw[7:]
    if not tok:
        fail(401, 'unauthenticated')
    if not isinstance(s, dict):
        fail(401, 'unauthenticated')
    if tok == s.get('feed_token'):
        return 'feed', None
    if tok == s.get('scanner_token'):
        return 'scanner', None
    if tok == s.get('ops_token'):
        return 'ops', None
    for team_id, team_token in s.get('teams', {}).items():
        if team_token == tok:
            return 'team', team_id
    fail(401, 'unauthenticated')


def _auth_route(method, path):
    seg = path.split('/') if isinstance(path, str) else []
    if method == 'POST':
        if path in ('/yanks', '/freezes', '/acceptances'):
            return 'write', path[1:], None
        if path == '/tokens':
            return 'write', 'tokens', None
        if path == '/releases':
            return 'write', 'releases', None
        if path == '/advisories':
            return 'write', 'advisories', None
        if path == '/plans':
            return 'write', 'plans', None
        if len(seg) == 4 and seg[2]:
            if seg[1] == 'advisories' and seg[3] in ('exploited', 'amendments', 'withdrawal'):
                return 'write', seg[3], seg[2]
            if seg[1] == 'deployments' and seg[3] == 'scans':
                return 'write', 'scans', seg[2]
            if seg[1] == 'deployments' and seg[3] == 'changes':
                return 'write', 'changes', seg[2]
    elif method == 'GET':
        if path == '/exposures':
            return 'read', 'exposures', None
        if path == '/summary':
            return 'read', 'summary', None
        if len(seg) == 3 and seg[2]:
            if seg[1] == 'advisories':
                return 'read', 'advisory', seg[2]
            if seg[1] == 'deployments':
                return 'read', 'deployment', seg[2]
    fail(404, 'not_found')


def _auth_allowed(op, role):
    if op in ('tokens', 'changes', 'plans', 'advisory', 'summary'):
        allowed = role == 'ops'
    elif op in ('releases', 'advisories', 'exploited', 'yanks', 'amendments', 'withdrawal'):
        allowed = role == 'feed'
    elif op == 'scans':
        allowed = role == 'scanner'
    elif op in ('deployment', 'exposures', 'freezes', 'acceptances'):
        allowed = role in ('ops', 'team')
    else:
        allowed = False
    if not allowed:
        fail(403, 'forbidden')


def _auth_check_id(key):
    if key is not None and not ident(key):
        fail(422, 'validation_failed')


def _auth_idem(headers):
    value = _auth_header(headers, 'Idempotency-Key')
    if not isinstance(value, str) or len(value) < 1 or len(value) > 200:
        fail(422, 'validation_failed')
    return value


def _auth_caller(role, team):
    if role == 'team':
        return 'team:' + team
    return role


def _auth_read(s, op, key, q, team):
    if op == 'deployment':
        dep = s.get('deps', {}).get(key)
        if dep is None:
            fail(404, 'not_found')
        if team is not None and dep.get('team_id') != team:
            fail(404, 'not_found')
    elif op == 'advisory':
        if key not in s.get('adv', {}):
            fail(404, 'not_found')
    return read_api(s, op, key, q, team)


def dispatch(method, path, q, headers, b):
    m = method.upper() if isinstance(method, str) else method

    if m == 'GET' and path == '/health':
        return 200, {'status': 'ok'}

    if m == 'POST' and path == '/_test/reset':
        restore(b, False)
        return 204, None

    if m == 'GET' and path == '/_test/export':
        return 200, snapshot()

    if m == 'POST' and path == '/_test/import':
        restore(b, True)
        return 204, None

    role, team = _auth_identity(headers)
    kind, op, key = _auth_route(m, path)
    _auth_allowed(op, role)
    _auth_check_id(key)
    if op in ('scans','changes','deployment') and key not in s['deps']:
        fail(404,'not_found')
    if op in ('exploited','advisory','amendments','withdrawal') and key not in s['adv']:
        fail(404,'not_found')

    if kind == 'read':
        return _auth_read(s, op, key, q, team)

    validate(op, b, key)
    idem = _auth_idem(headers)
    caller = _auth_caller(role, team)
    memo_key = (caller, idem)

    entry = memo.get(memo_key)
    if entry is not None:
        old_path, old_body, old_status, old_response = entry
        if old_path != path or old_body != b:
            fail(409, 'idempotency_key_reuse')
        return old_status, old_response

    try:
        earliest = max(s.get('floor', 0), s['day'] - 14) if op == 'scans' else s['day']
        if b['day'] < earliest:
            fail(409,'stale_time')
        if op in ('freezes', 'acceptances'):
            d = s['deps'].get(b['deployment_id'])
            require(d and (team is None or d['team_id'] == team), 404, 'not_found')
        if op == 'acceptances':
            require((b['deployment_id'], b['advisory_id']) in s['exp'], 409, 'not_exposed')
        status, response = apply(s, op, key, b)
        response = copy.deepcopy(response)
    except ApiError as exc:
        status, response = error(exc.status, exc.code)
        store(op, key, b, caller, idem, path, status, response)
        return status, response

    store(op, key, b, caller, idem, path, status, response)
    return status, response

DASHBOARD = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Operations Dashboard</title>
<style>
:root {
  color-scheme: light;
  --bg: #f3f5f8;
  --panel: #ffffff;
  --ink: #17212b;
  --muted: #5a6675;
  --line: #d9e0e8;
  --accent: #0b6bcb;
  --accent-dark: #08539e;
  --danger: #b42318;
  --danger-bg: #fff1f0;
  --warn: #9a5b00;
  --radius: 12px;
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  line-height: 1.45;
}
[hidden] { display: none !important; }
.app { max-width: 1040px; margin: 0 auto; padding: 16px; }
.top h1 { font-size: 1.5rem; margin: 0 0 4px; }
.sub { margin: 0 0 16px; color: var(--muted); font-size: 0.95rem; }
.panel {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 14px;
  margin-bottom: 14px;
  box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
}
label { display: block; font-weight: 600; font-size: 0.9rem; margin-bottom: 6px; }
.controls { display: flex; flex-wrap: wrap; gap: 8px; }
input[type="text"], select {
  font: inherit;
  color: inherit;
  background: #fff;
  border: 1px solid #b7c2cd;
  border-radius: 9px;
  padding: 10px 12px;
  min-height: 44px;
}
input[type="text"] { flex: 1 1 220px; min-width: 0; }
select { width: 100%; }
button {
  font: inherit;
  font-weight: 600;
  min-height: 44px;
  padding: 10px 16px;
  border-radius: 9px;
  border: 1px solid #b7c2cd;
  background: #fff;
  color: var(--ink);
  cursor: pointer;
}
button:hover { background: #eef3f8; }
button:focus-visible, input:focus-visible, select:focus-visible {
  outline: 3px solid #9cc6f5;
  outline-offset: 2px;
}
button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
button.primary:hover { background: var(--accent-dark); }
button:disabled { opacity: 0.6; cursor: wait; }
.error {
  margin-top: 10px;
  padding: 10px 12px;
  border-radius: 9px;
  background: var(--danger-bg);
  border: 1px solid #f3b8b2;
  color: var(--danger);
  font-weight: 600;
}
.filter { margin-bottom: 14px; }
.fleet { margin: 0; }
.summary {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 14px;
}
.stat {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.stat .label {
  font-size: 0.78rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--muted);
  font-weight: 700;
}
.stat .value {
  font-size: 1.45rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.exposures-panel h2 { margin: 0 0 2px; font-size: 1.1rem; }
.hint { margin: 0 0 12px; color: var(--muted); font-size: 0.88rem; }
.exposures { display: grid; gap: 10px; }
.exposure {
  display: flex;
  flex-direction: column;
  gap: 8px;
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 12px;
  background: #fbfcfd;
}
.package { font-weight: 700; overflow-wrap: anywhere; }
.meta { color: var(--muted); font-size: 0.86rem; }
.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  color: var(--ink);
  font-variant-numeric: tabular-nums;
}
.exposure-side {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.badge {
  display: inline-block;
  border-radius: 999px;
  padding: 3px 9px;
  font-size: 0.78rem;
  font-weight: 700;
  text-transform: lowercase;
}
.badge-open { background: #e8f1fb; color: #0b4f8a; }
.badge-overdue { background: #fff4df; color: var(--warn); }
.badge-exploited { background: #fde8e6; color: var(--danger); }
@media (min-width: 600px) {
  .app { padding: 24px; }
  .top h1 { font-size: 1.8rem; }
  .summary { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .exposure {
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
  }
  .exposure-main { flex: 1 1 auto; min-width: 0; }
  .exposure-side {
    flex: 0 0 auto;
    flex-direction: column;
    align-items: flex-end;
    gap: 6px;
  }
  select { width: auto; min-width: 220px; }
}
@media (min-width: 900px) {
  .summary { grid-template-columns: repeat(5, minmax(0, 1fr)); }
}
</style>
</head>
<body>
<main class="app">
  <header class="top">
    <h1>Fleet operations</h1>
    <p class="sub">Open exposures, overdue items, and exploited risk at a glance.</p>
  </header>

  <section class="panel auth" aria-label="Authentication">
    <label for="dashboard-token">Operations token</label>
    <div class="controls">
      <input id="dashboard-token" data-testid="dashboard-token" type="text" autocomplete="off" spellcheck="false" placeholder="Paste ops token">
      <button id="dashboard-open" data-testid="dashboard-open" type="button" class="primary">Open</button>
      <button id="dashboard-refresh" data-testid="dashboard-refresh" type="button">Refresh</button>
    </div>
    <div id="dashboard-error" data-testid="dashboard-error" class="error" role="alert" hidden></div>
  </section>

  <section class="panel filter" aria-label="Ecosystem filter">
    <label for="exposures-ecosystem">Ecosystem</label>
    <select id="exposures-ecosystem" data-testid="exposures-ecosystem">
      <option value="">All ecosystems</option>
      <option value="heron">heron</option>
      <option value="npm">npm</option>
      <option value="pypi">pypi</option>
      <option value="cargo">cargo</option>
    </select>
  </section>

  <section id="fleet" class="fleet" hidden>
    <section class="summary" aria-label="Summary">
      <article class="stat">
        <span class="label">Day</span>
        <span class="value" id="summary-day" data-testid="summary-day">0</span>
      </article>
      <article class="stat">
        <span class="label">Open exposures</span>
        <span class="value" id="summary-open-exposures" data-testid="summary-open-exposures">0</span>
      </article>
      <article class="stat">
        <span class="label">Overdue</span>
        <span class="value" id="summary-overdue" data-testid="summary-overdue">0</span>
      </article>
      <article class="stat">
        <span class="label">Exploited open</span>
        <span class="value" id="summary-exploited-open" data-testid="summary-exploited-open">0</span>
      </article>
      <article class="stat">
        <span class="label">Risk</span>
        <span class="value" id="summary-risk" data-testid="summary-risk">0</span>
      </article>
    </section>

    <section class="panel exposures-panel" aria-label="Exposures">
      <h2>Open exposures</h2>
      <p class="hint">First 50 matching exposures.</p>
      <div id="exposures" data-testid="exposures" class="exposures" role="list"></div>
    </section>
  </section>
</main>

<script>
(function () {
  'use strict';

  var tokenInput = document.getElementById('dashboard-token');
  var openBtn = document.getElementById('dashboard-open');
  var refreshBtn = document.getElementById('dashboard-refresh');
  var errorEl = document.getElementById('dashboard-error');
  var ecoSelect = document.getElementById('exposures-ecosystem');
  var fleetEl = document.getElementById('fleet');
  var exposuresEl = document.getElementById('exposures');

  var summaryEls = {
    day: document.getElementById('summary-day'),
    open: document.getElementById('summary-open-exposures'),
    overdue: document.getElementById('summary-overdue'),
    exploited: document.getElementById('summary-exploited-open'),
    risk: document.getElementById('summary-risk')
  };

  var opened = false;
  var loadSeq = 0;
  var exposureSeq = 0;

  function hideError() {
    errorEl.hidden = true;
    errorEl.textContent = '';
  }

  function pick(obj, keys, fallback) {
    if (obj && typeof obj === 'object') {
      for (var i = 0; i < keys.length; i++) {
        var value = obj[keys[i]];
        if (value !== undefined && value !== null) {
          return value;
        }
      }
    }
    return fallback;
  }

  function asIntText(value) {
    if (value === undefined || value === null || value === '') {
      return '0';
    }
    if (typeof value === 'number' && isFinite(value)) {
      return String(Math.trunc(value));
    }
    if (typeof value === 'string') {
      var trimmed = value.trim();
      if (/^-?\d+$/.test(trimmed)) {
        return trimmed;
      }
      return trimmed;
    }
    return String(value);
  }

  function setSummary(data) {
    var src = data && typeof data === 'object' && data.summary && typeof data.summary === 'object'
      ? data.summary
      : data;
    summaryEls.day.textContent = asIntText(pick(src, ['day'], 0));
    summaryEls.open.textContent = asIntText(pick(src, ['open_exposures', 'open', 'openExposures', 'exposures_open'], 0));
    summaryEls.overdue.textContent = asIntText(pick(src, ['overdue'], 0));
    summaryEls.exploited.textContent = asIntText(pick(src, ['exploited_open', 'exploited', 'exploitedOpen'], 0));
    summaryEls.risk.textContent = asIntText(pick(src, ['risk', 'risk_score', 'total_risk'], 0));
  }

  function clearFleet() {
    exposuresEl.replaceChildren();
    setSummary({});
  }

  function showError(message) {
    exposureSeq++;
    opened = false;
    fleetEl.hidden = true;
    clearFleet();
    errorEl.textContent = message || 'Unable to load the fleet.';
    errorEl.hidden = false;
  }

  function extractList(data) {
    if (Array.isArray(data)) {
      return data;
    }
    if (data && typeof data === 'object') {
      var keys = ['exposures', 'items', 'results', 'data'];
      for (var i = 0; i < keys.length; i++) {
        if (Array.isArray(data[keys[i]])) {
          return data[keys[i]];
        }
      }
    }
    return [];
  }

  function flag(value) {
    return value === true || value === 1 || value === 'true' || value === '1';
  }

  function exposureState(exposure) {
    var item = exposure && typeof exposure === 'object' ? exposure : {};
    var hasExploited = Object.prototype.hasOwnProperty.call(item, 'exploited');
    var hasOverdue = Object.prototype.hasOwnProperty.call(item, 'overdue');
    if (hasExploited || hasOverdue) {
      if (flag(item.exploited)) {
        return 'exploited';
      }
      if (flag(item.overdue)) {
        return 'overdue';
      }
      return 'open';
    }
    if (item.state === 'exploited' || item.state === 'overdue' || item.state === 'open') {
      return item.state;
    }
    return 'open';
  }

  function makeSpan(testid, className, text) {
    var el = document.createElement('span');
    el.setAttribute('data-testid', testid);
    el.className = className;
    el.textContent = text;
    return el;
  }

  function buildRow(exposure) {
    var item = exposure && typeof exposure === 'object' ? exposure : {};
    var dep = String(pick(item, ['deployment_id', 'deployment', 'deploymentId'], ''));
    var adv = String(pick(item, ['advisory_id', 'advisory', 'advisoryId'], ''));
    var eco = String(pick(item, ['ecosystem'], ''));
    var pkg = String(pick(item, ['package', 'pkg', 'package_name'], ''));
    var version = String(pick(item, ['version'], ''));
    var fixBy = pick(item, ['fix_by', 'fixBy', 'fix_by_day', 'due_day', 'due'], 0);
    var base = 'exposure-' + dep + '/' + adv;

    var row = document.createElement('article');
    row.className = 'exposure';
    row.setAttribute('role', 'listitem');
    row.setAttribute('data-testid', base);

    var main = document.createElement('div');
    main.className = 'exposure-main';

    var packageEl = document.createElement('div');
    packageEl.className = 'package';
    packageEl.setAttribute('data-testid', base + '-package');
    packageEl.textContent = eco + ' ' + pkg;
    main.appendChild(packageEl);

    var versionWrap = document.createElement('div');
    versionWrap.className = 'meta';
    versionWrap.appendChild(document.createTextNode('version '));
    versionWrap.appendChild(makeSpan(base + '-version', 'mono', version));
    main.appendChild(versionWrap);

    var side = document.createElement('div');
    side.className = 'exposure-side';

    var dueWrap = document.createElement('div');
    dueWrap.className = 'meta';
    dueWrap.appendChild(document.createTextNode('fix by '));
    dueWrap.appendChild(makeSpan(base + '-due', 'mono', asIntText(fixBy)));
    side.appendChild(dueWrap);

    var state = exposureState(item);
    side.appendChild(makeSpan(base + '-state', 'badge badge-' + state, state));

    row.appendChild(main);
    row.appendChild(side);
    return row;
  }

  function renderExposures(list) {
    var rows = Array.isArray(list) ? list : [];
    var limit = Math.min(rows.length, 50);
    var fragment = document.createDocumentFragment();
    for (var i = 0; i < limit; i++) {
      fragment.appendChild(buildRow(rows[i]));
    }
    exposuresEl.replaceChildren(fragment);
  }

  function fetchJson(path, token) {
    return fetch(path, {
      method: 'GET',
      headers: {
        'Authorization': 'Bearer ' + token,
        'Accept': 'application/json'
      },
      cache: 'no-store'
    }).then(function (response) {
      return response.text().then(function (text) {
        var data = null;
        if (text) {
          try {
            data = JSON.parse(text);
          } catch (err) {
            data = null;
          }
        }
        if (!response.ok) {
          var message = '';
          if (data && typeof data === 'object') {
            if (typeof data.message === 'string') {
              message = data.message;
            } else if (typeof data.error === 'string') {
              message = data.error;
            } else if (data.error && typeof data.error.message === 'string') {
              message = data.error.message;
            }
          }
          if (!message && (response.status === 401 || response.status === 403)) {
            message = 'Invalid operations token.';
          }
          if (!message) {
            message = 'Request failed (' + response.status + ').';
          }
          throw new Error(message);
        }
        return data;
      });
    });
  }

  function setBusy(value) {
    openBtn.disabled = value;
    refreshBtn.disabled = value;
    document.body.setAttribute('aria-busy', value ? 'true' : 'false');
  }

  function exposureUrl(eco) {
    return '/exposures?limit=50' + (eco ? '&ecosystem=' + encodeURIComponent(eco) : '');
  }

  function loadExposuresOnly() {
    if (!opened) {
      return;
    }
    var token = tokenInput.value.trim();
    if (!token) {
      showError('Enter the operations token.');
      return;
    }
    var eco = ecoSelect.value;
    var seq = ++exposureSeq;
    fetchJson(exposureUrl(eco), token).then(function (data) {
      if (seq !== exposureSeq) {
        return;
      }
      renderExposures(extractList(data));
    }).catch(function (err) {
      if (seq !== exposureSeq) {
        return;
      }
      showError(err && err.message ? err.message : 'Unable to load exposures.');
    });
  }

  function loadFleet() {
    var token = tokenInput.value.trim();
    var eco = ecoSelect.value;
    var seq = ++loadSeq;
    exposureSeq++;
    hideError();

    if (!token) {
      setBusy(false);
      showError('Enter the operations token.');
      return;
    }

    setBusy(true);
    Promise.all([
      fetchJson('/summary', token),
      fetchJson(exposureUrl(eco), token)
    ]).then(function (results) {
      if (seq !== loadSeq) {
        return;
      }
      setSummary(results[0]);
      opened = true;
      fleetEl.hidden = false;
      hideError();
      setBusy(false);
      if (ecoSelect.value !== eco) {
        loadExposuresOnly();
      } else {
        renderExposures(extractList(results[1]));
      }
    }).catch(function (err) {
      if (seq !== loadSeq) {
        return;
      }
      setBusy(false);
      showError(err && err.message ? err.message : 'Unable to load the fleet.');
    });
  }

  openBtn.addEventListener('click', function () {
    loadFleet();
  });

  refreshBtn.addEventListener('click', function () {
    loadFleet();
  });

  ecoSelect.addEventListener('change', function () {
    loadExposuresOnly();
  });

  tokenInput.addEventListener('keydown', function (event) {
    if (event.key === 'Enter') {
      event.preventDefault();
      loadFleet();
    }
  });
})();
</script>
</body>
</html>
"""


class Server(ThreadingHTTPServer):
    request_queue_size = 128
    daemon_threads = True


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    disable_nagle_algorithm = True

    def log_message(self, *args):
        pass

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(url.path)
        q = dict(urllib.parse.parse_qsl(url.query, keep_blank_values=True))
        page = self.command == 'GET' and path == '/dashboard' and STAGE >= 2
        try:
            raw = self.rfile.read(int(self.headers.get('Content-Length', '0')))
            try:
                body = json.loads(raw) if raw else None
            except (ValueError, UnicodeError):
                body = None
            if page:
                code, data = 200, DASHBOARD.encode()
            else:
                with lock:
                    try:
                        code, result = dispatch(self.command, path, q, self.headers, body)
                    except ApiError as exc:
                        code, result = error(exc.status, exc.code)
                    data = b'' if code == 204 else json.dumps(result, separators=(',', ':')).encode()
        except Exception as exc:
            print(type(exc).__name__, exc.__traceback__.tb_lineno, flush=True)
            code, data = 500, b'{"error":{"code":"internal","message":"Request failed"}}'
        self.send_response(code)
        self.send_header('Content-Type', 'text/html; charset=utf-8' if page else 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)

    do_POST = do_GET


if __name__ == '__main__':
    load_db()
    Server(('0.0.0.0', int(os.getenv('PORT', '8080'))), Handler).serve_forever()
