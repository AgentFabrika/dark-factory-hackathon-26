import json,sys,subprocess as sp,pathlib
base=pathlib.Path(__file__).resolve().parent
def band(*args):
 p=sp.run(['band',*args,'--json'],capture_output=True,text=True,timeout=55)
 if p.returncode:
    print('band',args[:2],p.returncode,p.stderr[:170])
    raise SystemExit(1)
 return json.loads(p.stdout)
for role in sys.argv[1:]:
 assert role in ['Flow','Core','Tune','Proof']
 n='R3'+role
 handle=n.lower()
 scope='rehearse3-'+role.lower()
 x=band('--session',scope,'agent','create','--name',n,'--handle',handle,
 '--cwd',str(base/'band-work/result'),'--transport','opencode','--spawn-command',str(base/handle),'--spawn-arg','acp',
 '--runtime-model','opencode-go/deepseek-v4.1-flash','--runtime-approval','approve-all','--runtime-auth','inherit',
 '--instructions-file',str(base/'factory/mandates'/(handle+'.md')),'--git-author-name',n,'--git-author-email',handle+'@example.invalid')
 print(n,x['ok'],list(x.get('created') or {})[:15],flush=True)
