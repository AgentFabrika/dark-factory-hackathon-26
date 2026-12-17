import copy, functools, hashlib, json, os, re, sqlite3, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import planner

STAGE = 1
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


def _parse_ver(text):
    if not isinstance(text, str):
        fail(422, "validation_failed")
    m = re.fullmatch(
        r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})",
        text,
    )
    if m is None:
        fail(422, "validation_failed")
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


_cached_ver = functools.lru_cache(maxsize=50000)(_parse_ver)


def ver(text, eco="plain"):
    if not isinstance(text, str):
        fail(422, "validation_failed")
    return _cached_ver(text)


def affected(version_text, adv):
    v = ver(version_text)
    ranges = adv.get("ranges", []) if isinstance(adv, dict) else []
    for r in ranges:
        if not isinstance(r, dict):
            continue
        introduced = r.get("introduced")
        fixed = r.get("fixed")
        if introduced is not None and v < ver(introduced):
            continue
        if fixed is not None and not (v < ver(fixed)):
            continue
        return True
    return False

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
        "plans": {},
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


def _val_ver(x):
    require(type(x) is str)
    return ver(x)


def _val_windows(x):
    require(type(x) is list)
    require(len(x) >= 1)
    seen = set()
    for w in x:
        _val_int(w, 0, 6)
        require(w not in seen)
        seen.add(w)


def _val_ranges(x):
    require(type(x) is list)
    require(1 <= len(x) <= 10)
    for r in x:
        _val_obj(r, 'introduced fixed')
        iv = None if r['introduced'] is None else _val_ver(r['introduced'])
        fx = None if r['fixed'] is None else _val_ver(r['fixed'])
        if iv is not None and fx is not None:
            require(iv < fx)


def _val_scan_packages(x):
    require(type(x) is list)
    seen = set()
    for p in x:
        _val_obj(p, 'package version')
        require(pkg(p['package']))
        require(p['package'] not in seen)
        seen.add(p['package'])
        _val_ver(p['version'])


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


def validate(op, b):
    if op == 'tokens':
        _val_tokens(b)
    elif op == 'releases':
        _val_obj(b, 'package version day')
        require(pkg(b['package']))
        _val_ver(b['version'])
        _val_int(b['day'], 0)
    elif op == 'advisories':
        _val_obj(b, 'advisory_id package ranges severity likelihood day')
        require(ident(b['advisory_id']))
        require(pkg(b['package']))
        _val_ranges(b['ranges'])
        _val_int(b['severity'], 0, 100)
        _val_int(b['likelihood'], 0, 1000)
        _val_int(b['day'], 0)
    elif op == 'exploited':
        _val_obj(b, 'day')
        _val_int(b['day'], 0)
    elif op == 'scans':
        _val_obj(b, 'day packages')
        _val_int(b['day'], 0)
        _val_scan_packages(b['packages'])
    elif op == 'changes':
        _val_obj(b, 'day', 'criticality windows')
        _val_int(b['day'], 0)
        require(('criticality' in b) or ('windows' in b))
        if 'criticality' in b:
            _val_int(b['criticality'], 1, 5)
        if 'windows' in b:
            _val_windows(b['windows'])
    elif op == 'plans':
        _val_obj(b, 'day slots')
        _val_int(b['day'], 0)
        _val_int(b['slots'], 0, 1000)
    return None

