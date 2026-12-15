"""Offline upper bound on attainable score for the public stage-1 generator only."""
import world_1 as w,subprocess,sys,multiprocessing as mp
from collections import defaultdict
def bound(seed,teacher=0):
    q=w.make_quarter(seed);events=q['days'];D=len(events)
    releases=defaultdict(list); adv=defaultdict(list); xp={}
    starts={(i,p):[(0,v)] for i,ps in q['initial'].items() for p,v in ps.items()}
    settings={d['deployment_id']:[(d['criticality'],d['windows'])]*D for d in q['reset']['deployments']}
    for t,e in enumerate(events):
        for r in e['releases']:releases[r['package']].append((t,r['version']))
        for a in e['advisories']:
            assert len(a['ranges'])==1
            adv[a['package']].append(a)
        for aid in e['exploited']:xp[aid]=t
        for c in e['changes']:
            x=settings[c['deployment_id']];crit,windows=x[t]
            x[t:]=[(c.get('criticality',crit),c.get('windows',windows))]*(D-t)
        for c in e['deploys']:
            for p,v in c['packages'].items():starts.setdefault((c['deployment_id'],p),[]).append((t,v))
    for rs in releases.values():assert [w.version(v) for _,v in rs]==sorted(w.version(v) for _,v in rs)
    allpaths=[];cache={};keys=[]
    for (i,p),segments in starts.items():
        for (start,v),(stop,_) in zip(segments,segments[1:]+[(D,None)]):
            if v is None:continue
            # For a segment with only upward moves an exposure still covering v and
            # a later chosen target covers every intermediate version. Its age is
            # at least t-max(start,published). Ignore all other overdue penalties.
            if (p,v,start) not in cache:
                table=[[] for _ in range(D)]
                for rel,u in releases[p]:
                    if w.version(u)<w.version(v):continue
                    active=[(a['severity'],a['day'],xp.get(a['advisory_id'],D),w.fix_by(max(start,a['day']),a['severity']) if w.inside(v,a['ranges']) else D) for a in adv[p] if w.inside(u,a['ranges'])]
                    for t in range(max(start,rel),D):
                        table[t].append(sum(sev*(10 if t>=x else 1)*(5 if t>due else 1) for sev,pub,x,due in active if pub<=t))
                cache[p,v,start]=table
            table=cache[p,v,start]
            if not teacher and not any(table[t][0] for t in range(start,stop)):continue
            keys.append((i,p,[u for _,u in releases[p] if w.version(u)>=w.version(v)]))
            lines=[str(stop-start)]
            for t in range(start,stop):
                c,windows=settings[i][t]
                lines.append(f'{t} {int(t%7 in windows)} {len(table[t])} '+' '.join(str(c*x) for x in table[t]))
            allpaths.append('\n'.join(lines))
    problem=f'{D} {len(allpaths)}\n'+' '.join(str(e['slots']) for e in events)+'\n'+'\n'.join(allpaths)+'\n'
    if teacher:
        lines=subprocess.check_output(['./bound',str(teacher)],input=problem,text=True).splitlines()
        prices=list(map(int,lines[1].split()))
        targets=[{} for _ in events]
        for row in lines[2:]:
            idx,t,*values=map(int,row.split())
            i,p,vs=keys[idx]
            for v,value in zip(vs,values):targets[t][i,p,v]=value
        return prices,targets
    return seed,subprocess.check_output(['./bound'],input=problem,text=True).strip()
if __name__=='__main__':
    with mp.Pool(5) as p:
        for z in p.imap(bound,map(int,sys.argv[1:])):print(*z,flush=True)
