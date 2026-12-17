"""Starting policy from the stage 1 specification for the conductor's state contract."""
from collections import defaultdict
def version(x):return tuple(map(int,x.split('.')))
def choose(day,slots,state,reference=False):
    if not slots:return []
    deps={d['deployment_id']:d for d in state['deployments'] if day%7 in d['windows']}
    adv={a['advisory_id']:a for a in state['advisories']}
    available=defaultdict(set)
    for r in state['releases']:available[r['package']].add(r['version'])
    releases={p:sorted(ts,key=version) for p,ts in available.items()}
    choices=[]
    for x in state['exposures']:
        d=x['deployment_id']
        if d not in deps:continue
        a=adv[x['advisory_id']]
        risk=deps[d]['criticality']*a['severity']
        if a.get('exploited_day') is not None and a['exploited_day']<=day:risk*=10
        if day>x['fix_by']:risk*=5
        for raw in releases.get(x['package'],[]):
            v=version(raw)
            if v<=version(x['version']):continue
            if any((r['introduced'] is None or version(r['introduced'])<=v) and (r['fixed'] is None or v<version(r['fixed'])) for r in a['ranges']):continue
            choices.append((-risk,d,x['advisory_id'],x['package'],raw))
            break
    plan={}
    for _,d,aid,p,v in sorted(choices):
        plan.setdefault((d,p),dict(deployment_id=d,package=p,version=v))
        if len(plan)>=slots:break
    return [plan[k] for k in sorted(plan)]
