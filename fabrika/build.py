"""Build one portable replay. No BAND payloads are copied into the site."""
from pathlib import Path
from tempfile import TemporaryDirectory
import base64,hashlib,json,re,subprocess as sp,os
HERE=Path(__file__).resolve().parent
os.chdir(HERE)
D=Path('../runs/traces/band-run8-2026-12-21')
readme=(D/'README.md').read_text()
bundle=D/'agent-history.bundle'
assert hashlib.sha256(bundle.read_bytes()).hexdigest()=='39bfa87345d337ff868a88e6b5486b75c29c299cdcff70151d1d04fe69a9250e'
def cat(p):return Path(p).read_text()
def compress(s):return json.dumps(s,separators=(',',':'),ensure_ascii=False).replace('</','<\\/')
def pack(s):return base64.b64encode(s).decode()
roles=[]
for name,job,desc in [
    ('Conductor','Coordination','Assign the work, keep the stage ledger and close a build only when the evidence agrees.'),
    ('Builder','Implementation','Own the runnable service and integrate the policy through a stable interface.'),
    ('Optimizer','Policy search','Reduce the loss from delayed upgrades. Hand the decision module to the Builder.'),
    ('Verifier','Correctness','Check each build against the spec. A working reference implementation can pass.'),
    ('Evaluator','Performance','Test the objective on fresh quarters and time requests under load. Return a measured verdict.')]:
    doc=Path('../factory5/mandates/'+name.lower()+'.md').read_text()
    parts=re.split(r'^## (.*)\n',doc,flags=re.M)
    roles.append(dict(name=name,job=job,desc=desc,calls=int(re.search(name+r' (\d+)',readme).group(1)),
        mandate=[[t,b.strip()] for t,b in zip(parts[1::2],parts[2::2])],intro=parts[0].split('# '+name+'\n')[-1].strip()))
stages=[]
for i,(title,desc) in enumerate([
    ('Daily patch plan','Track deployed packages, match advisories and pick upgrades that fit today’s maintenance slots.'),
    ('Operations dashboard','Compare four version systems. Group shared upgrades and expose fleet status in a browser.'),
    ('Dependency chains','Follow required packages through an upgrade and reconstruct earlier exposure states.'),
    ('Late evidence','Reconcile amended advisories, late scans, accepted risk and upgrades that never landed.')],1):
    ledger=(D/f'product/factory/ledger-{i}.md').read_text()
    start=re.search(r'Stage started: .*T(\d\d:\d\d:\d\d)Z',ledger).group(1)
    end,sha=re.search(rf'^\| {i} \| (\d+:\d+:\d+) \|[^\n]+?\x60([0-9a-f]+)\x60',readme,re.M).groups()
    mid,p99,peak=re.search(r'latency p50 ([\d.]+) ms / p99 ([\d.]+) ms / max ([\d.]+) ms',ledger).groups()
    mean=re.findall(r'([a-z_]+) (?:mean )?\+([\d.]+)%',next(l for l in ledger.splitlines() if 'policy beats the' in l))
    mean=[k for k in mean if k[0]!="worst"]
    assert len(mean)==[2,2,4,5][i-1] and sha in ledger,(i,mean,sha)
    stages.append(dict(title=title,desc=desc,start=start,end=end,sha=sha,mid=mid,p99=p99,peak=peak,gains=mean,
        checks=[8,20,26,32][i-1],req=[l[6:] for l in ledger.splitlines() if l.startswith('- [x] ')],
        decisions=[l[2:] for l in ledger.split('## Decisions')[1].split('## Current')[0].splitlines() if l.startswith('- ')]))
events=[]
def add(t,r,k,s,h='',d='',src='',**meta):
    events.append(dict(t=t,r=r,k=k,s=s,h=h,d=d,src=src or f'ledger-{s}.md',**meta))
