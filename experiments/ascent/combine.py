import csv, statistics as st,json
def readcsv(f):
    return list(csv.DictReader(open(f)))
rows=readcsv('Exposure-Shifts.csv')
guards={(r['seed'],r['mode']):r for r in readcsv('guard.csv')}
assert len(guards)==30 and len(rows)==24
with open('../horizon/shifts.csv','w') as f:
    w=csv.writer(f)
    w.writerow('panel seed start_loss v3_loss v4_loss v4plus_loss horizon_loss v3 v4 v4plus horizon peak guard_days'.split())
    for r in sorted(rows,key=lambda r:r['seed']):
        s=r['seed']
        e=guards[s,'exact']
        if e['guard_days']=='0': assert e['loss']==r['v4plus_loss']
        v=guards.get((s,'ablate'),e)
        losses=[int(x) for x in [r['start_loss'],r['v3_loss'],r['v4_loss'],e['loss'],v['loss']]]
        w.writerow([r['panel'],s,*losses,*[round(100*max(0,1-x/losses[0]),1) for x in losses[1:]],e['peak'],e['guard_days']])
for f,key,fields in [('shifts.csv','panel',['v3','v4','v4plus','horizon']),('holdout.csv','days',['v4plus','horizon'])]:
 d=readcsv('../horizon/'+f)
 for panel in sorted(set(x[key] for x in d))+['all']:
    p=[r for r in d if panel in (r[key],'all')]
    print(f,panel,len(p),[round(st.mean(float(r[k]) for r in p),3) for k in fields],sum(int(r['horizon_loss'])<int(r['v4plus_loss']) for r in p),round((1-sum(int(r['horizon_loss']) for r in p)/sum(int(r['v4plus_loss']) for r in p))*100,3))
http=[json.loads(l) for l in open('../horizon/http.jsonl')]
losses={int(r['seed']):int(r['horizon_loss']) for r in d}
losses[340001]=int(readcsv('Exposure-72.csv')[0]['v4plus_loss'])
assert len(http)==3 and all(r['audit'] and r['loss']==losses[r['seed']] for r in http)
print(sum(r['calls'] for r in http),max(r['peak'] for r in http))
