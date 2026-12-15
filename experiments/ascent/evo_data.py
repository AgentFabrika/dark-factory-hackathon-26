"""Prepare independent training episodes. This module is never loaded by the server."""
from world_1 import make_quarter,version,inside,fix_by
import sys,multiprocessing as mp
from collections import defaultdict
def dump(seed):
    q=make_quarter(seed);ev=q['days'];days=len(ev)
    histories=defaultdict(list);alerts=defaultdict(list);flags={}
    times={(i,p):[(0,v)] for i,ps in q['initial'].items() for p,v in ps.items()}
    cfg={d['deployment_id']:[(d['criticality'],d['windows'])]*days for d in q['reset']['deployments']}
    for t,e in enumerate(ev):
        for r in e['releases']:histories[r['package']].append((t,r['version']))
        for a in e['advisories']:alerts[a['package']].append(a)
        for aid in e['exploited']:flags[aid]=t
        for c in e['changes']:
            l=cfg[c['deployment_id']];crit,w=l[t]
            l[t:]=[(c.get('criticality',crit),c.get('windows',w))]*(days-t)
        for c in e['deploys']:
            for p,v in c['packages'].items():times.setdefault((c['deployment_id'],p),[]).append((t,v))
    with open(f'cache/world{seed}','w') as f:
        print(days,len(histories),len(cfg),file=f)
        print(*(e['slots'] for e in ev),file=f)
        for i in sorted(cfg):
            print(*(c*128+sum(1<<wd for wd in ww) for c,ww in cfg[i]),file=f)
        for p,rs in sorted(histories.items()):
            print(len(rs),len(alerts[p]),file=f)
            print(*(d for d,_ in rs),file=f)
            for a in alerts[p]:
                hits=[j for j,(_,v) in enumerate(rs) if inside(v,a['ranges'])]
                assert hits and hits==list(range(min(hits),max(hits)+1))
                print(min(hits),max(hits),a['day'],flags.get(a['advisory_id'],days),a['severity'],a['likelihood'],fix_by(0,a['severity']),file=f)
        paths=[]
        for (i,p),z in sorted(times.items()):
            for (a,v),(b,_) in zip(z,z[1:]+[(days,None)]):
                if v is None:continue
                j=[u for _,u in histories[p]].index(v)
                paths.append((int(i[1:])-1,int(p[3:])-1,a,b,j))
        print(len(paths),file=f)
        for r in paths:print(*r,file=f)
    return seed
if __name__=='__main__':
    with mp.Pool(6) as pool:
        for z in pool.imap(dump,range(320001,320001+int(sys.argv[1]))):print(z,flush=True)
