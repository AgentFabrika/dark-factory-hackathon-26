#!/usr/bin/env python3
"""Max-volume Stage 1 latency probe (spec section 2 data volume)."""
import json
import sys
import time

import http.client
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace


def request(method, path, *, json_body=None, token=None, key=None, timeout=30.0):
    headers = {}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    if key is not None:
        headers["Idempotency-Key"] = key
    payload = None
    if json_body is not None:
        payload = json.dumps(json_body, separators=(",", ":")).encode()
        headers["Content-Type"] = "application/json"
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=timeout)
    t = time.monotonic()
    try:
        conn.request(method, path, body=payload, headers=headers)
        response = conn.getresponse()
        raw = response.read()
        elapsed = time.monotonic() - t
        return SimpleNamespace(status=response.status, elapsed=elapsed, parsed=json.loads(raw) if raw else None)
    finally:
        conn.close()


def exercise():
    FEED = 'feed-scale'
    SCAN = 'scan-scale'
    OPS = 'ops-scale'

    teams = [{'team_id': f't{i:02d}', 'token': f'ttok{i:02d}'} for i in range(20)]
    deps = [
        {'deployment_id': f'd{i:03d}', 'team_id': f't{i % 20:02d}', 'criticality': 5,
         'windows': [0, 1, 2, 3, 4, 5, 6]}
        for i in range(300)
    ]
    started = time.monotonic()
    r = request('POST', '/_test/reset', json_body={
        'teams': teams, 'deployments': deps,
        'feed_token': FEED, 'scanner_token': SCAN, 'ops_token': OPS,
    }, timeout=10.0)
    print('reset', r.status, '%.3f' % (time.monotonic() - started), flush=True)
    assert r.status == 204

    max_latency = 0.0
    phase = time.monotonic()
    versions = [f'1.{i}.0' for i in range(30)]
    for p in range(100):
        pkg = f'p{p:03d}'
        for j, ver in enumerate(versions):
            r = request('POST', '/releases', json_body={'package': pkg, 'version': ver, 'day': 0},
                        token=FEED, key=f'scale-rel-{p}-{j}')
            assert r.status == 201, (pkg, ver, r.status, r.parsed)
            max_latency = max(max_latency, r.elapsed)
    print('releases 3000 %.3f max %.3f' % (time.monotonic() - phase, max_latency), flush=True)

    max_latency = 0.0
    phase = time.monotonic()
    pkgs = [{'package': f'p{p:03d}', 'version': '1.0.0'} for p in range(30)]
    for i in range(300):
        r = request('POST', f'/deployments/d{i:03d}/scans',
                    json_body={'day': 0, 'packages': pkgs}, token=SCAN,
                    key=f'scale-scan-{i}')
        assert r.status == 200, (i, r.status, r.parsed)
        max_latency = max(max_latency, r.elapsed)
    print('scans 300 %.3f max %.3f' % (time.monotonic() - phase, max_latency), flush=True)

    max_latency = 0.0
    phase = time.monotonic()
    rng = [{'introduced': '1.0.0', 'fixed': '1.29.0'}]
    for a in range(600):
        r = request('POST', '/advisories',
                    json_body={'advisory_id': f'A{a:03d}', 'package': 'p000', 'ranges': rng,
                               'severity': 75, 'likelihood': 100, 'day': 0},
                    token=FEED, key=f'scale-adv-{a}')
        assert r.status == 201, (a, r.status, r.parsed)
        max_latency = max(max_latency, r.elapsed)
    print('advisories 600 %.3f max %.3f' % (time.monotonic() - phase, max_latency), flush=True)

    r = request('GET', '/summary', token=OPS)
    print('summary', r.status, r.parsed, '%.3f' % r.elapsed, flush=True)
    r = request('GET', '/exposures?limit=100', token=OPS)
    print('exposures page', r.status, len((r.parsed or {}).get('exposures', [])),
          (r.parsed or {}).get('has_more'), '%.3f' % r.elapsed, flush=True)
    phase = time.monotonic()
    r = request('POST', '/plans', json_body={'day': 0, 'slots': 1000}, token=OPS,
                key='scale-plan', timeout=30.0)
    print('plan slots1000 status', r.status, 'upgrades', len((r.parsed or {}).get('plan', {}).get('upgrades', [])),
          'elapsed %.3f' % r.elapsed, 'phase %.3f' % (time.monotonic() - phase), flush=True)
    if r.status != 201:
        print(json.dumps(r.parsed))
    assert r.status == 201 and len(r.parsed["plan"]["upgrades"]) == 300


if __name__ == "__main__":
    sys.path.insert(0, str(Path("stage-1").resolve()))
    from app import Service, Handler, _Server
    with tempfile.TemporaryDirectory() as tmp:
        service = Service(str(Path(tmp) / "state.db"))
        server = _Server(("127.0.0.1", 0), Handler, service)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            exercise()
        finally:
            server.shutdown()
            server.server_close()
            service.close()