def refresh(s, day, dep=None, aid=None):
    exp = s['exp']
    deps = s['deps']
    advs = s['adv']
    if dep is not None:
        if isinstance(dep, str):
            did = dep
            d = deps.get(did)
        else:
            d = dep
            if isinstance(d, dict) and isinstance(d.get('deployment'), dict):
                d = d['deployment']
            did = d.get('deployment_id') if isinstance(d, dict) else None
        if isinstance(d, dict) and did is not None:
            for a in advs.values():
                if isinstance(a, dict) and isinstance(a.get('advisory'), dict):
                    a = a['advisory']
                if not isinstance(a, dict):
                    continue
                key = (did, a.get('advisory_id'))
                holds = False
                for p in d.get('packages', []):
                    if p.get('package') == a.get('package') and affected(p.get('version'), a):
                        holds = True
                        break
                if holds:
                    if key not in exp:
                        exp[key] = day
                else:
                    exp.pop(key, None)
    if aid is not None:
        if isinstance(aid, dict):
            a = aid
            if isinstance(a.get('advisory'), dict):
                a = a['advisory']
        else:
            a = advs.get(aid)
            if isinstance(a, dict) and isinstance(a.get('advisory'), dict):
                a = a['advisory']
        if isinstance(a, dict) and a.get('advisory_id') is not None:
            for did, d in deps.items():
                if isinstance(d, dict) and isinstance(d.get('deployment'), dict):
                    d = d['deployment']
                if not isinstance(d, dict):
                    continue
                key = (did, a.get('advisory_id'))
                holds = False
                for p in d.get('packages', []):
                    if p.get('package') == a.get('package') and affected(p.get('version'), a):
                        holds = True
                        break
                if holds:
                    if key not in exp:
                        exp[key] = day
                else:
                    exp.pop(key, None)

def exposures(s, day):
    exp = s.get('exp', {})
    deps = s.get('deps', {})
    advs = s.get('adv', {})
    out = []
    for did, aid in sorted(exp.keys()):
        d = deps.get(did)
        a = advs.get(aid)
        if d is None or a is None:
            continue
        if isinstance(d, dict) and isinstance(d.get('deployment'), dict):
            d = d['deployment']
        if isinstance(a, dict) and isinstance(a.get('advisory'), dict):
            a = a['advisory']
        if not isinstance(d, dict) or not isinstance(a, dict):
            continue
        version = None
        for p in d.get('packages', []):
            if p.get('package') == a.get('package') and affected(p.get('version'), a):
                version = p.get('version')
                break
        if version is None:
            continue
        opened = exp[(did, aid)]
        sev = a.get('severity', 0)
        if sev >= 90:
            fix_by = opened + 7
        elif sev >= 70:
            fix_by = opened + 30
        elif sev >= 40:
            fix_by = opened + 90
        else:
            fix_by = opened + 180
        out.append({
            "deployment_id": did,
            "advisory_id": aid,
            "package": a.get('package'),
            "version": version,
            "opened_day": opened,
            "fix_by": fix_by,
            "exploited": a.get('exploited_day') is not None,
            "overdue": day > fix_by,
        })
    return out

