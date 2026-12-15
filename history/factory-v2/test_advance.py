"""Offline event replay. No BAND executable, network or production files required."""

import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

import advance as a

REV = "a8227c88a328b355551c1c7641db60ae8dddca66"
REPORT = {
    "revision": REV,
    "mode": "isolated",
    "claimed_stage": 1,
    "implementation_stage": 1,
    "overshoot": None,
    "stages": {"1": "pass"},
    "state": "completed",
    "checks": {
        "1": {
            "collected": 8,
            "passed": 8,
            "failed": 0,
            "errors": 0,
            "skipped": 0,
            "deselected": 0,
            "xfailed": 0,
            "leaks": 0,
            "fabrications": 0,
        }
    },
}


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
        return ("requirements " + str(n) + "\n") * 430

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
        self.add(
            a.AUTHORS[kind],
            f"V2 {kind} {n} {rev or self.head}\n@[[{self.cfg['ids']['MLFlow']}]] evidence",
        )

    def ready(self, n=1):
        for k in ("MEASURE", "BUILD", "ACCEPT"):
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

    def test_accepted_but_missing_close(self):
        self.ready()
        self.assertEqual(self.decide(self.log)[0], "CLOSE")
        self.assertNotIn(2, self.opened)
        self.assertEqual(self.run_once(), "WAIT_AUTHORS")
        self.assertEqual(self.sent[0], "V2 CLOSE 1 " + REV)
        self.assertTrue(self.sent[1].startswith("V2 PART 2 1/"))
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
        self.assertEqual(sum(x.startswith("V2 CLOSE") for x in self.sent), 1)

    def test_partial_assignment(self):
        self.ready()

        def crash(body):
            self.post(body)
            if body.startswith("V2 PART"):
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
        self.vote("MEASURE")
        self.vote("BUILD")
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
        self.assertTrue(self.sent[0].startswith("V2 CLOSE 1 "))

    def test_observed_handoff_gap(self):
        # Elapsed seconds since the 15:59:13 integrated handoff, local clock.
        # Replay the decision as a typed receipt, without another model turn.
        self.vote("MEASURE")
        self.vote("BUILD")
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
        self.assertEqual(self.sent[0], "V2 CLOSE 1 " + REV)
        self.assertTrue(self.sent[1].startswith("V2 PART 2 1/"))

    def test_silence_is_not_acceptance(self):
        self.vote("MEASURE")
        self.vote("BUILD")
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
        self.assertEqual(self.sent[0], "V2 CLOSE 1 " + self.head)

    def test_whole_chain(self):
        for n in range(1, 5):
            if n > 1:
                self.head = str(n) * 40
            self.ready(n)
            result = self.run_once()
        self.assertEqual(result, "DONE")
        self.assertEqual(sum(x.startswith("V2 CLOSE") for x in self.sent), 4)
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
                implementation_stage=n,
                claimed_stage=n,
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