with TemporaryDirectory() as td:
    sp.run(['git','clone','--bare','-q',str(bundle.resolve()),td],check=True)
    def git(*args):return sp.check_output(['git','--git-dir='+td,*args],text=True).rstrip()
    tree=git('ls-tree','-r','--name-only','HEAD').splitlines()
    for i,s in enumerate(stages,1):
        assert not git('diff','--stat',s['sha'],'HEAD','--',f'stage-{i}')
        assert git('show',f'HEAD:factory/ledger-{i}.md')==(D/f'product/factory/ledger-{i}.md').read_text().rstrip()
    for row in git('log','--reverse','--date=format-local:%H:%M:%S','--format=%H|%ct|%an|%s').splitlines()[1:]:
        from datetime import datetime,timezone
        sha,ts,author,title=row.split('|',3)
        t=datetime.fromtimestamp(int(ts),timezone.utc).strftime('%H:%M:%S')
        r=[a['name'] for a in roles].index(author)
        s=int(re.search(r'(?:stage[- ]|ledger-)(\d)',title)[1])
        files=[rec.split('\t') for rec in git('show','--format=','--numstat',sha).splitlines() if rec]
        add(t,r,'COMMIT',s,sha[:8],title,'agent-history.bundle',files=files,full=sha)
    assert len(events)==52
    # Only authored, display-safe excerpts of the published product and its stage ledger.
    # Never emit a transcript, private path, arbitrary diff or test fixture.
    for e in events:
        n,h=e['s'],e['full']
        ledger_path=f'factory/ledger-{n}.md'
        paths=[rec[2] for rec in e['files']]
        if ledger_path in paths:
            body=git('show',f'{h}:{ledger_path}')
            def section(name):
                return body.split('## '+name+'\n',1)[1].split('\n## ',1)[0].strip()
            selected=[line[2:] for line in section('Decisions').splitlines()
                      if line.startswith('- ') and 'failed for all four seats' not in line]
            assert selected
            excerpt=re.sub(r'[0-9a-f]{40}',lambda m:m[0][:8],selected[-1])
            e['book']=dict(wait=section('Expected next record'),entry=excerpt,
                     outcome=section('Outcome'),fixes=section('Fix rounds used'),
                     checks=[i for i,line in enumerate(section('Requirements').splitlines()) if line.startswith('- [x]')])
        if e['r'] not in (1,2):continue
        # Keep only non-test definitions, public interface lines and the policy switch.
        samples=[]
        for f in paths:
            if not (f.endswith('/INTERFACE.md') or (f.endswith('.py') and 'test' not in f)):continue
            diff=git('show','--format=','--unified=0',h,'--',f).splitlines()
            lines=[]
            for line in diff:
                if not line.startswith(('+','-')):continue
                if re.match(r'^[+-]\s*(?:def \w+\([^#]*\)|class \w+|POLICY_SWITCH\s*=)',line):
                    lines.append(line[0]+' '+line[1:].lstrip().split('#')[0][:120])
            if lines:samples.append([f,lines[:14]])
        if samples:e['samples']=samples[:8]
    assert len([e for e in events if 'book' in e])==28

    for i,(a,b) in enumerate(zip(['818d8ef','ccbe139','13f5453','526d76a'],stages),1):
        file=f'stage-{i}/policy.py'
        assert not git('diff','--stat',a,b['sha'],'--',file)
        b['blob']=git('rev-parse',a+':'+file)[:10]
    assert not git('diff','--stat','261871d','3c8e37e','--','stage-4/policy.py')
    changed=git('diff','--numstat','261871d','3c8e37e','--','stage-4').splitlines()
    assert len(changed)==3
    delta=[x.split('\t') for x in changed]
    for e in events:
        if e['files']:
            assert all(len(x)==3 for x in e['files'])
    def expand(h):return git('rev-parse',h)[:8]
    add('02:04:25',-1,'DISPATCH',1,d='One task enters a fresh BAND room. Five seats take responsibility for four stages.',src='Run 8 · README')
    for n,st in enumerate(stages,1):
        add(st['start'],0,'OPEN',n,d=st['desc'])
        for role,clock in re.findall(r'(Builder|Optimizer|Evaluator|Verifier) (\d\d:\d\d:\d\d)Z',next(x for x in st['decisions'] if 'Received CONTRACT' in x)):
            add(clock,[r['name'] for r in roles].index(role),'CONTRACT',n)
        add(st['end'],0,'CLOSE',n,st['sha'],'Both verdicts are on the same build. The stage folder stays frozen.','Run 8 · README + ledger')
    timeline="""
1 02:17:48 1 BUILD 3978722
1 02:21:27 3 ACCEPT 3978722
1 02:30:30 4 PASS 3978722
1 02:59:03 2 HANDOFF 818d8ef
1 03:00:47 1 BUILD cf1e5c0
1 03:02:24 3 ACCEPT cf1e5c0
1 03:16:31 4 PASS cf1e5c0
2 03:31:30 1 BUILD 93e98d4
2 03:39:50 3 ACCEPT 93e98d4
2 03:50:58 2 HANDOFF ccbe139
2 03:52:40 1 BUILD 6f5f50b
2 03:54:01 4 PASS 93e98d4
2 03:55:34 3 ACCEPT 6f5f50b
2 04:12 0 NUDGED 6f5f50b
2 04:14:31 4 PASS 6f5f50b
3 04:34:05 1 BUILD b09fb48
3 04:37:26 3 ACCEPT b09fb48
3 04:54 0 NUDGED b09fb48
3 04:56:03 2 HANDOFF 13f5453
3 04:58:27 1 BUILD bbf571d
3 05:00:08 4 PASS b09fb48
3 05:00:29 3 ACCEPT bbf571d
3 05:16 0 NUDGED bbf571d
3 05:30:29 4 PASS bbf571d
4 05:48:07 2 HANDOFF 526d76a
4 06:05 0 NUDGED 202ab30
4 06:07:37 1 BUILD 261871d
4 06:12:25 3 ACCEPT 261871d
4 06:26:56 4 FAIL 261871d
4 06:34:49 1 BUILD 3c8e37e
4 06:37:55 3 ACCEPT 3c8e37e
4 06:38:39 1 BUILD 3c8e37e
4 06:55 0 NUDGED 3c8e37e
4 07:07:51 4 PASS 3c8e37e"""
    for line in timeline.strip().splitlines():
        n,t,r,k,h=line.split()
        assert t+'Z' in ' '.join(stages[int(n)-1]['decisions']),line
        add(t,int(r),k,int(n),expand(h))
    fix=next(e for e in events if e['h'].startswith('bcedcfb'))
    add(fix['t'],0,'FIX',4,expand('261871d'),'The Conductor records one repair round for the Builder. The ledger commit bounds the time of this request.','ledger-4.md · recorded by',bound=True)
    add('07:13:18',-1,'END',4,stages[-1]['sha'],'Last seat message. All four stage folders match the Git trees at their closing revisions.','Run 8 · README + Git')
