"""No peer calls. Emit one local dispatch, reject room or workspace drift."""
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

import advance
import prepare
from test_advance import REPORT


class Binding(TestCase):
    def setUp(self):
        td=TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root=Path(td.name)
        self.here=self.root/'factory'
        self.repo=self.root/'band-work/result'
        self.here.mkdir()
        original=Path(advance.__file__).parent
        for f in original.glob('TASK*.txt'):
            shutil.copy(f,self.here)
        for d in [self.here,self.repo]:
            shutil.copytree(original/'mandates',d/'mandates')
        for t in ['toy','exposure']:
            spec=self.root/'starfield-buildathon-2026/challenges'/t/'spec'
            spec.mkdir(parents=True)
            (spec/'stage-1.md').write_text('q'*1895)
        self.owner=str(uuid4())
        self.room=str(uuid4())
        self.ids={r:str(uuid4()) for r in advance.ROLES}
        self.members=[self.owner,*self.ids.values()]
        self.cwd=self.repo
        self.other_room=None
        self.presence="live"
        self.parked=False
        self.masked=False
        self.host_model="opencode-go/deepseek-v4.1-flash"
        self.provider=None

    def command(self,*args,cwd=None):
        if args[0]=='git':
            if args[1]=='ls-tree':
                return "\n".join(f"mandates/{r.lower()}.md" for r in advance.ROLES)
            if args[1]=='rev-list':
                return "1"
            return 'f'*40 if args[1]=='rev-parse' else ''
        if args[1]=='whoami':
            return json.dumps({'id': self.owner})
        if args[1]=='room':
            self.assertEqual(args[2:4],('participants',self.room))
            return '\n'.join(f'account [member] display name (Agent; id={i})' for i in self.members)
        self.assertEqual(args[1],'--session')
        role=args[2]
        if args[3:5] == ("runtime","settings"):
            self.assertEqual(args[5:],("--host-session","fresh-"+role))
            if not self.parked:
                return '{}'
            self.assertTrue(self.masked)
            return json.dumps(dict(model=self.host_model,approval_policy="approve-all"))
        peer=dict(agent_name=role,agent_id=self.ids[role],handle='local/'+role.lower(),
                  host_sessions=[dict(id="fresh-"+role,room=self.room,presence=self.presence,provider_session_id=self.provider,
                  runtime=dict(spawn=dict(command=str(self.root/role.lower()),cwd=str(self.repo)),
                               thread=dict(model=None if self.masked else self.host_model,approval_policy="approve-all")) if self.parked else {}),dict(room=self.other_room)],cwd=str(self.cwd))
        return json.dumps({'data':dict(state='connected',peer=peer)})

    def invoke(self,track,events=(),alerts=()):
        argv=['prepare.py',self.room,'--root',str(self.root),'--track',track,'--sessions',*advance.ROLES]
        with patch.object(prepare, 'check_mount'),patch.object(prepare,'__file__',str(self.here/'prepare.py')),patch.object(sys,'argv',argv),patch.object(prepare,'command',self.command),patch.object(prepare,'history',side_effect=lambda room,channel: events if channel=='text' else alerts):
            prepare.main()
        cfg=json.loads((self.here/'room.json').read_text())
        cfg['task']=advance.assignment(self.here,self.root,track)
        return cfg

    def test_toy_full_brief_in_one_message(self):
        cfg=self.invoke('toy')
        self.assertIn('challenges/toy/spec',cfg['task'])
        self.assertNotIn('advance.py',cfg['task'])
        self.assertIn(str(self.root),cfg['task'])
        self.assertEqual(cfg['task_digest'],advance.digest(cfg['task']))
        self.assertEqual(len(advance.parts(cfg,1,lambda n:'q'*1895)),1)
        self.assertEqual(cfg['owner'],self.owner)
        with self.assertRaises(ValueError):
            self.invoke('toy')

    def test_no_cross_track_evidence(self):
        toy=dict(REPORT,track='toy')
        advance.check_report(toy,1,toy['revision'],'toy')
        with self.assertRaises(ValueError):
            advance.check_report(toy,1,toy['revision'],'exposure')
        with self.assertRaises(ValueError):
            advance.check_report(REPORT,1,REPORT['revision'],'toy')

    def test_author_must_match_owner(self):
        cfg=self.invoke('exposure')
        m=dict(id='1',sender_type='User',sender_id=str(uuid4()),inserted_at='01',
               chat_id=self.room,message_type='text',content='@[['+self.ids['MLFlow']+']] '+cfg['task'])
        with self.assertRaisesRegex(ValueError,'wrong dispatch'):
            advance.index([m],cfg)

    def test_bound_parked_runtime_can_receive_first_mention(self):
        self.presence = "dormant"
        self.parked = True
        self.assertEqual(self.invoke("exposure")["room"],self.room)

    def test_masked_model_requires_the_bound_hosts_settings(self):
        self.presence = "dormant"
        self.parked = self.masked = True
        self.host_model = "another-model"
        with self.assertRaisesRegex(ValueError, "parked seat"):
            self.invoke("exposure")
        self.host_model = "opencode-go/deepseek-v4.1-flash"
        self.assertEqual(self.invoke("exposure")["room"], self.room)

    def test_stopped_or_reused_seats_cannot_prepare(self):
        for self.presence, self.provider in [("dormant",None), ("live","old")]:
            with self.assertRaisesRegex(ValueError, "fresh context"):
                self.invoke("toy")
            self.assertFalse((self.here/"dispatch.txt").exists())

    def test_docker_must_return_expected_digest(self):
        cli = self.root / "harness/cli.py"
        cli.parent.mkdir()
        cli.write_text("fixture")
        with patch.object(prepare, "command", return_value="empty") as run:
            with self.assertRaisesRegex(ValueError,"Docker"):
                prepare.check_mount(self.root,"toy","local")
            self.assertIn("--network=none",run.call_args.args)
            self.assertIn("--pull=never",run.call_args.args)

    def test_wrong_workdir(self):
        self.cwd=self.root
        with self.assertRaises(ValueError):
            self.invoke('toy')

    def test_extra_person(self):
        self.members.append(str(uuid4()))
        with self.assertRaisesRegex(ValueError,'membership'):
            self.invoke('toy')

    def test_other_room(self):
        self.other_room=str(uuid4())
        with self.assertRaisesRegex(ValueError,'elsewhere'):
            self.invoke('toy')

    def test_attention_before_dispatch(self):
        with self.assertRaisesRegex(ValueError, "empty rehearsal"):
            self.invoke("exposure", alerts=[dict(message_type="attention")])
        self.assertFalse((self.here/"dispatch.txt").exists())

    def test_permission_setup_before_dispatch(self):
        e=dict(message_type="system",system_event="agent_permissions_changed",
               sender_id=self.ids["MLCore"],sender_type="Agent",chat_id=self.room)
        self.invoke("exposure",[e])

    def test_reject_any_prior_work_or_foreign_setup(self):
        e=dict(message_type="system",system_event="agent_permissions_changed",
               sender_id=self.ids["MLCore"],sender_type="Agent",chat_id=self.room)
        for k,v in (("message_type","text"),("sender_id",str(uuid4())),
                    ("system_event","other"),("chat_id",str(uuid4())),("sender_type","User")):
            with self.subTest(k=k), self.assertRaisesRegex(ValueError,"empty rehearsal"):
                self.invoke("exposure",[e,dict(e,**{k:v})])


