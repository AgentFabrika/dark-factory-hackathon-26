"""Exercise a disposable local test server with a 180,000-row snapshot."""
import httpx,time,json
def test(n):
    ds=[dict(deployment_id=f'd{j}',team_id='team1',windows=[0,2,5],criticality=1+j%5) for j in range(300)]
    root='http://127.0.0.1:8080'
    with httpx.Client(base_url=root,timeout=10,headers={'Connection':'close'}) as h:
        reset=dict(teams=[dict(team_id='team1',token='syntheticTeam')],deployments=ds,
                   feed_token='syntheticFeed',scanner_token='syntheticScanner',ops_token='syntheticOps')
        assert h.post('/_test/reset',json=reset).status_code==204
        calls=0
        def post(path,role,**body):
            nonlocal calls
            calls+=1
            resp=h.post(path,json=body,headers={'Authorization':'Bearer synthetic'+role,'Idempotency-Key':str(calls)})
            assert resp.status_code in (200,201),(path,resp.status_code)
            return resp.json()
        for j in range(n):
            for v in ('1.0.0','2.0.0'):
                post('/releases','Feed',day=0,package=f'p{j}',version=v)
        for j in range(600):
            post('/advisories','Feed',advisory_id=f'a{j}',package=f'p{j%n}',day=0,
                 severity=90,likelihood=50,ranges=[dict(introduced='1.0.0',fixed='2.0.0')])
        for d in ds:
            post('/deployments/'+d['deployment_id']+'/scans','Scanner',day=0,
                 packages=[dict(package=f'p{j}',version='1.0.0') for j in range(n)])
        result=h.get('/summary',headers={'Authorization':'Bearer syntheticOps'}).json()
        assert result['open_exposures']==180000
        for day in (7,9,12):
            t=time.monotonic()
            u=post('/plans','Ops',day=day,slots=1000)['plan']['upgrades']
            elapsed=time.monotonic()-t
            assert len(u)==len({(z['deployment_id'],z['package']) for z in u})==min(n*300,1000)
            assert all(z['version']=='2.0.0' for z in u)
            print(json.dumps(dict(packages=n,rows=180000,day=day,upgrades=len(u),ms=round(elapsed*1000,1))),flush=True)
if __name__=='__main__':
    for n in (1,30):test(n)
