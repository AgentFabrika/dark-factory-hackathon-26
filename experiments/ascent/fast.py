"""Training only. Use run.play for independent validation."""
from collections import defaultdict
from world_1 import make_quarter,version,inside,fix_by

def play(seed, policy):
    q=make_quarter(seed)
    deps={d["deployment_id"]:dict(d,packages=q["initial"][d["deployment_id"]]) for d in q["reset"]["deployments"]}
    releases=defaultdict(list)
    adv={}
    bypkg=defaultdict(list)
    hits=defaultdict(list)
    current={}
    prev={}
    total=0
    for t,event in enumerate(q['days']):
        for r in event['releases']:
            p,v=r['package'],r['version']
            releases[p].append(v)
            hits[p,v]=[a for a in bypkg[p] if inside(v,a["ranges"])]
        for a in event['advisories']:
            p=a['package']
            a=dict(a,published_day=t,exploited_day=None)
            adv[a['advisory_id']]=a
            bypkg[p].append(a)
            for v in releases[p]:
                if inside(v,a['ranges']):hits[p,v].append(a)
        for aid in event['exploited']:adv[aid]['exploited_day']=t
        for c in event['changes']:
            d=deps[c['deployment_id']]
            for k in ('windows','criticality'):
                if k in c:d[k]=c[k]
        for c in event['deploys']:
            cur=deps[c['deployment_id']]['packages']
            for p,v in c['packages'].items():
                if v is None:cur.pop(p,None)
                else:cur[p]=v
        new={}
        for i,d in deps.items():
            for p,v in d["packages"].items():
                for a in hits[p,v]:
                    aid=a['advisory_id']
                    e=current.get((i,aid))
                    if not e:e=dict(deployment_id=i,advisory_id=aid,opened_day=t,fix_by=fix_by(t,a['severity']),package=p)
                    e.update(version=v,exploited=a['exploited_day'] is not None)
                    new[i,aid]=e
        current=new
        plan=policy(dict(day=t,slots=event['slots'],deployments=list(deps.values()),advisories=list(adv.values()),releases=releases,open_exposures=list(current.values())))
        assert len(plan)<=event['slots'] and len(set((u['deployment_id'],u['package']) for u in plan))==len(plan)
        for u in plan:
            d=deps[u['deployment_id']]
            p,v=u['package'],u['version']
            assert t%7 in d['windows'] and v in releases[p] and version(v)>version(d['packages'][p])
            d['packages'][p]=v
        after={}
        for i,d in deps.items():
            for p,v in d['packages'].items():
                for a in hits[p,v]:
                    k=i,a['advisory_id']
                    start=after[k]=prev.get(k,t)
                    sev=a['severity']
                    total+=d["criticality"]*sev*(10 if a['exploited_day'] is not None else 1)*(5 if t>fix_by(start,sev) else 1)
        prev=after
    return total