class ParkedTemplates(TestCase):
    def test_only_an_empty_distinct_development_session(self):
        root = Path('/home/lab/new-room')
        repo = root/'band-work/result'
        def seat(room, root):
            return dict(room=room, presence='dormant',provider_session_id=None,
                        runtime=dict(spawn=dict(cwd=str(root/'band-work/result'),
                                               command=str(root/'mlcore'))))
        target=seat('new',root)
        prior=seat('old',Path('/home/lab/old-room'))
        def check(*items):
            prepare.practice_binding(dict(host_sessions=list(items)), 'new',repo,"MLCore")
        check(prior,target)
        for items in [[prior], [prior,target,target], [target,dict(prior,presence="live")],
                      [prior,dict(target,provider_session_id="stale")], [prior,dict(prior,room='new')],
                      [dict(target,room="stale"),target]]:
            with self.assertRaises(ValueError):
                check(*items)


class LinearHistory(TestCase):
    def test_published_build_survives_amend_and_allows_followup(self):
        import subprocess
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            def git(*args, check=True):
                return subprocess.run(
                    ["git", "-c", "user.name=Writer", "-c", "user.email=writer@example.invalid",
                     "-c", "commit.gpgsign=false", "-c", "core.hooksPath="+str(path/".git/hooks"),
                     *args], cwd=path, text=True, capture_output=True, check=check)
            git("init", "-q", "-b", "main")
            hook = path/".git/hooks/reference-transaction"
            hook.parent.mkdir(exist_ok=True)
            shutil.copyfile(Path(prepare.__file__).with_name("reference-transaction"),hook)
            hook.chmod(0o700)
            git("commit","--allow-empty","-qm","initial")
            git("commit","--allow-empty","-qm","build")
            before = git("rev-parse","HEAD").stdout.strip()
            refused=git("commit","--amend","--allow-empty","--no-verify","-qm","changed",check=False)
            self.assertNotEqual(refused.returncode,0)
            self.assertEqual(git("rev-parse","HEAD").stdout.strip(),before)
            self.assertNotEqual(git("update-ref","refs/heads/main","HEAD~1",check=False).returncode,0)
            git("commit","--allow-empty","-qm","repair")
            self.assertEqual(git("rev-parse","HEAD^").stdout.strip(),before)


