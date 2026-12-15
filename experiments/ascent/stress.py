"""Local planning-only stress. No network, storage or HTTP time included."""
from time import perf_counter
import frozen,hybrid
def wide(count):
    rel={f'p{j}':['1.0.0','2.0.0'] for j in range(count)}
    adv=[dict(advisory_id=f'a{j}',package=f'p{j%count}',severity=90,
              ranges=[dict(introduced='1.0.0',fixed='2.0.0')],exploited_day=None,
              likelihood=50,published_day=0) for j in range(600)]
    ds=[dict(deployment_id=f'd{j}',criticality=1+j%5,windows=[0,2,5],
             packages={p:'1.0.0' for p in rel}) for j in range(300)]
    es=[dict(deployment_id=d['deployment_id'],advisory_id=a['advisory_id'],
             package=a['package'],version='1.0.0',opened_day=0,fix_by=7) for d in ds for a in adv]
    return dict(day=7,slots=1000,releases=rel,deployments=ds,advisories=adv,open_exposures=es)
if __name__=='__main__':
    for size in (1,30):
        s=wide(size)
        for algo in (frozen,hybrid):
            t=perf_counter();sol=algo.plan_day(s);elapsed=perf_counter()-t
            assert len(sol)==len({(x['deployment_id'],x['package']) for x in sol})==min(1000,size*300)
            print(size,algo.policy_name,round(elapsed*1000,2),flush=True)
