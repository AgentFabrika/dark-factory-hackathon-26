"""Online capacity-sensitive planning. Candidate upgrades come only from today's snapshot."""
from collections import defaultdict
from math import exp
from versions import parse_version as ver,in_ranges,fix_by_day
from second import plan_starting
policy_name='priced-windows'

DEFAULT=(.06,1.3,1.7,7,.35,0,0,0,0,0,0,0,0,0)
def plan_day(s,params=DEFAULT,*,model=0,aging=0,price=0,delay=0):
    w,weekend,late,h,b,carry,discount,busy,skip,cut,flag,agefactor,terminal,multi=params
    day=s['day']; wd=day%7
    if not s['slots']:return []
    deps={d['deployment_id']:d for d in s['deployments']}
    adv={a['advisory_id']:a for a in s['advisories']}
    groups=defaultdict(list)
    for e in s['open_exposures']:
        if wd in deps[e['deployment_id']]['windows']:groups[e['deployment_id'],e['package']].append(e)
    byp=defaultdict(list)
    for a in adv.values():byp[a['package']].append(a)
    rel={p:sorted(v,key=ver) for p,v in s['releases'].items()}
    options=[]
    # Smooth observed demand by package prevalence. No generator data.
    prevalence=defaultdict(int)
    if aging:
        for d in deps.values():
            for p in d['packages']:prevalence[p]+=1
    cache={};win={}
    for (i,p),es in groups.items():
        d=deps[i];base=es[0]['version'];vs=rel[p]
        if ver(vs[-1])<=ver(base):continue
        if (p,base) not in cache:
            opened={e['advisory_id'] for e in es}
            cand={}
            for v in reversed(vs):
                if ver(v)<=ver(base):break
                remaining=frozenset(a['advisory_id'] for a in byp[p] if in_ranges(v,a['ranges']))
                if opened-remaining and remaining not in cand:
                    cand[remaining]=(v,sorted(opened-remaining),sorted(remaining-opened),bool(remaining))
            cache[p,base]=list(cand.values())
        if not cache[p,base]:continue
        if i not in win:
            dates=d['windows']
            wait=min((x-wd-1)%7+1 for x in dates)
            weekday=min(((x-wd-1)%7+1 for x in dates if x<5),default=10)
            # Next cheap opportunity. Extra cost if waiting crosses the weekend.
            factor=(1+w*(wait-1))*(1+weekend*(weekday==10))*(1+busy*(weekday-wait)/7)*(1+skip*(len(dates)==1))
            win[i]=wait,factor
        wait,factor=win[i]
        H=max(1,h+wait-1)
        if terminal and day<90:H=min(H,90-day)
        dues={e['advisory_id']:e['fix_by']-day for e in es}
        def cost(aid):
            a=adv[aid];sev=a['severity'];due=dues.get(aid,fix_by_day(0,sev))
            age=max(0,day-a['published_day'])
            known=a['exploited_day'] is not None and a['exploited_day']<=day
            risk=10*(1+flag) if known else 1+9*b*a['likelihood']*.001/(1+age/3)
            over=min(1,max(0,(H-1-due)/H))
            value=sev*risk*(1+4*over)*(late if due<0 else 1)*(1+agefactor*min(1,age/20))
            if due>=0 and sev>=90:value*=1+carry
            return value
        best=None
        for v,closed,created,remaining in cache[p,base]:
            value=sum(cost(a) for a in closed)-sum(cost(a) for a in created)
            if remaining:
                # Partial repair. Waiting until next window can save a full slot.
                if delay:
                    hold=max(wait,2)
                    value*=min(1,(hold+1)/(hold+1+delay))
                else:value*=1-discount
            if best is None or value>best[0]:best=(value,v,len(closed))
        value,v,num=best
        value*=d['criticality']*factor*(1+multi*(num>=2))
        value*=1+cut*min(1,len(byp[p])/20)
        if aging:
            arrival=(len(byp[p])+prevalence[p]*.07)/(day+21)
            value/=1+aging*arrival
        if model:
            # Compare using a slot now vs optimally waiting up to 3 weeks.
            # Relax future capacity to a rising shadow price for each available day.
            # Payment can be avoided by leaving the item in the queue.
            rate=value/factor
            best_wait=rate*21
            for dt in range(1,21):
                weekday=(day+dt)%7
                if weekday not in d['windows']:continue
                quote=price*(2.4 if weekday>=5 else 1)
                best_wait=min(best_wait,rate*dt+quote)
            value=(1-model)*value+model*best_wait/10
        options.append((-value,i,p,v))
    options.sort()
    return [dict(deployment_id=i,package=p,version=v) for _,i,p,v in options[:s['slots']]]
