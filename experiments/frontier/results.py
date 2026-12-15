"""Verify strict pairing; compute means of rounded public raw scores, not ratios of totals."""
import csv,json,random
from statistics import mean
from table import raw
def collect(paths):
    data={}
    for path in paths:
        for s,n,v in map(str.split,open(path)):data.setdefault(int(s),{})[n]=int(v)
    return data
train=collect(['train.txt','train2.txt','train3.txt','train4.txt','train5.txt'])
d=collect(['evaluation.txt','extra.txt'])
http=json.load(open('http.json'))
bounds={int(s):int(x) for f in ['bounds.txt','bounds-extra.txt'] for s,_,x in map(str.split,open(f))}
http['forge-blind3']=[x for j in (1,4,7,10) for x in http[f'forge-part-{j}']]
seen=collect(['audit.txt'])
assert set(seen)==set(range(108201,108225))
for s,r in seen.items():assert d[s]['frontier']==r['frontier']
for n,key in [('reference','start'),('second','trial2'),('duola','duola'),('night','night'),('forge','forge'),('frontier','frontier'),('simple','pends')]:
    rows=http[n+'-blind3'] if n+'-blind3' in http else http[n+'-a']+http[n+'-b']
    assert sorted(x['seed'] for x in rows)==list(range(93501,93513))
    print(n,len(rows),max([x.get('peak',0) for x in rows],default=0))
    for x in rows:
        assert x.get('audit') and x['days']==90 and x['peak']<1,x
        s=x['seed']
        assert d[s].setdefault(key,x['loss'])==x['loss']
sets=[('http',list(range(93501,93513))),('offline',list(range(108201,108225)))]
sets.append(('combined',sets[0][1]+sets[1][1]))
fields=['start','trial2','pends','frontier','night','duola','forge','bound']
for s in bounds:d[s]['bound']=bounds[s]
with open('Exposure-36.csv','w',newline='') as f:
    out=csv.writer(f)
    out.writerow(['cohort','seed',*[k+'_loss' for k in fields],*[k+'_raw' for k in fields[1:]]])
    for cohort,ids in sets:
        print(cohort)
        for k in fields[1:]:
            if any(k not in d[s] for s in ids):continue
            scores=[raw(d[s][k],d[s]['start']) for s in ids]
            deltas=[raw(d[s]['frontier'],d[s]['start'])-sc for s,sc in zip(ids,scores)]
            print(k,round(mean(scores),4),'wins',sum(x>0 for x in deltas),'net',round(mean(deltas),4))
            if k=='trial2':
                rng=random.Random(1234)
                dist=sorted(mean(rng.choices(deltas,k=len(ids))) for _ in range(5000))
                print('paired bootstrap',dist[125],dist[-126],'loss decrease',1-sum(d[s]['frontier'] for s in ids)/sum(d[s][k] for s in ids))
        if cohort!='combined':
            for s in ids:
                x=d[s]
                assert x['bound']<=min(x[k] for k in x if k!='bound')
                out.writerow([cohort,s,*[x.get(k,'') for k in fields],*[raw(x[k],x['start']) if k in x else '' for k in fields[1:]]])
with open('training.csv','w',newline='') as f:
    out=csv.writer(f);out.writerow(['variant','mean_raw','gain_vs_trial2','wins',*sorted(train)])
    for k in sorted(next(iter(train.values()))):
        scores=[raw(train[s][k],train[s]['start']) for s in sorted(train)]
        gap=[v-raw(train[s]['trial2'],train[s]['start']) for s,v in zip(sorted(train),scores)]
        out.writerow([k,round(mean(scores),4),round(mean(gap),4),sum(x>0 for x in gap),*scores])
for name,rows in http.items():
    if name.endswith('-screen') and len(rows)==3:print(name,mean(raw(x['loss'],d[x['seed']]['start']) for x in rows))
print('previous',[(name,mean(raw(d[s][name],d[s]['start']) for s in range(81201,81207))) for name in ['trial2','frontier']])
