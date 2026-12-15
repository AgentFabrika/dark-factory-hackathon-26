"""Online, visible snapshot only. Never given a seed or a quarter."""
from math import exp
from collections import defaultdict,Counter
from functools import lru_cache
from versions import parse_version as ver, in_ranges, fix_by_day
from second import plan_starting
policy_name='opportunity'

@lru_cache(4096)
def risk(h,age,likelihood,exploited,due):
    # Conditional mean over h days, including today, given survival to age.
    p=likelihood*.001
    q=p*exp(-age*.1)
    post=q/(1-p+q) if q else 0
    def integral(n):
        return 10*n if exploited else n+9*post*(n-(1-exp(-n*.1))/(1-exp(-.1)))
    u=integral(h)
    return (u+4*(u-integral(max(0,min(h,due+1)))))/h

def choose(s,mode='hazard',h=7,w=.08,bonus=0.,crowd=0.,prevent=0.,late=1.,urg=0.,deadline=0.,beta=1.):
    day=s['day']
    if not s['slots']:return []
    deps={d['deployment_id']:d for d in s['deployments']}
    adv={a['advisory_id']:a for a in s['advisories']}
    groups=defaultdict(list)
    for e in s['open_exposures']:
        if day%7 in deps[e['deployment_id']]['windows']:groups[e['deployment_id'],e['package']].append(e)
    byp=defaultdict(list)
    for a in adv.values():byp[a['package']].append(a)
    rel={p:sorted(v,key=ver) for p,v in s['releases'].items()}
    pop=Counter(p for d in deps.values() for p in d['packages']) if bonus or prevent else {}
    options=[]
    cache={}
    waitmap={}
    for (i,p),es in groups.items():
        d=deps[i]
        if i not in waitmap:
            waitmap[i]=min((x-day-1)%7+1 for x in d['windows'])
        wait=waitmap[i]
        base=es[0]['version']
        vs=rel[p]
        if ver(vs[-1])<=ver(base):continue
        if (p,base) not in cache:
            opened={e['advisory_id'] for e in es}
            # One representative per distinct target exposure set.
            cand={}
            for v in reversed(vs):
                if ver(v)<=ver(base):break
                remaining=frozenset(a['advisory_id'] for a in byp[p] if in_ranges(v,a['ranges']))
                if opened-remaining and remaining not in cand:
                    cand[remaining]=(v,opened-remaining,remaining-opened)
            cache[p,base]=list(cand.values())
        if not cache[p,base]:continue
        H=max(1,h+wait-1)
        if mode=='next':H=wait
        if mode=='fixed':H=h
        dues={e['advisory_id']:e['fix_by']-day for e in es}
        def cost(aid):
            a=adv[aid];sev=a['severity'];due=dues.get(aid,fix_by_day(0,sev))
            age=max(0,day-a['published_day'])
            known=a['exploited_day'] is not None and a['exploited_day']<=day
            if mode=='base':
                value=(10 if known else 1+3.15*a['likelihood']*.001/(1+age/3))*(1+4*min(1,max(0,(H-1-due)/H)))
            else:
                value=risk(H,age,a['likelihood'],known,due)
                if beta!=1 and not known:value=beta*value+(1-beta)*risk(H,age,0,False,due)
            if due>=0 and due<wait:value*=1+deadline
            if due<0:value*=late
            return sev*value
        best=None
        for v,closed,created in cache[p,base]:
            value=sum(cost(a) for a in sorted(closed))-sum(cost(a) for a in sorted(created))
            if bonus:value+=bonus*pop[p]/100*(1-1/(1+len(vs)-1-vs.index(base))) * (v==vs[-1])
            if best is None or value>best[0]:best=(value,v)
        value,v=best
        weekend=sum(1 for k in range(1,8) if (day+k)%7 in d['windows'] and (day+k)%7<5)
        value*=d['criticality']*(1+w*(wait-1))*(1+crowd*(weekend==0))*(1+urg*(len(d['windows'])==1))
        options.append((-value,i,p,v))
    if prevent:
        for i,d in deps.items():
            if day%7 not in d['windows']:continue
            for p,v in d['packages'].items():
                if (i,p) in groups or ver(rel[p][-1])<=ver(v):continue
                if any(in_ranges(rel[p][-1],a['ranges']) for a in byp[p]):continue
                priority=prevent*pop[p]/100*d['criticality']*min(1,(len(rel[p])-1-rel[p].index(v))/3)
                options.append((-priority,i,p,rel[p][-1]))
    options.sort()
    return [dict(deployment_id=i,package=p,version=v) for _,i,p,v in options[:s['slots']]]

def plan_day(s):return choose(s)
