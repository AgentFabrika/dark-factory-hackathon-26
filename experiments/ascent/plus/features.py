"""Decision-time inputs for valuing a move to the newest known version."""
from collections import Counter,defaultdict
from math import exp
from functools import lru_cache
from versions import parse_version as ver, in_ranges,fix_by_day

@lru_cache(30000)
def forecast(sev,like,age,flag,due,wait):
    # Condition on no public flag through the decision day.
    p=like/1000
    survive=p*exp(-.1*age)
    q=survive/max(1e-15,1-p+survive)
    def weight(n):
        if flag:return n*10
        return n+9*q*(n-(1-exp(-n*.1))/(1-exp(-.1)))
    def cost(n):
        a=weight(n)
        return sev*(a+4*(a-weight(min(n,max(0,due+1)))))
    return cost(1),cost(wait),cost(7),cost(21),cost(45)

def options(s):
    day=s['day'];wd=day%7
    adv={a['advisory_id']:a for a in s['advisories']}
    deps={d['deployment_id']:d for d in s['deployments']}
    prevalence=Counter(p for d in deps.values() for p in d['packages'])
    rel={p:sorted(v,key=ver) for p,v in s['releases'].items() if v}
    groups=defaultdict(list)
    for e in s['open_exposures']:
        if wd in deps[e['deployment_id']]['windows']:
            groups[e['deployment_id'],e['package']].append(e)
    hist=Counter();recent=Counter();left=defaultdict(list)
    for a in adv.values():
        p=a['package'];hist[p]+=1
        recent[p]+=a['published_day']>day-10
        if p in rel and in_ranges(rel[p][-1],a['ranges']):left[p].append(a)
    windows={};rows=[];keys=[]
    for (i,p),es in groups.items():
        v=es[0]['version'];vs=rel.get(p,())
        if not vs or ver(vs[-1])<=ver(v):continue
        d=deps[i];c=d['criticality']
        if i not in windows:
            dates=d['windows']
            nxt=sorted((t-wd-1)%7+1 for t in dates)
            wait=nxt[0];weekday=min(((t-wd-1)%7+1 for t in dates if t<5),default=10)
            windows[i]=(wait,weekday,len(dates),sum(t<5 for t in dates),nxt[1] if len(nxt)>1 else 14)
        wait,weekday,nwin,ncheap,second=windows[i]
        opened={e['advisory_id']:e['fix_by']-day for e in es}
        remain={a['advisory_id'] for a in left[p]}
        closed=opened.keys()-remain
        if not closed:continue
        vals=[0.]*5;over=active=urgent=0;near=200;soon=0;old=0;lik=0;from_today=0
        for aid in sorted(closed|remain.difference(opened)):
            a=adv[aid];sev=a['severity'];flag=a['exploited_day'] is not None and a['exploited_day']<=day
            age=day-a['published_day'];due=opened.get(aid,fix_by_day(0,sev))
            sign=1 if aid in closed else -1
            pred=forecast(sev,a['likelihood'],age,flag,due,wait)
            for j,x in enumerate(pred):vals[j]+=x*sign*c
            if sign==1:
                over+=pred[0]*c*(due<0);active+=pred[0]*c*flag
                urgent+=pred[0]*c*(0<=due<wait);soon+=pred[0]*c*(sev>=90)
                near=min(near,due);old=max(old,age);lik=max(lik,a['likelihood']*(not flag))
                from_today+=pred[0]*c*(age==0)
        residual=sum(a['severity']*(10 if a['exploited_day'] is not None else 1) for a in left[p])*c
        residual_age=max((day-a['published_day'] for a in left[p]),default=-1)
        lag=len(vs)-1-vs.index(v)
        incidence=(hist[p]+prevalence[p]*.07)/(day+21)
        rows.append([*vals,over,active,urgent,soon,near,old,lik,from_today,
                     residual,residual_age,len(closed),len(remain-opened.keys()),c,
                     wait,weekday,nwin,ncheap,second,wd,day,s['slots'],prevalence[p],hist[p],
                     recent[p],lag,len(vs),lag/len(vs),incidence,
                     vals[2]/(1+incidence),vals[1]/max(vals[1]+residual*wait,1)])
        keys.append((i,p,v,vs[-1]))
    return keys,rows

def pick(keys,scores,n):
    order=sorted(range(len(keys)),key=lambda j:(-scores[j],keys[j]))[:n]
    return [dict(deployment_id=keys[j][0],package=keys[j][1],version=keys[j][3]) for j in order]
