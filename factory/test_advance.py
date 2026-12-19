"""Offline event replay. No BAND executable, network or production files required."""

import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

import advance as a
from test_transport import VALID

REPORT = json.loads(Path(__file__).with_name("sample-report.json").read_text())
REV = REPORT["revision"]


class Replay(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        ids = {
            r: str(i + 1) * 8 + "-aaaa-bbbb-cccc-123456789abc"
            for i, r in enumerate(a.ROLES)
        }
        self.cfg = dict(
            ids=ids, owner="owner", room="rehearsal", task="deliver four stages"
        )
        self.log = []
        self.opened = []
        self.sent = []
        self.head = REV
        self.add("owner", "@[[" + ids["MLFlow"] + "]] " + self.cfg["task"])
        self.report = copy.deepcopy(REPORT)
        self.assertEqual(self.run_once(), "WAIT_AUTHORS")
        self.sent.clear()

    def spec(self, n):
        self.opened.append(n)
        return ("requirements " + str(n) + "\n") * 620

    def add(self, role, body):
        ids = self.cfg["ids"]
        self.log.append(
            dict(
                id=str(len(self.log)),
                chat_id="rehearsal",
                inserted_at=f"{len(self.log):05d}",
                message_type="text",
                content=body,
                sender_id=ids.get(role, role),
                sender_type="User" if role == "owner" else "Agent",
                mention_names={
                    v: r for r, v in ids.items() if "@[[" + v + "]]" in body
                },
            )
        )

    def post(self, body):
        self.sent.append(body.splitlines()[0])
        self.add("MLFlow", body)

    def vote(self, kind, n=1, rev=None):
        actor = a.AUTHORS[kind]
        peers = a.recipients(self.cfg, tuple(r for r in a.ROLES if r != actor))
        evidence = VALID if kind == "MEASURE" else "evidence"
        self.add(actor, f"V3 {kind} {n} {rev or self.head}\n{peers}\n{evidence}")

    def ready(self, n=1):
        for k in ("BUILD", "MEASURE", "ACCEPT"):
            self.vote(k, n)

    def decide(self, log):
        def check(n, h, old):
            if n == 1:
                a.check_report(self.report, n, h)

        return a.next_step(self.cfg, log, self.head, check, self.spec)

    def run_once(self, sender=None):
        return a.reconcile(
            self.cfg, lambda: self.log[:], self.decide, sender or self.post, self.root
        )

    def received(self, n=1):
        return a.next_step(self.cfg, self.log, self.head, self.fail, self.spec,
                           verify_parts=n)

    def test_out_of_order_measurement_cannot_prime_future_build(self):
        self.vote("MEASURE")
        self.vote("BUILD")
        self.vote("ACCEPT")
        with self.assertRaises(ValueError):
            self.run_once()

    def test_recipient_verifies_exact_parts_without_delivery(self):
        before = copy.deepcopy(self.log)
        self.assertEqual(self.received(), ("VERIFIED", None))
        self.assertEqual(self.log, before)
        self.assertEqual(self.sent, [])

    def test_recipient_waits_when_incomplete(self):
        self.log.pop()
        self.assertEqual(self.received(), ("INCOMPLETE", None))
        self.log = self.log[:1]
        self.opened.clear()
        self.assertEqual(self.received(), ("INCOMPLETE", None))
        self.assertEqual(self.opened, [])

    def test_recipient_must_not_read_future_material(self):
        self.opened.clear()
        with self.assertRaisesRegex(ValueError, "open stage"):
            self.received(2)
        self.assertEqual(self.opened, [])

    def test_recipient_rejects_changed_part_or_missing_mention(self):
        self.log[-1]["content"] += "!"
        with self.assertRaisesRegex(ValueError, "altered"):
            self.received()
        self.log[-1]["mention_names"] = {}
        with self.assertRaisesRegex(ValueError, "recipient"):
            self.received()

    def test_accepted_but_missing_close(self):
        self.ready()
        self.assertEqual(self.decide(self.log)[0], "CLOSE")
        self.assertNotIn(2, self.opened)
        self.assertEqual(self.run_once(), "WAIT_AUTHORS")
        self.assertEqual(self.sent[0], "V3 CLOSE 1 " + REV)
        self.assertTrue(self.sent[1].startswith("V3 PART 2 1/"))
        self.assertNotIn(3, self.opened)
        self.sent.clear()
        self.run_once()
        self.assertEqual(self.sent, [])

    def test_crash_after_remote_delivery(self):
        self.ready()

        def crash(body):
            self.post(body)
            raise ConnectionError()

        with self.assertRaises(ConnectionError):
            self.run_once(crash)
        self.assertNotIn(2, self.opened)
        self.run_once()
        self.assertEqual(sum(x.startswith("V3 CLOSE") for x in self.sent), 1)

    def test_partial_assignment(self):
        self.ready()

        def crash(body):
            self.post(body)
            if body.startswith("V3 PART"):
                raise ConnectionError()

        with self.assertRaises(ConnectionError):
            self.run_once(crash)
        self.run_once()
        self.assertEqual(len(set(self.sent)), len(self.sent))
        self.assertEqual(len(self.sent), 1 + len(a.parts(self.cfg, 2, self.spec)))

    def test_no_automatic_double_send_when_delivery_unknown(self):
        self.ready()

        def lost(_):
            raise TimeoutError()

        with self.assertRaises(TimeoutError):
            self.run_once(lost)
        self.assertEqual(self.run_once(), "UNCERTAIN")
        self.assertFalse(self.sent)

    def test_reject_beats_accept(self):
        self.ready()
        self.vote("REJECT")
        self.assertEqual(self.run_once(), "REPAIR")
        self.assertFalse(self.sent)

    def test_stale_acceptance(self):
        self.ready()
        self.head = "f" * 40
        self.assertEqual(self.run_once(), "WAIT_AUTHORS")
        self.assertFalse(self.sent)

    def test_wrong_recipient(self):
        self.ready()
        self.log[-1]["mention_names"] = {}
        with self.assertRaises(ValueError):
            self.run_once()

    def test_untrusted_acceptance(self):
        self.ready()
        self.log[-1]["sender_id"] = self.cfg["ids"]["MLCore"]
        with self.assertRaises(ValueError):
            self.run_once()

    def test_unrelated_room(self):
        self.ready()
        self.log[-1]["chat_id"] = "other"
        with self.assertRaises(ValueError):
            self.run_once()

    def test_unexpected_human(self):
        self.ready()
        self.add("owner", "continue")
        with self.assertRaises(ValueError):
            self.run_once()

    def test_quoted_receipt_does_not_count(self):
        self.ready()
        self.log[-1]["content"] = "example\n" + self.log[-1]["content"]
        self.assertEqual(self.run_once(), "WAIT_REVIEW")

    def test_corrected_handoff_after_slow_read_repair(self):
        old = "7" * 40
        self.vote("BUILD", rev=old)
        self.vote("MEASURE", rev=old)
        self.add("MLProof", "Read timeout. Please investigate.")
        self.add("MLCore", f"@[[{self.cfg['ids']['MLFlow']}]] V3 BUILD 1 {REV}\nchanged reads")
        self.assertEqual(self.decide(self.log), ("WAIT_AUTHORS", None))
        self.vote("BUILD")
        self.vote("BUILD")
        self.vote("MEASURE", rev=old)
        self.assertEqual(self.decide(self.log), ("WAIT_AUTHORS", None))
        self.vote("MEASURE")
        self.assertEqual(self.decide(self.log), ("WAIT_REVIEW", None))
        self.vote("ACCEPT")
        self.assertEqual(self.decide(self.log)[0], "CLOSE")
        self.assertFalse(self.sent)
        self.assertNotIn(2, self.opened)

    def test_mismatch(self):
        self.ready()
        for key, val in [
            ("revision", "e" * 40),
            ("mode", "host"),
            ("claimed_stage", 2),
            ("state", "aborted"),
            ("overshoot", 2),
            ("stages", {"1": "fail"}),
        ]:
            with self.subTest(key=key):
                self.report = dict(REPORT, **{key: val})
                with self.assertRaises(ValueError):
                    self.run_once()
                self.assertNotIn(2, self.opened)

    def test_skip_not_pass(self):
        self.ready()
        self.report["checks"]["1"]["skipped"] = 1
        with self.assertRaises(ValueError):
            self.run_once()

    def test_high_probe_is_separate(self):
        self.ready()
        self.report["probe"] = {"2": "fail"}
        self.assertEqual(self.decide(self.log)[0], "CLOSE")

    def test_concurrent_owner(self):
        self.ready()

        def concurrent(body):
            with self.assertRaises(BlockingIOError):
                self.run_once()
            self.post(body)

        self.run_once(concurrent)
        self.assertEqual(len(self.sent), len(set(self.sent)))

    def test_head_moves_before_send(self):
        self.ready()

        def change(messages):
            action = self.decide(messages)
            self.head = "e" * 40
            return action

        self.assertEqual(
            a.reconcile(self.cfg, lambda: self.log, change, self.post, self.root),
            "MOVED",
        )
        self.assertFalse(self.sent)

    def test_prearmed(self):
        self.vote("BUILD")
        self.vote("MEASURE")
        with patch.object(a.time, "sleep", side_effect=lambda _: self.vote("ACCEPT")):
            result = a.reconcile(
                self.cfg,
                lambda: self.log[:],
                self.decide,
                self.post,
                self.root,
                watch=10,
            )
        self.assertEqual(result, "WAIT_AUTHORS")
        self.assertTrue(self.sent[0].startswith("V3 CLOSE 1 "))

    def test_observed_handoff_gap(self):
        # Elapsed seconds since the 15:59:13 integrated handoff, local clock.
        # Replay the decision as a typed receipt, without another model turn.
        self.vote("BUILD")
        self.vote("MEASURE")
        clock = [0]

        def advance(seconds):
            before = clock[0]
            clock[0] += seconds
            if before < 309 <= clock[0]:
                self.vote("ACCEPT")

        with (
            patch.object(a.time, "sleep", side_effect=advance),
            patch.object(a.time, "monotonic", side_effect=lambda: clock[0]),
        ):
            result = a.reconcile(
                self.cfg,
                lambda: self.log[:],
                self.decide,
                self.post,
                self.root,
                watch=600,
            )
        self.assertEqual(result, "WAIT_AUTHORS")
        self.assertEqual(clock[0], 310)
        self.assertEqual(self.sent[0], "V3 CLOSE 1 " + REV)
        self.assertTrue(self.sent[1].startswith("V3 PART 2 1/"))

    def test_first_real_toy_gap_and_recipient_list(self):
        # The first real toy handoff took 362 s to measure and 666 s to accept.
        self.vote("BUILD")
        clock = [0]
        def tick(seconds):
            old = clock[0]
            clock[0] += seconds
            for delta, kind in [(362, "MEASURE"), (666, "ACCEPT")]:
                if old < delta <= clock[0]:
                    self.vote(kind)
        with patch.object(a.time, "sleep", side_effect=tick), patch.object(
            a.time, "monotonic", side_effect=lambda: clock[0]
        ):
            result = a.reconcile(self.cfg, lambda: self.log[:], self.decide,
                                 self.post, self.root, watch=900)
        self.assertEqual((result,clock[0]),("WAIT_AUTHORS",670))
        closed = [r for r in self.log if r["content"].startswith("V3 CLOSE")]
        self.assertEqual(len(closed), 1)
        self.assertEqual(set(closed[0]["mention_names"].values()),set(a.ROLES[1:]))
        self.assertTrue(self.sent[1].startswith("V3 PART 2 1/"))

    def test_silence_is_not_acceptance(self):
        self.vote("BUILD")
        self.vote("MEASURE")
        clock = [0]

        def advance(seconds):
            clock[0] += seconds

        with (
            patch.object(a.time, "sleep", side_effect=advance),
            patch.object(a.time, "monotonic", side_effect=lambda: clock[0]),
        ):
            result = a.reconcile(
                self.cfg,
                lambda: self.log[:],
                self.decide,
                self.post,
                self.root,
                watch=600,
            )
        self.assertEqual(result, "WAIT_REVIEW")
        self.assertFalse(self.sent)
        self.assertEqual(clock[0], 600)

    def test_repair_new_commit(self):
        self.vote("BUILD")
        self.vote("MEASURE")
        self.vote("REJECT")
        self.assertEqual(self.run_once(), "REPAIR")
        self.head = "9" * 40
        self.report["revision"] = self.head
        self.vote("BUILD")
        self.assertEqual(self.run_once(), "WAIT_AUTHORS")
        self.vote("MEASURE")
        self.assertEqual(self.run_once(), "WAIT_REVIEW")
        self.vote("ACCEPT")
        self.run_once()
        self.assertEqual(self.sent[0], "V3 CLOSE 1 " + self.head)

    def test_first_author_watch_covers_delayed_measurement(self):
        self.vote("BUILD")
        clock=[0]
        def delay(seconds):
            clock[0]+=seconds
            if clock[0] == 30:
                self.vote("MEASURE")
            if clock[0] == 310:
                self.vote("ACCEPT")
        with patch.object(a.time,"sleep",side_effect=delay), patch.object(a.time,"monotonic",side_effect=lambda:clock[0]):
            result=a.reconcile(self.cfg,lambda:self.log[:],self.decide,self.post,self.root,600)
        self.assertEqual((clock[0],result),(310,"WAIT_AUTHORS"))
        self.assertEqual(self.sent[0],"V3 CLOSE 1 "+REV)

    def test_new_build_supersedes_old_approval_even_if_head_goes_back(self):
        self.ready()
        self.vote("BUILD",rev="8"*40)
        self.vote("MEASURE",rev="8"*40)
        self.vote("REJECT",rev="8"*40)
        self.assertEqual(self.decide(self.log)[0],"WAIT_AUTHORS")
        self.vote("CLOSE",rev=self.head)
        with self.assertRaisesRegex(ValueError,"unsupported close"):
            self.decide(self.log)

    def test_late_old_measurement_and_rejection(self):
        self.vote("BUILD",rev="8"*40)
        self.ready()
        self.vote("MEASURE",rev="8"*40)
        self.vote("REJECT",rev="8"*40)
        self.assertEqual(self.decide(self.log)[0],"CLOSE")

    def test_two_rejected_revisions(self):
        self.ready()
        self.vote("REJECT")
        self.vote("BUILD",rev="8"*40)
        self.vote("REJECT",rev="8"*40)
        self.vote("ACCEPT")
        self.assertEqual(self.run_once(),"REPAIR")
        self.assertFalse(self.sent)

    def test_overlapping_page(self):
        self.ready()
        self.log.append(copy.deepcopy(self.log[-1]))
        self.assertEqual(self.decide(self.log)[0],"CLOSE")

    def test_different_versions_in_overlapping_pages(self):
        self.ready()
        self.log.append(dict(self.log[-1],content="another body"))
        with self.assertRaisesRegex(ValueError,"conflicting"):
            self.run_once()
        self.assertFalse(self.sent)

    def test_revision_alone_does_not_authorize_other_evidence(self):
        for key,value in [("track","toy"),("schema_version",1),("claimed_stage",True),
                          ("implementation_stage",1),("share",0.99),("claimed_stage","01")]:
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    a.check_report(dict(REPORT,**{key:value}),1,REV)

    def test_missing_counter_is_not_a_pass(self):
        del self.report["checks"]["1"]["errors"]
        with self.assertRaises(ValueError):
            a.check_report(self.report,1,REV)

    def test_revalidate_prior_evidence_on_resume(self):
        self.ready()
        self.run_once()
        self.opened.clear()
        def missing(n,sha):
            raise ValueError("prior proof unavailable")
        with self.assertRaisesRegex(ValueError,"prior proof"):
            a.next_step(self.cfg,self.log,self.head,lambda *_:None,self.spec,missing)
        self.assertNotIn(2,self.opened)

    def test_whole_chain(self):
        for n in range(1, 5):
            if n > 1:
                self.head = str(n) * 40
            self.ready(n)
            result = self.run_once()
        self.assertEqual(result, "DONE")
        self.assertEqual(sum(x.startswith("V3 CLOSE") for x in self.sent), 4)
        self.assertEqual(max(self.opened), 4)

    def test_out_of_order_never_opens_next_material(self):
        self.ready()
        self.vote("BUILD", 2)
        self.vote("CLOSE")
        with self.assertRaises(ValueError):
            self.run_once()
        self.assertNotIn(2, self.opened)

    def test_stop_is_terminal(self):
        self.ready()
        self.vote("STOP")
        self.assertEqual(self.run_once(), "STOP")
        self.assertFalse(self.sent)

    def test_real_git_freeze(self):
        repo = self.root / "repo"
        repo.mkdir()

        def git(*args):
            return a.command(
                "git",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                "user.name=test",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "core.hooksPath=/dev/null",
                *args,
                cwd=repo,
            )

        git("init", "-q")
        old = {}
        for n in (1, 2):
            folder = repo / f"stage-{n}"
            folder.mkdir()
            (folder / "f").write_text("ok")
            git("add", ".")
            git("commit", "-qm", "fixture")
            h = git("rev-parse", "HEAD")
            d = self.root / f"{n}-{h}"
            d.mkdir()
            r = dict(
                REPORT,
                revision=h,
                implementation_stage=str(n),
                claimed_stage=str(n),
                highest_contiguous=n,
                stages={str(i): "pass" for i in range(1, n + 1)},
                checks={str(i): REPORT["checks"]["1"] for i in range(1, n + 1)},
            )
            (d / "report.json").write_text(json.dumps(r))
            a.gate(repo, self.root, n, h, old)
            old[n] = h
        (repo / "stage-1/f").write_text("mutated")
        with self.assertRaisesRegex(ValueError, "dirty"):
            a.gate(repo, self.root, 2, h, {1: old[1]})
        git("commit", "-qam", "mutation")
        with self.assertRaisesRegex(ValueError, "earlier"):
            a.gate(repo, self.root, 2, git("rev-parse", "HEAD"), {1: old[1]})


if __name__ == "__main__":
    main()
