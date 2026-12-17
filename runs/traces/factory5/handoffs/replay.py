"""Synthetic handoff sequences. Strict mode is an observer, never the live dispatcher."""
import sys,datetime as dt,json
from pathlib import Path
from dataclasses import replace
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
import handoff as h
started=dt.datetime.now(dt.timezone.utc)
now=started+dt.timedelta(minutes=2)
roles=['Builder','Verifier','Evaluator','Conductor','Optimizer']
names={n:'local-'+n for n in roles}
sha={'a':'a'*40,'b':'b'*40}
def seq(s,reverse):
 entries=[]
 for j,t in enumerate(s.split()):
  verb,who={'B':('BUILD','Builder'),'V':('ACCEPT','Verifier'),'P':('PASS','Evaluator'),'R':('REJECT','Verifier'),'F':('FAIL','Evaluator'),'C':('CLOSE','Conductor'),'W':('ACCEPT','Optimizer'),'X':('PASS','Builder')}[t[0]]
  entries.append(dict(sender_id=names[who],content=h.format_record(verb,2 if t.endswith('2') else 1,sha[t[1]],[],'review'),inserted_at=(started+dt.timedelta(seconds=j)).isoformat()))
 return h.records(entries[::-1] if reverse else entries,names)
def decision(rows,variant):
 if variant=='time':rows=sorted(rows,key=lambda x:x.at)
 if variant in ('bound','checked'):
  selected=[]
  current=None
  for r in rows:
   if not h._role_ok(r) or r.stage!=1:continue
   if r.verb=='BUILD':current=r.sha
   if r.verb in ('ACCEPT','REJECT','PASS','FAIL') and r.sha!=current:continue
   if variant=='checked' and r.verb=='CLOSE':
    before=h.next_action(selected,1,dt.datetime.fromisoformat(r.at),started)[0]
    if before not in ('CLOSE:'+r.sha,'SHIP_BEST:'+r.sha):continue
   selected.append(r)
  rows=selected
 return h.next_action(rows,1,now,started)[0].split(':')[0]
cases=[
 ('valid','Ba Va Pa','CLOSE'),
 ('delayed old rejection','Ba Bb Vb Pb Ra','CLOSE'),
 ('wrong owner','Ba Wa Pa','WAIT_VERDICTS'),
 ('wrong stage','Ba Va Pa2','WAIT_VERDICTS'),
 ('mismatched revision','Ba Va Bb Pb','WAIT_VERDICTS'),
 ('duplicate build','Ba Va Ba Pa','CLOSE'),
 ('failed current build','Ba Va Fa','FIX'),
 ('corrected vote','Ba Va Fa Pa','CLOSE'),
 ('valid recorded closure','Ba Va Pa Ca','NEXT_STAGE'),
 ('votes precede build','Va Pa Ba','WAIT_VERDICTS'),
 ('one vote precedes build','Pa Ba Va','WAIT_VERDICTS'),
 ('early closure','Ba Ca','WAIT_VERDICTS'),
 ('wrong revision closure','Ba Va Pa Cb','CLOSE'),
 ('stale closure after new build','Ba Va Pa Bb Ca','WAIT_VERDICTS'),
 ('closure despite failed evaluation','Ba Va Fa Ca','FIX')]
variants=['stock','time','bound','checked']
results=[]
for title,s,expected in cases:
 r={v:decision(seq(s,False),v) for v in variants}
 assert r=={v:decision(seq(s,True),v) for v in variants}
 results.append(dict(name=title,expected=expected,**r))
score={v:sum(x['expected']==x[v] for x in results) for v in variants}
print(score)
print([(x['name'],x['stock'],x['expected']) for x in results if x['stock']!=x['expected']])
stored=json.loads(Path(__file__).with_name('synthetic-results.json').read_text())
if dict(score=score,results=results)!=stored:
 raise ValueError('replay differs from recorded synthetic results')
now=started+dt.timedelta(hours=3)
rows=seq('Ba Ca',False)
rows[-1]=replace(rows[-1],at=now.isoformat(),body='outcome: failed, nothing ACCEPTed')
before=h.next_action(rows[:1],1,now,started)[0]
after=decision(rows,'stock'),decision(rows,'checked')
print('Budget exception:',before,after)
if before!='SHIP_BEST:none' or after!=('NEXT_STAGE','SHIP_BEST'):
 raise ValueError('budget case changed')
