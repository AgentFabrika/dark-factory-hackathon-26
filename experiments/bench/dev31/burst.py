"""Exercise the specified 50 concurrent reads on an isolated synthetic Stage 1 service."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from itertools import count
import json
from statistics import median
from threading import Barrier
from time import monotonic, sleep

SEQ = count()
PAGE = '/exposures?limit=100'
SUMMARY = '/summary'


def request(path, role='ops', data=None, status=200, gate=None):
    client = HTTPConnection('127.0.0.1', 8080, timeout=10)
    headers = {'Connection': 'close'}
    if role:
        headers['Authorization'] = f'Bearer local-{role}'
    if data is not None:
        headers.update({'Content-Type': 'application/json', 'Idempotency-Key': str(next(SEQ))})
    body = None if data is None else json.dumps(data)
    try:
        if gate:
            gate.wait(timeout=10)
        start = monotonic()
        client.request('GET' if body is None else 'POST', path, body, headers)
        r = client.getresponse()
        payload = r.read()
        duration = monotonic() - start
        if r.status != status:
            raise ValueError((path, status, r.status))
        return duration, json.loads(payload) if payload and path != '/health' else None
    finally:
        client.close()


def seed():
    teams = [dict(team_id=f't{i}', token=f'local-team-{i}') for i in range(20)]
    deps = [dict(deployment_id=f'd{i:03}', team_id=f't{i%20}',
                 criticality=1+i%5, windows=[0,3]) for i in range(300)]
    fixture = dict(teams=teams, deployments=deps, feed_token='local-feed',
                   ops_token='local-ops', scanner_token='local-scan')
    request('/_test/reset', None, fixture, 204)
    for i in range(100):
        for j in range(30):
            request('/releases', 'feed', dict(day=0, package=f'p{i:03}', version=f'1.{j}.0'), 201)
    for i in range(100):
        for j in range(6):
            request('/advisories', 'feed', dict(day=0, package=f'p{i:03}', advisory_id=f'a{i:03}_{j}',
                    ranges=[dict(introduced='1.0.0', fixed='1.20.0')],
                    severity=40+20*((i+j)%4), likelihood=100), 201)
    risk = 0
    for i, dep in enumerate(deps):
        packages = sorted((i*7+j)%100 for j in range(30))
        items = [dict(package=f'p{p:03}', version='1.0.0') for p in packages]
        request('/deployments/' + dep['deployment_id'] + '/scans', 'scan', dict(day=0, packages=items))
        risk += dep['criticality']*sum(40+20*((p+j)%4) for p in packages for j in range(6))
    return fixture, dict(day=0, open_exposures=54000, risk=risk, overdue=0, exploited_open=0)


def main():
    for _ in range(60):
        try:
            request('/health', None)
            break
        except OSError:
            sleep(.1)
    else:
        raise RuntimeError('no healthy service')
    fixture, expected = seed()
    page = request(PAGE)[1]
    if not page['has_more'] or len(page['exposures']) != 100 or request(SUMMARY)[1] != expected:
        raise ValueError('invalid initial state')
    for kind in ('summary', 'mixed', 'summary', 'mixed', 'summary', 'mixed', 'after-write'):
        if kind == 'after-write':
            items = [dict(package=f'p{i:03}', version='1.0.0') for i in range(30)]
            request('/deployments/d000/scans', 'scan', dict(day=179, packages=items))
            expected.update(day=179, overdue=54000, risk=expected['risk'] * 5)
            page['exposures'] = [dict(row, overdue=True) for row in page['exposures']]
        gate = Barrier(50)
        paths = [SUMMARY if kind == 'summary' or i%2 == 0 else PAGE for i in range(50)]
        with ThreadPoolExecutor(max_workers=50) as pool:
            results = list(pool.map(lambda path: request(path, gate=gate), paths))
        for path, (_, answer) in zip(paths, results):
            if answer != (expected if path == SUMMARY else page):
                raise ValueError(f'inconsistent read of {path}')
        times = sorted(t for t, _ in results)
        print(json.dumps(dict(kind=kind, n=len(times), median=round(median(times),4),
                              p95=round(times[47],4), peak=round(max(times),4),
                              over_1s=sum(t>=1 for t in times))), flush=True)
    request('/_test/reset', None, fixture, 204)
    if request(SUMMARY)[1] != dict(expected, day=0, overdue=0, open_exposures=0, risk=0) or request(PAGE)[1]['exposures']:
        raise ValueError('stale data after reset')
    print(json.dumps(dict(reset=True, validated=350)))


if __name__ == '__main__':
    main()