class Provenance(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.git("init", "-q")
        (self.repo/"mandates").mkdir()
        (self.repo/"mandates"/"author.md").write_text("role")
        self.start = self.commit()
        (self.repo/"stage-1").mkdir()
        self.product = self.repo/"stage-1"/"code"
        self.product.write_text("original")
        self.first = self.commit()

    def git(self, *args):
        return advance.command("git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                               "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
                               *args, cwd=self.repo)

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "test")
        return self.git("rev-parse","HEAD")

    def verify(self, n, head, events=()):
        advance.check_lineage(self.repo, self.start, n, head, events)

    def test_unreachable_build_is_caught_even_after_a_valid_repair(self):
        self.git("reset","--soft",self.start)
        self.product.write_text("different")
        with self.assertRaisesRegex(ValueError, "history"):
            self.verify(1, self.commit(), [("BUILD", 1, self.first)])

    def test_earlier_stage_edit_cannot_be_hidden_by_reverting(self):
        self.product.write_text("changed")
        self.commit()
        self.product.write_text("original")
        (self.repo/"stage-2").mkdir()
        (self.repo/"stage-2"/"code").write_text("next")
        with self.assertRaisesRegex(ValueError, "protected"):
            self.verify(2, self.commit(), [("CLOSE",1,self.first)])

    def test_copy_followed_by_two_authors_and_repair(self):
        shutil.copytree(self.repo/"stage-1", self.repo/"stage-2")
        self.commit()
        (self.repo/"stage-2"/"component").write_text("first")
        build = self.commit()
        (self.repo/"stage-2"/"component").write_text("fixed")
        self.verify(2, self.commit(), [("BUILD",1,self.first), ("CLOSE",1,self.first),
                    ("BUILD",2,build), ("REJECT",2,build)])

    def test_committed_next_stage_then_removed(self):
        folder=self.repo/"stage-2"
        folder.mkdir()
        (folder/"code").write_text("early")
        self.commit()
        (folder/"code").unlink()
        with self.assertRaisesRegex(ValueError,"protected"):
            self.verify(1,self.commit())

    def test_no_mandate_drift_or_nested_links(self):
        (self.repo/"stage-1"/"link").symlink_to("code")
        with self.assertRaisesRegex(ValueError,"link"):
            self.verify(1,self.commit())
        (self.repo/"stage-1"/"link").unlink()
        (self.repo/"mandates"/"author.md").write_text("changed")
        with self.assertRaisesRegex(ValueError,"protected"):
            self.verify(1,self.commit())


class Install(TestCase):
    def test_minimal_dispatch_free_kit_for_each_track(self):
        with TemporaryDirectory() as tmp:
            for track, task in (("exposure","TASK.txt"),("toy","TASK-toy.txt")):
                target = Path(tmp).resolve()/track
                with patch.object(prepare, "history", side_effect=AssertionError):
                    prepare.install(target, track)
                kit = target/"factory"
                self.assertEqual({p.name for p in kit.iterdir()},
                                 {"advance.py", "prepare.py", task, "mandates"})
                self.assertFalse((kit/"room.json").exists())
                for role in advance.ROLES:
                    self.assertEqual((target/role.lower()).resolve(),target/"launch")
                prepare.check_starter(target/"band-work/result")
                with self.assertRaises(FileExistsError):
                    prepare.install(target, track)
                (target/"band-work/result/unexpected").write_text("stale")
                with self.assertRaisesRegex(ValueError,"unexpected starter"):
                    prepare.check_starter(target/"band-work/result")