def read_api(s, op, key, q, team):
    q = q or {}
    deps = s.get('deps', {})
    advs = s.get('adv', {})
    day = s.get('day', 0)
    if op == 'summary':
        if team is not None:
            fail(403, 'forbidden')
        exps = exposures(s, day)
        overdue = 0
        exploited_open = 0
        risk = 0
        for e in exps:
            if e['overdue']:
                overdue += 1
            if e['exploited']:
                exploited_open += 1
            d = deps.get(e['deployment_id'])
            a = advs.get(e['advisory_id'])
            if isinstance(d, dict) and isinstance(d.get('deployment'), dict):
                d = d['deployment']
            if isinstance(a, dict) and isinstance(a.get('advisory'), dict):
                a = a['advisory']
            crit = d.get('criticality', 0) if isinstance(d, dict) else 0
            sev = a.get('severity', 0) if isinstance(a, dict) else 0
            multiplier = 1
            if isinstance(a, dict):
                ed = a.get('exploited_day')
                if ed is not None and ed <= day:
                    multiplier *= 10
            if e['overdue']:
                multiplier *= 5
            risk += crit * sev * multiplier
        return 200, {
            "day": day,
            "open_exposures": len(exps),
            "overdue": overdue,
            "exploited_open": exploited_open,
            "risk": risk,
        }
    if op == 'deployment':
        d = deps.get(key) if key is not None else None
        if d is None or not isinstance(d, dict):
            fail(404, 'not_found')
        if isinstance(d.get('deployment'), dict):
            d = d['deployment']
        if team is not None and d.get('team_id') != team:
            fail(404, 'not_found')
        resp = dict(d)
        resp['packages'] = sorted(d.get('packages', []), key=lambda p: p.get('package', ''))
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
        exps = exposures(s, day)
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
        package = b["package"]
        version = b["version"]
        rk = ("plain", package, ver(version, "plain"))
        if rk in s["rel"]:
            fail(409, "already_released")
        rec = {"package": package, "version": version, "day": day}
        s["rel"][rk] = rec
        return 201, {"release": rec}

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
            "published_day": day,
            "exploited_day": None,
        }
        s["adv"][aid] = rec
        refresh(s, day, aid=aid)
        return 201, {"advisory": rec}

    if op == "exploited":
        aid = key if key is not None else b["advisory_id"]
        if aid not in s["adv"]:
            fail(404, "not_found")
        rec = s["adv"][aid]
        if rec["exploited_day"] is not None:
            fail(409, "already_exploited")
        rec["exploited_day"] = day
        return 200, {"advisory": rec}

    if op == "scans":
        pkgs = []
        for p in b["packages"]:
            package = p["package"]
            version = p["version"]
            rk = ("plain", package, ver(version, "plain"))
            if rk not in s["rel"]:
                fail(409, "unknown_release")
            pkgs.append({"package": package, "version": version})
        pkgs.sort(key=lambda x: x["package"])
        dep = s["deps"][key]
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
        deployments = [s["deps"][k] for k in sorted(s["deps"])]
        advisories = [s["adv"][k] for k in sorted(s["adv"])]
        releases = sorted(
            s["rel"].values(),
            key=lambda r: (r.get("package", ""), r.get("version", "")),
        )
        state = {
            "deployments": deployments,
            "advisories": advisories,
            "releases": releases,
            "exposures": exposures(s, day),
        }
        plan = planner.choose(day, b["slots"], state)
        if not isinstance(plan, dict):
            plan = {"day": day, "slots": b["slots"], "upgrades": plan}
        plan.setdefault("day", day)
        plan.setdefault("slots", b["slots"])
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
    doc = dict(stage=STAGE, reset=seed_state, journal=journal)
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
                fields(doc,'stage reset journal digest')
                require(type(doc['stage']) is int and doc['stage'] in (STAGE, max(1, STAGE-1)))
                header = {k:v for k,v in doc.items() if k != 'digest'}
                require(doc['digest'] == hashlib.sha256(encode(header).encode()).hexdigest())
            body, rows = doc['reset'], doc['journal']
            require(isinstance(rows,list))
        else:
            body, rows = doc, []
        loaded = reconstruct(body, rows)
    except (ApiError, TypeError, ValueError, IndexError, KeyError, AttributeError):
        fail(422,'validation_failed')
    if not boot:
        with db:
            db.execute("DELETE FROM log")
            db.executemany("INSERT INTO log VALUES (?)", ((encode(x),) for x in [body]+rows))
    s, memo, history = loaded
    seed_state, journal = body, rows


def load_db():
    entries = [json.loads(v) for v, in db.execute("SELECT entry FROM log ORDER BY rowid")]
    if entries:
        restore(dict(reset=entries[0],journal=entries[1:]), True, True)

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
        if path == '/tokens':
            return 'write', 'tokens', None
        if path == '/releases':
            return 'write', 'releases', None
        if path == '/advisories':
            return 'write', 'advisories', None
        if path == '/plans':
            return 'write', 'plans', None
        if len(seg) == 4 and seg[2]:
            if seg[1] == 'advisories' and seg[3] == 'exploited':
                return 'write', 'exploited', seg[2]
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
    elif op in ('releases', 'advisories', 'exploited'):
        allowed = role == 'feed'
    elif op == 'scans':
        allowed = role == 'scanner'
    elif op in ('deployment', 'exposures'):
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
    if op in ('exploited','advisory') and key not in s['adv']:
        fail(404,'not_found')

    if kind == 'read':
        return _auth_read(s, op, key, q, team)

    validate(op, b)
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
        if b['day'] < s['day']:
            fail(409,'stale_time')
        status, response = apply(s, op, key, b)
        response = copy.deepcopy(response)
    except ApiError as exc:
        status, response = error(exc.status, exc.code)
        store(op, key, b, caller, idem, path, status, response)
        return status, response

    store(op, key, b, caller, idem, path, status, response)
    return status, response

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
