"""Online equivalent of the search policy. Uses recorded scan deadlines."""
from math import asinh,log,log1p
from collections import defaultdict,Counter
from versions import parse_version as ver,in_ranges,fix_by_day
from second import plan_starting

def rank(s,params,detail=False):
    if not s['slots']:return []
    day=s['day'];wd=day%7
    ds={d['deployment_id']:d for d in s['deployments']}
    hist=Counter();flags=defaultdict(dict)
    newest={p:max(vs,key=ver) for p,vs in s['releases'].items() if vs}
    index={p:{v:j for j,v in enumerate(sorted(vs,key=ver))} for p,vs in s['releases'].items()}
    pop=Counter(p for d in ds.values() for p in d['packages'])
    adv={}
    for a in s['advisories']:
        p=a['package'];key=a['advisory_id'];adv[key]=a
        hist[p]+=1
        if p in newest and in_ranges(newest[p],a['ranges']):flags[p][key]=a
    groups=defaultdict(dict)
    for e in s['open_exposures']:
        i=e['deployment_id'];p=e['package']
        if wd in ds[i]['windows'] and p in newest and ver(newest[p])>ver(e['version']):
            groups[i,p][e['advisory_id']]=e['fix_by']-day
    opts=[];windows={}
    # Day zero is the first day. Once the observed run outlasts the training
    # window, its terminal features no longer provide a valid end signal.
    end=max(0,(day-69)/20) if day < 90 else 0
    memo={} if len(s['open_exposures'])>6000 else None
    for (i,p),opened in groups.items():
        closed=opened.keys()-flags[p].keys()
        if not closed:continue
        d=ds[i];c=d['criticality'];running=d['packages'][p]
        if i not in windows:
            dates=d['windows']
            wait=min((k-wd-1)%7+1 for k in dates)
            cheap=min(((k-wd-1)%7+1 for k in dates if k<5),default=10)
            windows[i]=wait,cheap,len(dates)
        wait,cheap,num=windows[i]
        if memo is not None:
            signature=(p,running,c,wait,cheap,num,tuple(opened.items()))
            if signature in memo:
                opts.append((-memo[signature],i,p))
                continue
        residual=sum(a['severity']*(10 if a['exploited_day'] is not None and a['exploited_day']<=day else 1) for a in flags[p].values())*c
        today=week=horizon=later=active=over=pre=proba=0.
        for key in sorted(closed|(flags[p].keys()-opened.keys())):
            a=adv[key];sev=a['severity'];age=day-a['published_day']
            due=opened.get(key,fix_by_day(0,sev))
            known=a['exploited_day'] is not None and a['exploited_day']<=day
            risk=c*sev*(10 if known else 1)*(1 if key in closed else -1)
            expected=risk*(1 if known else 1+3.15*a['likelihood']*.001/(1+age/3))
            immediate=risk*(5 if due<0 else 1)
            today+=immediate
            week+=expected*(1+4*min(1,max(0,(wait+5-due)/(wait+6))))*(1.7 if due<0 else 1)
            horizon+=expected*(1+4*min(1,max(0,(20-due)/21)))
            later+=expected*(1+4*min(1,max(0,(35-due)/36)))
            if known:active+=immediate
            if due<0:over+=immediate
            if 0<=due<wait:pre+=risk
            proba+=expected-risk
        lag=len(index[p])-1-index[p][running]
        freq=(hist[p]+pop[p]*.07)/(day+21)
        discount=(max(wait,2)+1)/(max(wait,2)+11) if residual else 1
        prior=week*(1+.06*(wait-1))*(2.3 if cheap==10 else 1)*discount*(1-.35*min(1,hist[p]/20))/(1+.6*freq)
        den=max(100,today)
        row=(asinh(prior/100),asinh(today/300),asinh(horizon/450),asinh(later/700),
             active/den,over/den,pre/den,proba/den,int(bool(residual)),(wait-4)/3 if residual else 0,
             log1p(residual/300),wait/7,int(cheap==10),(cheap-wait)/7,int(num==1),int(num==7),
             (c-3)/2,min(1,freq),pop[p]/100,min(1,hist[p]/20),log(len(closed)),min(1,lag/6),
             lag/len(index[p]),end*(cheap==10),end*bool(residual),end*(wait-1)/6)
        if len(params)>26:
            popularity=pop[p]/100
            level=(c-3)/2
            part=int(bool(residual));life=min(1,day/30)
            urgent=asinh(today/500);nw=(wait-1)/6
            near=min(opened[k] for k in closed)
            row+= (popularity**2,popularity*level,popularity*nw,part*popularity,
                   part*(cheap==10),part*urgent,part*(5-c)/4,(cheap==10)*urgent,
                   nw*urgent,life*popularity,life*level,end*popularity,end*urgent,
                   end*asinh(later/700),int(wd>=5 and cheap==1),int(wd==4 and wait<=2),
                   0 if near<0 else max(0,(14-near)/14),min(1,lag/4)*popularity,
                   max(0,(10-day)/10)*popularity)
        score=sum(a*b for a,b in zip(row,params))
        if memo is not None:memo[signature]=score
        opts.append((-score,i,p))
    if detail:return {(i,p):-v for v,i,p in opts}
    opts.sort()
    return [dict(deployment_id=i,package=p,version=newest[p]) for _,i,p in opts[:s['slots']]]
