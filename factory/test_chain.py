"""A disposable subprocess boundary. All IDs, outputs and briefs are fixtures."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

import advance as a
import entry
import prepare
import test_advance as base

# Keep all writes inside the temporary lab directory. No real BAND binary.
STUB = r'''
import json, os, sys
from pathlib import Path
cfg=json.loads(Path('room.json').read_text())
rows=json.loads(Path('messages.json').read_text())
actor=os.environ.get("ACTOR","MLFlow")
args=sys.argv[1:]
if args==['status','--json']:
    print(json.dumps({'data':{'state':'connected','peer':{
        'agent_id':cfg['ids'][actor],'handle':cfg['handles'][actor],
        'host_sessions':[{'presence':'live','room':cfg['room']}]}}}))
elif args[:5]==['room','messages',cfg['room'],'--type','text']:
    offset=int(args[-1]) if '--cursor' in args else 0
    page=rows[::-1][offset:offset+12]
    print(json.dumps(dict(messages=page,has_more=offset+12<len(rows),next_cursor=str(offset+12))))
else:
    assert args[:3]==['send',cfg['room'],'--body-file']
    body=Path(args[3]).read_text()
    tags={}
    for role,handle in cfg['handles'].items():
        if '@'+handle in body:
            uid=cfg['ids'][role]
            tags[uid]=role
            body=body.replace('@'+handle,'@[['+uid+']]',1)
    if not tags:
        sys.exit('error: message must include at least one @handle mention')
    assert len(tags)==3
    assert not (Path(args[3]).stat().st_mode & 0o077)
    rows.append(dict(id=str(len(rows)),chat_id=cfg['room'],sender_id=cfg['ids'][actor],
        message_type='text',inserted_at=f'{len(rows):04d}',sender_type='Agent',
        content=body,mention_names=tags))
    Path('messages.json').write_text(json.dumps(rows))
    if body.startswith(os.environ.get('CRASH_AFTER','!')):
        sys.exit(17)
'''
class Chain(unittest.TestCase):
    def test_four_revisions_with_mid_delivery_crashes(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()/"workspace"
            prepare.install(root, "exposure")
            directory=str(root)
            tool=root/"factory/advance.py"
            stub=root/'band'
            stub.write_text('#!'+sys.executable+'\n'+STUB)
            stub.chmod(0o700)
            ids={r:str(uuid4()) for r in a.ROLES}
            cfg=dict(room=str(uuid4()),root=directory,ids=ids,
                     handles={r:'fixture/'+r.lower() for r in ids})
            (root/'room.json').write_text(json.dumps(cfg))
            messages=root/'messages.json'
            task=a.assignment(tool.parent,root,'exposure')
            def tag(r):
                return '@[['+ids[r]+']]'
            def add(role, body):
                rows=json.loads(messages.read_text()) if messages.exists() else []
                rows.append(dict(id=str(len(rows)),chat_id=cfg['room'],
                    sender_id=ids.get(role,'fixture'),sender_type='Agent' if role in ids else 'User',
                    message_type='text',inserted_at=f'{len(rows):04d}',content=body,
                    mention_names={uid:r for r,uid in ids.items() if tag(r) in body}))
                messages.write_text(json.dumps(rows))
            def run(expected,crash='!',post=None):
                args = ["--post",*post] if post else ["--deliver"]
                actor = a.AUTHORS[post[0]] if post else "MLFlow"
                p=subprocess.run([sys.executable,'-B',str(tool),'room.json',*args],cwd=root,
                    input=(base.VALID if post and post[0]=="MEASURE" else "synthetic evidence for CLI replay"),capture_output=True,text=True,timeout=50,
                    env={'PATH':directory+os.pathsep+os.defpath,'HOME':directory,
                         'ACTOR':actor,'CRASH_AFTER':crash,'GIT_CONFIG_NOSYSTEM':'1'})
                if expected=='DIRTY':
                    self.assertNotEqual(p.returncode,0)
                    self.assertIn('working tree moved or dirty',p.stderr)
                elif expected=='CRASH':
                    self.assertNotEqual(p.returncode,0)
                    self.assertIn('BAND send failed',p.stderr)
                else:
                    self.assertEqual((p.returncode,p.stdout.strip()),(0,expected),p.stderr)
            repo=root/'band-work/result'
            spec=root/'starfield-buildathon-2026/challenges/exposure/spec'
            spec.mkdir(parents=True)
            def git(*args):
                return a.command('git','-c','user.email=fixture@example.invalid',
                    '-c','user.name=fixture','-c','commit.gpgsign=false',
                    '-c','core.hooksPath=/dev/null',*args,cwd=repo)
            cfg.update(owner='fixture', track='exposure', practice_reuse=False, task_digest=a.digest(task))
            cfg['starter']=git('rev-parse', 'HEAD')
            (root/'room.json').write_text(json.dumps(cfg))
            add('owner',tag('MLFlow')+' '+task)
            briefs={n:f'fictional requirement {n} Δ\n'*280 for n in range(1,5)}
            for n,body in briefs.items():
                (spec/f'stage-{n}.md').write_text(body)
            run('CRASH','V3 PART 1 1/')
            run('WAIT_AUTHORS')
            expected=[]
            for n in range(1,5):
                snapshot=messages.read_bytes()
                checked=subprocess.run([sys.executable,'-B',str(tool),'room.json','--verify-parts',str(n)],
                    cwd=root,capture_output=True,text=True,timeout=10,
                    env={'PATH':directory+os.pathsep+os.defpath,'HOME':directory})
                self.assertEqual((checked.returncode,checked.stdout.strip()),(0,'VERIFIED'),checked.stderr)
                self.assertEqual(messages.read_bytes(),snapshot)
                folder=repo/f'stage-{n}'
                folder.mkdir()
                (folder/'dummy').write_text(str(n))
                for name in ("Dockerfile", "RUN.md"):
                    (folder/name).write_text("fixture")
                probe=root/'band-work/checks/live/probe'/f'{n}.py'
                probe.parent.mkdir(exist_ok=True, parents=True)
                probe.write_text("raise RuntimeError('must not execute')")
                git('add','.')
                git('commit','-qm',str(n))
                rev=git('rev-parse','HEAD')
                if n == 1:
                    run("RECORDED", post=["BASELINE","1",rev])
                    run("WAIT_AUTHORS")
                    (folder/"dummy").write_text("integrated")
                    git('commit', '-qam', 'integrate')
                    rev = git('rev-parse','HEAD')
                if n == 2:
                    run("RECORDED", post=["BUILD","2",rev])
                    run("RECORDED", post=["REPAIR","2",rev])
                    run("REPAIR")
                    (folder/"dummy").write_text("corrected in a later revision")
                    git('commit', '-qam', 'repair')
                    rev = git('rev-parse','HEAD')
                out=root/'band-work/checks/live/proof'/f'{n}-{rev}'
                out.mkdir(parents=True)
                r=dict(base.REPORT,revision=rev,implementation_stage=str(n),claimed_stage=str(n),
                       highest_contiguous=n,stages={str(j):'pass' for j in range(1,n+1)},
                       checks={str(j):base.REPORT['checks']['1'] for j in range(1,n+1)})
                (out/'report.json').write_text(json.dumps(r))
                for verb in ['BUILD','MEASURE','ACCEPT']:
                    request=[verb,str(n),rev[:12]]
                    if n==1 and verb=="BUILD":
                        (folder/"dummy").write_text("uncommitted change")
                        run("DIRTY", post=request)
                        (folder/"dummy").write_text("integrated")
                        run("CRASH","V3 BUILD 1 ",post=request)
                    run("RECORDED",post=request)
                    info=json.loads(messages.read_text())
                    self.assertEqual(sum(m["content"].splitlines()[0]==f"V3 {verb} {n} {rev}"
                                         for m in info),1)
                    self.assertEqual(info[-1]["sender_id"],ids[a.AUTHORS[verb]])
                    self.assertEqual(set(info[-1]["mention_names"]),set(ids.values())-{ids[a.AUTHORS[verb]]})
                if n==1:
                    run('CRASH','V3 CLOSE 1 ')
                if n==2:
                    run('CRASH','V3 PART 3 1/')
                run('DONE' if n==4 else 'WAIT_AUTHORS')
                expected.append(f'V3 CLOSE {n} {rev}')
            run('DONE')
            data=[m['content'] for m in json.loads(messages.read_text())]
            self.assertEqual([s.splitlines()[0] for s in data if s.startswith('V3 CLOSE')],expected)
            for n in range(1,5):
                bodies=[s for s in data if s.startswith(f'V3 PART {n} ')]
                self.assertGreater(len(bodies),1)
                self.assertEqual(''.join(b.split('\n---\n',1)[1].removesuffix('\n--- END')
                    for b in bodies),task+'\n\n'+briefs[n])

            # Use only temporary synthetic messages, never a live room.
            rows = json.loads(messages.read_text())
            names = {uid: role for role, uid in ids.items()}
            names["fixture"] = "operator"
            export = dict(scope="full", filters={}, exportedAt="fixture", room={"id":cfg["room"]},
                          messages=[dict(id=m["id"], content=m["content"], senderId=m["sender_id"],
                                         senderType=m["sender_type"], messageType=m["message_type"],
                                         insertedAt=m["inserted_at"], senderName=names[m["sender_id"]],
                                         metadata={}, threadId=None) for m in rows])
            (repo/"room.json").write_text(json.dumps(export))
            (repo/"usage.json").write_text(json.dumps(dict(models={}, sessions=0, workspace=directory)))
            for name in ("README.md", "FACTORY.md"):
                (repo/name).write_text("unit test fixture")
            git("add", ".")
            git("commit", "-qm", "local packaging fixture")
            delivery = git("rev-parse", "HEAD")
            checkout = root / "copy"
            git("clone","--no-local","-q",str(repo),str(checkout))
            kickoff = root / "starfield-buildathon-2026"
            evidence = root / "band-work/checks/live"
            self.assertEqual(entry.validate(checkout,cfg,kickoff,evidence),(delivery,4))
            # Optional organizer layout check against a disposable fixture only.
            if os.environ.get("KICKOFF"):
                cli = Path(os.environ["KICKOFF"]).resolve()
                static = subprocess.run([sys.executable, "-B", "-m", "harness", "check",
                                         str(checkout), "--track", "exposure"],
                                        cwd=cli, capture_output=True, timeout=30)
                self.assertEqual(static.returncode, 0, "organizer static check failed on fixture")
            with self.assertRaisesRegex(ValueError,"practice"):
                entry.validate(checkout,dict(cfg,practice_reuse=True),kickoff,evidence)
            with self.assertRaisesRegex(ValueError,"full download"):
                entry.records(cfg, cfg)
            with self.assertRaisesRegex(ValueError,"full download"):
                entry.records(dict(export,scope="filtered"),cfg)
            with self.assertRaisesRegex(ValueError,"owner contacted"):
                extra = dict(export["messages"][1], content="@[[aaa]]")
                entry.records(dict(export,messages=[extra]),dict(cfg,owner="aaa"))
            extra = dict(export["messages"][0], id="later", insertedAt="9999")
            (repo/"room.json").write_text(json.dumps(dict(export,messages=export["messages"]+[extra])))
            git("commit","-qam","extra owner message")
            with self.assertRaisesRegex(ValueError,"one owner dispatch"):
                entry.validate(repo,cfg,kickoff,evidence)
            (repo/"room.json").write_text(json.dumps(export))
            (repo/"stage-1/dummy").write_text("changed after closure")
            git("commit","-qam","post-close edit")
            with self.assertRaisesRegex(ValueError,"stage changed"):
                entry.validate(repo,cfg,kickoff,evidence)
            (repo/"stage-1/dummy").write_text("1")
            git("commit","-qam","restore")
            with self.assertRaisesRegex(ValueError,"stage changed"):
                entry.validate(repo,cfg,kickoff,evidence)

    def test_isolated_delivery_requires_each_claim_on_packaged_head(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            stage = out / "stage-1"
            stage.mkdir()
            report = dict(base.REPORT, revision="a"*40)
            (stage/"report.json").write_text(json.dumps(report))
            claim = dict(claimed=True, share=1.0, overshoot=None, highest_contiguous=1)
            summary = out / "summary.json"
            summary.write_text(json.dumps(dict(track="exposure", folders={"1":claim})))
            entry.review_reports(out, report["revision"], 1)
            with self.assertRaisesRegex(ValueError,"identity"):
                entry.review_reports(out, "b"*40, 1)
            with self.assertRaisesRegex(ValueError,"coverage"):
                entry.review_reports(out, report["revision"], 2)
            claim["claimed"] = False
            summary.write_text(json.dumps(dict(track="exposure", folders={"1":claim})))
            with self.assertRaisesRegex(ValueError,"not claimed"):
                entry.review_reports(out, report["revision"], 1)