events.sort(key=lambda e:e['t'])
for st in stages:
    assert sum(1 for e in events if e['k']=='CONTRACT')==16
    assert {e['k'] for e in events if e['h']==st['sha']} >= {'ACCEPT','PASS','CLOSE','COMMIT','BUILD'}
assert len([e for e in events if e['k']=='BUILD'])==9
info=dict(roles=roles,stages=stages,events=events,delta=delta,archive='05848bb',date='21 DEC 2026',room=False)
# Publish only selected mandate sections. Keep working instructions and raw decisions out.
for role in roles:
    role['mandate']=[p for p in role['mandate'] if p[0] in (
        'What you own','What makes you reject or escalate','How you report evidence')]
    assert len(role['mandate'])==3
for stage in stages:
    stage.pop('decisions')
    stage['req']=[r.split(' — ')[0] for r in stage['req']]
fail_line=next(l for l in ledger.splitlines() if l.startswith('- Evaluator FAIL'))
info['failure']=dict(zip(['p99','peak','limit'],re.search(
    r'p99 ([\d.]+) ms, max ([\d.]+) ms, budget (\d+) ms',fail_line).groups()))
if Path('room_extract.py').exists():
    from room_extract import apply
    apply(info,D)
fonts='\n'.join('@font-face{font-family:'+p.stem+';src:url(data:font/woff;base64,'+pack(p.read_bytes())+') format("woff");font-display:swap}' for p in sorted(Path('fonts').glob('*.woff')))
licenses='\n'.join(p.read_text() for p in sorted(Path('fonts').glob('*.txt')))
src=Path('src')
app=cat(src/'page.html').replace('%FONT%',fonts).replace('%STYLE%',cat(src/'style.css')).replace('%DATA%',compress(info)).replace('%JS%','\n'.join(cat(f) for f in sorted(src.glob('*.js'))))
app+='\n<!-- Font licenses\n'+licenses.replace('--','–')+'-->\n'
rev=hashlib.sha256(app.encode()).hexdigest()[:10]
app=app.replace('%BUILD%',rev)
Path('out').mkdir(exist_ok=True)
Path('out/index.html').write_text(app)
print(rev,len(app),len(info['events']),'events')
