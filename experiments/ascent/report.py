"""Strict cross-checks and paired statistics. Run in this directory."""
from collections import defaultdict
import csv,json,random,statistics
from table import raw
from pathlib import Path

def rows(*paths):
    for p in paths:
        for l in Path(p).read_text().splitlines():
            s,k,v=l.split()
            yield int(s),k,int(v)
d=defaultdict(dict)
for s,k,v in rows('panel.txt','oldfusion.txt'):
    assert k not in d[s]
    d[s][k]=v
guard=[list(map(int,line.split())) for line in Path('guard.txt').read_text().splitlines()]
assert {s for s,_,_,_ in guard}==set(d) and len(guard)==72
assert all(not used and d[s]['fusion0.12']==loss for s,loss,peak,used in guard)
old=[]
for x in csv.DictReader(open('previous.csv')):
    s=int(x['seed']);old.append(s)
    d[s].update(start=int(x['start_loss']),v3=int(x['frontier_loss']),upper=int(x['bound_loss']))
for s,_,loss in rows('recomputed.txt'):assert d[s]['upper']==loss
for s,_,loss in rows('testbounds.txt'):d[s]['upper']=loss
fresh=list(range(340001,340037))
assert set(d)==set(old+fresh) and len(old)==36
assert all(0<=x['upper']<=min(x[k] for k in ('v3','v4','fusion0.12')) for x in d.values())
for k,entries in json.load(open('http.json')).items():
    key={'reference':'start','frontier':'v3','plus':'fusion0.12','v4':'v4'}[k]
    assert sorted(r['seed'] for r in entries)==fresh[:12]
    for r in entries:
        assert r['days']==90 and r['audit'] and r['peak']<1 and r['loss']==d[r['seed']][key]
    print(k,'slowest ms',max(r['peak'] for r in entries)*1000)
final=json.load(open('final.json'))
assert sorted(x['seed'] for x in final['http'])==fresh[:12]
assert all(r['days']==90 and r['audit'] and r['peak']<1 and r['loss']==d[r['seed']]['fusion0.12'] for r in final['http'])
assert len(final['dense'])==6 and all(x['rows']==180000 and x['ms']<1000 for x in final['dense'])
print('guarded HTTP peak',max(x['peak'] for x in final['http']),'dense peak ms',max(x['ms'] for x in final['dense']))
seen=set()
for s,k,x in rows('audit.txt'):
    assert d[s][k]==x
    seen.add((s,k))
assert seen=={(s,k) for s in fresh[12:] for k in ('v4','fusion0.12')}
names=['start','v3','v4','fusion0.12','upper']
def scores(s):return [raw(d[s][k],d[s]['start']) for k in names[1:]]
with open('Exposure-72.csv','w',newline='') as f:
    out=csv.writer(f)
    out.writerow(['panel','seed','start_loss','v3_loss','v4_loss','v4plus_loss','lower_bound_loss','v3','v4','v4plus','score_upper_bound'])
    for group,ids in [('fresh_http',fresh[:12]),('fresh_sim',fresh[12:]),('prior',old)]:
        for s in ids:out.writerow([group,s,*[d[s][k] for k in names],*scores(s)])
for ids in (fresh[:12],fresh[12:],fresh,old):
    print(ids[0],len(ids),[round(statistics.mean(z),5) for z in zip(*(scores(s) for s in ids))])
    for a,b in [(2,0),(2,1),(1,0)]:
        gap=[scores(s)[a]-scores(s)[b] for s in ids]
        rng=random.Random(3241)
        boot=sorted(statistics.mean(rng.choices(gap,k=len(ids))) for _ in range(5000))
        print(names[a+1],names[b+1],sum(x>0 for x in gap),sum(x<0 for x in gap),round(statistics.mean(gap),4),
              round(boot[125],4),round(boot[-126],4),round(1-sum(d[s][names[a+1]] for s in ids)/sum(d[s][names[b+1]] for s in ids),5))
