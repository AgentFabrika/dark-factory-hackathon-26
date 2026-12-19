"""Exercise the real CLI entry point with an in-memory BAND transport."""

import json
import sys
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import advance as a

VALID = "complete=yes calls=10 wrong=0 over=0 peak_ms=21.2 pairs=1 control=4 candidate=3\nControl 4 vs integrated 3 on one paired comparison."


class Transport(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        ids = {
            r: str(i + 1) * 8 + "-aaaa-bbbb-cccc-123456789abc"
            for i, r in enumerate(a.ROLES)
        }
        cfg = {
            "room": "ff00ff00-aaaa-bbbb-cccc-123456789abc",
            "root": str(self.root),
            "ids": ids,
            "handles": {r: "local/" + r.lower() for r in a.ROLES},
        }
        self.cfg = cfg
        self.actor = ids["MLFlow"]
        self.build = self.root / "band-work/result/stage-1"
        self.build.mkdir(parents=True)
        for name in ["Dockerfile", "RUN.md", "example.py"]:
            (self.build / name).write_text("fixture")
        self.probe = self.root / "band-work/checks/live/probe/1.py"
        self.probe.parent.mkdir(parents=True)
        self.probe.write_text("raise AssertionError('must not execute during handoff')")
        self.path = self.root / "room.json"
        self.path.write_text(json.dumps(cfg))
        self.task = a.assignment(Path(a.__file__).parent, self.root, "exposure")
        self.rows = [
            dict(
                chat_id=cfg["room"],
                sender_type="User",
                sender_id="owner",
                message_type="text",
                content="@[[" + self.actor + "]] " + self.task,
                id="0",
                inserted_at="00",
            )
        ]
        self.spec = self.root / "starfield-buildathon-2026/challenges/exposure/spec"
        self.spec.mkdir(parents=True)
        (self.spec / "stage-1.md").write_text("release one ☀\n" * 740)

    def invoke(self, *args):
        stream = StringIO()
        with (
            patch.object(sys, "argv", ["advance.py", str(self.path), *args]),
            patch.object(a, "command", self.cli),
            redirect_stdout(stream),
        ):
            a.main()
        return stream.getvalue().strip()

    def cli(self, *args, cwd=None):
        if args[0] == "git":
            if args[1] == "status":
                return ""
            if args[1] == "ls-tree":
                return "\n".join(f"stage-1/{p.name}" for p in self.build.iterdir())
            if args[1] == "cat-file":
                return "tree"
            self.assertEqual(args[1], "rev-parse")
            return getattr(self, "head", "a" * 40)
        if args[1] == "status":
            return json.dumps(
                {
                    "data": {
                        "state": "connected",
                        "peer": {
                            "handle": next(self.cfg["handles"][r] for r,uid in self.cfg["ids"].items() if uid == self.actor),
                            "agent_id": self.actor,
                            "host_sessions": [
                                {"room": self.cfg["room"], "presence": "live"}
                            ],
                        },
                    }
                }
            )
        if args[1] == "room":
            self.assertEqual(args[3], self.cfg["room"])
            pos = int(args[-1]) if args[-2] == "--cursor" else 0
            return json.dumps(
                dict(
                    messages=self.rows[::-1][pos : pos + 2],
                    has_more=len(self.rows) > pos + 2,
                    next_cursor=str(pos + 2),
                )
            )
        self.assertEqual(args[1:4], ("send", self.cfg["room"], "--body-file"))
        p = Path(args[-1])
        self.assertFalse(p.stat().st_mode & 0o077)
        body = p.read_text()
        mentions = {}
        for role in a.ROLES:
            uid = self.cfg["ids"][role]
            handle = self.cfg["handles"][role]
            if "@" + handle not in body:
                continue
            body = body.replace("@" + handle, "@[[" + uid + "]]", 1)
            mentions[uid] = role
        self.rows.append(
            dict(
                chat_id=self.cfg["room"],
                id=str(len(self.rows)),
                sender_type="Agent",
                sender_id=self.actor,
                content=body,
                inserted_at=f"{len(self.rows):02d}",
                mention_names=mentions,
                message_type="text",
            )
        )
        return "ok"

    def test_dry_run_never_sends(self):
        self.assertTrue(self.invoke().startswith("ASSIGN"))
        self.assertEqual(len(self.rows), 1)

    def test_wrong_peer_cannot_send(self):
        self.actor = self.cfg["ids"]["MLCore"]
        with self.assertRaises(ValueError):
            self.invoke("--deliver")
        self.assertEqual(len(self.rows), 1)

    def test_complete_assignment_across_pages_and_replay(self):
        self.assertEqual(self.invoke("--deliver"), "WAIT_AUTHORS")
        l = len(self.rows)
        joined = "".join(
            m["content"].split("\n---\n", 1)[1].removesuffix("\n--- END")
            for m in self.rows[1:]
        )
        self.assertEqual(
            joined, self.task + "\n\n" + (self.spec / "stage-1.md").read_text()
        )
        self.assertEqual(self.invoke("--deliver"), "WAIT_AUTHORS")
        self.assertEqual(len(self.rows), l)

    def test_truncated_body_is_never_resent_blindly(self):
        self.invoke("--deliver")
        self.rows[-1]["content"] = self.rows[-1]["content"][:-8]
        with self.assertRaisesRegex(ValueError, "altered"):
            self.invoke("--deliver")

    def test_no_send_when_mention_line_missing(self):
        with patch.object(a, "command") as called:
            with self.assertRaisesRegex(ValueError, "missing direct recipients"):
                a.publish(self.cfg,"V3 CLOSE 1 "+"a"*40+"\nno recipient")
            called.assert_not_called()

    def test_bound_task_must_match_before_sending(self):
        self.cfg["task_digest"] = a.digest(self.task+" modified")
        self.path.write_text(json.dumps(self.cfg))
        with self.assertRaisesRegex(ValueError,"dispatch template changed"):
            self.invoke("--deliver")
        self.assertEqual(len(self.rows),1)

    def test_toy_template_and_correct_track(self):
        self.cfg["track"]="toy"
        self.cfg["owner"]="owner"
        topic=a.assignment(Path(a.__file__).parent,self.root,"toy")
        self.cfg["task_digest"]=a.digest(topic)
        self.path.write_text(json.dumps(self.cfg))
        self.rows[0]["content"]="@[["+self.actor+"]] "+topic
        toy=self.spec.parent.parent/"toy/spec"
        toy.mkdir(parents=True)
        (toy/"stage-1.md").write_text("practice fixture")
        self.assertEqual(self.invoke("--deliver"),"WAIT_AUTHORS")
        self.assertIn("practice fixture", self.rows[-1]["content"])
        self.assertNotIn("release one", self.rows[-1]["content"])
        self.assertEqual(len(self.rows),2)

    def as_role(self, role, *args, evidence=None):
        if evidence is None:
            evidence = VALID if "MEASURE" in args else "tests passed in a clean copy"
        self.actor = self.cfg["ids"][role]
        with patch("sys.stdin", StringIO(evidence)):
            return self.invoke(*args)

    def test_role_owned_receipt_and_retry(self):
        self.invoke("--deliver")
        args = ("--post", "BUILD", "1", "a" * 7)
        self.assertEqual(self.as_role("MLCore", *args), "RECORDED")
        self.assertEqual(self.rows[-1]["content"].splitlines()[0], "V3 BUILD 1 " + "a"*40)
        self.assertEqual(set(self.rows[-1]["mention_names"]), set(self.cfg["ids"].values())-{self.actor})
        self.assertEqual(self.rows[-1]["sender_id"], self.actor)
        count = len(self.rows)
        self.assertEqual(self.as_role("MLCore", *args), "RECORDED")
        self.assertEqual(len(self.rows), count)
        self.assertEqual(self.as_role("MLTune", "--post", "MEASURE", "1", "a"*40), "RECORDED")
        self.assertEqual(self.invoke(), "WAIT_REVIEW")
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.as_role("MLProof", "--post", "ACCEPT", "1", "a"*40)
        self.assertEqual(self.as_role("MLProof","--post","REJECT","1","a"*40,
                                     evidence="case x returned two copies, expected one"),"RECORDED")
        self.assertEqual(self.invoke(),"REPAIR")
        with self.assertRaises(ValueError):
            self.as_role("MLProof","--post","ACCEPT","1","a"*40)

    def test_replay_must_match_full_evidence(self):
        self.invoke("--deliver")
        for role, verb in (("MLCore", "BUILD"), ("MLTune", "MEASURE"), ("MLProof", "REJECT")):
            with self.subTest(verb=verb):
                args = ("--post", verb, "1", "a" * 7)
                body = (VALID + "\n" if verb == "MEASURE" else "") + "first observation\nsecond observation"
                self.assertEqual(self.as_role(role, *args, evidence=body), "RECORDED")
                count = len(self.rows)
                self.assertEqual(self.as_role(role, *args, evidence=body), "RECORDED")
                with self.assertRaisesRegex(ValueError, "evidence differs"):
                    self.as_role(role, *args, evidence=body + " changed")
                self.rows[-1]["content"] = self.rows[-1]["content"].split("second observation")[0]
                with self.assertRaisesRegex(ValueError, "evidence differs"):
                    self.as_role(role, *args, evidence=body)
                self.assertEqual(len(self.rows), count)

    def test_accept_cannot_attest_to_changed_coverage_on_retry(self):
        self.invoke("--deliver")
        self.as_role("MLCore", "--post", "BUILD", "1", "a" * 7)
        self.as_role("MLTune", "--post", "MEASURE", "1", "a" * 7)
        args = ("--post", "ACCEPT", "1", "a" * 7)
        with patch.object(a, "proof") as report:
            self.assertEqual(self.as_role("MLProof", *args, evidence="two checks"), "RECORDED")
            report.assert_called()
        count = len(self.rows)
        with self.assertRaisesRegex(ValueError, "evidence differs"):
            self.as_role("MLProof", *args, evidence="three checks")
        self.assertEqual(len(self.rows), count)

    def test_no_post_on_invalid_revision_actor_stage_or_evidence(self):
        self.invoke("--deliver")
        count=len(self.rows)
        for role,kind,stage,rev,body in [
            ("MLFlow","BUILD","1","a"*40,"ok"),
            ("MLCore","BUILD","1","b"*40,"ok"),
            ("MLCore","BUILD","1","aaaa","ok"),
            ("MLCore","BUILD","2","a"*40,"ok"),
            ("MLCore","BUILD","1","a"*40," "),
            ("MLCore","BUILD","1","a"*40,"@local/mlflow"),
            ("MLCore","BUILD","1","a"*40,"text\nV3 ACCEPT 1 "+"a"*40),
            ("MLCore","BUILD","1","a"*40,"z"*8000),
            ("MLTune","MEASURE","1","a"*40,"tests measured"),
            ("MLProof","ACCEPT","1","a"*40,"tests passed")]:
            with self.subTest(role=role,kind=kind,stage=stage,body=body[:9]),self.assertRaises(ValueError):
                self.as_role(role,"--post",kind,stage,rev,evidence=body)
        self.assertEqual(len(self.rows),count)

    def test_dev32_plain_build_only_requests_correction_once(self):
        self.invoke("--deliver")
        ids=self.cfg["ids"]
        self.rows.append(dict(id="plain",chat_id=self.cfg["room"],inserted_at="08",
            sender_id=ids["MLCore"],message_type="text",sender_type="Agent",
            content=" ".join("@[["+i+"]]" for i in ids.values() if i!=ids["MLCore"])+
                    " BUILD handoff: integrated revision "+"a"*40,
            mention_names={i:r for r,i in ids.items() if r!="MLCore"}))
        count=len(self.rows)
        self.assertEqual(self.invoke(),"WAIT_AUTHORS")
        self.assertEqual(self.invoke("--deliver"),"WAIT_AUTHORS")
        self.assertEqual(len(self.rows),count+1)
        self.assertIn("--post BUILD 1",self.rows[-1]["content"])
        self.assertEqual(set(self.rows[-1]["mention_names"]),{ids["MLCore"]})
        self.assertEqual(self.invoke("--deliver"),"WAIT_AUTHORS")
        self.assertEqual(len(self.rows),count+1)
        self.assertEqual(self.as_role("MLCore","--post","BUILD","1","a"*40),"RECORDED")
        self.assertEqual(self.invoke(),"WAIT_AUTHORS")

    def test_missing_measurement_or_review_never_creates_a_vote(self):
        self.invoke("--deliver")
        self.as_role("MLCore", "--post","BUILD","1","a"*40)
        for missing, seat, state in [("MEASURE","MLTune","WAIT_AUTHORS"),
                                     ("ACCEPT","MLProof","WAIT_REVIEW")]:
            before=len(self.rows)
            self.assertEqual(self.as_role("MLFlow","--deliver"),state)
            self.assertEqual(len(self.rows),before)
            clock=[0]
            with patch.object(a.time,"monotonic",lambda:clock[0]), \
                 patch.object(a.time,"sleep",lambda dt:clock.__setitem__(0,clock[0]+dt)):
                for _ in range(2):
                    self.assertEqual(self.as_role("MLFlow","--deliver","--watch","12"),state)
            self.assertEqual(len(self.rows),before+1)
            self.assertEqual(set(self.rows[-1]["mention_names"]),{self.cfg["ids"][seat]})
            self.assertTrue(self.rows[-1]["content"].startswith("Receipt check "))
            self.assertIn(missing,self.rows[-1]["content"])
            if missing=="MEASURE":
                self.as_role("MLTune","--post","MEASURE","1","a"*40)
        self.assertEqual(self.invoke(),"WAIT_REVIEW")

    def test_silent_repair_gets_one_reminder_even_across_component_commit(self):
        self.invoke("--deliver")
        for verb, actor in [("BUILD", "MLCore"), ("MEASURE", "MLTune"), ("REJECT", "MLProof")]:
            self.as_role(actor, "--post", verb, "1", "a"*40)
        count = len(self.rows)
        self.assertEqual(self.as_role("MLFlow", "--deliver"), "REPAIR")
        clock = [0]
        def advance(dt):
            self.assertEqual(len(self.rows), count)
            clock[0] += dt
            if clock[0] >= 10:
                self.head = "b"*40
        with patch.object(a.time, "monotonic", lambda: clock[0]), patch.object(a.time, "sleep", advance):
            self.assertEqual(self.invoke("--deliver", "--watch", "12"), "WAIT_AUTHORS")
        self.assertEqual(clock[0], 12)
        self.assertEqual(len(self.rows), count+1)
        self.assertEqual(set(self.rows[-1]["mention_names"]), {self.cfg["ids"]["MLCore"]})
        self.assertIn("a"*40, self.rows[-1]["content"])
        self.assertFalse(self.rows[-1]["content"].startswith("V3 "))
        with patch.object(a.time,"monotonic",lambda:clock[0]), \
             patch.object(a.time,"sleep",lambda dt:clock.__setitem__(0,clock[0]+dt)):
            self.assertEqual(self.invoke("--deliver","--watch","12"),"WAIT_AUTHORS")
        self.assertEqual(len(self.rows),count+1)
        self.assertEqual(self.as_role("MLCore","--post","BUILD","1","b"*40),"RECORDED")

    def test_routed_reject_still_at_same_head_is_never_closed(self):
        self.invoke("--deliver")
        self.as_role("MLCore", "--post", "BUILD", "1", "a"*40)
        self.as_role("MLProof", "--post", "REJECT", "1", "a"*40)
        count=len(self.rows)
        clock=[0]
        with patch.object(a.time,"monotonic",lambda:clock[0]), \
             patch.object(a.time,"sleep",lambda dt:clock.__setitem__(0,clock[0]+dt)):
            self.assertEqual(self.as_role("MLFlow","--deliver","--watch","20"),"REPAIR")
        self.assertEqual(clock[0],20)
        self.assertEqual(len(self.rows),count+1)
        self.assertEqual(self.invoke(),"REPAIR")
        self.assertEqual(set(self.rows[-1]["mention_names"]),{self.cfg["ids"]["MLCore"]})

    def test_integrated_handoff_requires_direct_delivery_to_all_peers(self):
        self.invoke("--deliver")
        self.as_role("MLCore","--post","BUILD","1","a"*40)
        del self.rows[-1]["mention_names"][self.cfg["ids"]["MLProof"]]
        with self.assertRaisesRegex(ValueError,"recipient"):
            self.as_role("MLFlow","--deliver")

    def test_tune_repair_has_a_route_and_is_terminal_for_that_build(self):
        self.invoke("--deliver")
        rev = "a" * 40
        self.as_role("MLCore", "--post", "BUILD", "1", rev)
        self.as_role("MLTune", "--post", "REPAIR", "1", rev, evidence="two late calls")
        count = len(self.rows)
        self.assertEqual(self.as_role("MLFlow", "--deliver"), "REPAIR")
        self.assertEqual(self.as_role("MLTune", "--post", "REPAIR", "1", rev,
                                      evidence="two late calls"), "RECORDED")
        for role, verb in [("MLTune", "MEASURE"), ("MLProof", "ACCEPT")]:
            with self.assertRaises(ValueError):
                self.as_role(role, "--post", verb, "1", rev)
        self.assertEqual(len(self.rows), count)
        self.head = "b"*40
        self.as_role("MLCore", "--post", "BUILD", "1", self.head)
        self.assertEqual(self.invoke(), "WAIT_AUTHORS")
        self.as_role("MLTune", "--post", "MEASURE", "1", self.head)
        self.assertEqual(self.invoke(), "WAIT_REVIEW")

    def test_baseline_starts_checks_but_never_counts_as_an_integrated_build(self):
        self.invoke("--deliver")
        rev = "a" * 40
        self.assertEqual(self.as_role("MLCore","--post","BASELINE","1",rev),"RECORDED")
        self.assertEqual(self.invoke(), "WAIT_AUTHORS")
        with self.assertRaisesRegex(ValueError,"wait for BUILD"):
            self.as_role("MLTune","--post","MEASURE","1",rev)
        self.head = "b"*40
        with self.assertRaisesRegex(ValueError,"late baseline"):
            self.as_role("MLCore","--post","BASELINE","1",self.head)
        self.as_role("MLCore","--post","BUILD","1",self.head)
        self.as_role("MLTune","--post","MEASURE","1",self.head)
        self.assertEqual(self.invoke(), "WAIT_REVIEW")

    def test_measure_requires_complete_valid_evidence_in_send_and_replay(self):
        self.invoke("--deliver")
        self.as_role("MLCore", "--post", "BUILD", "1", "a"*40)
        before = len(self.rows)
        for bad in ["unfinished", VALID.splitlines()[0], VALID.replace("yes","no"),
                    VALID.replace("calls=10","calls=0"), VALID.replace("wrong=0","wrong=1"),
                    VALID.replace("over=0","over=1"), VALID.replace("21.2","nan"), VALID.replace("21.2","1000.01"),
                    VALID.replace("pairs=1","pairs=0"), VALID.replace("pairs=1","pairs=11"),
                    VALID.replace(" control=4 candidate=3",""), VALID.replace("candidate=3","candidate=nan")]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.as_role("MLTune","--post","MEASURE","1","a"*40,evidence=bad)
        self.assertEqual(len(self.rows), before)
        self.as_role("MLTune","--post","MEASURE","1","a"*40)
        self.rows[-1]["content"] = self.rows[-1]["content"].replace("over=0","over=1")
        with self.assertRaises(ValueError):
            self.invoke()

    def test_complete_regression_is_visible_and_toy_needs_no_invented_score(self):
        a.check_measurement(VALID.replace("candidate=3", "candidate=7"), "exposure")
        plain = VALID.split(" pairs=")[0] + " pairs=0\nCorrectness and boundary checks."
        a.check_measurement(plain, "toy")
        with self.assertRaises(ValueError):
            a.check_measurement(plain, "exposure")

    def test_first_build_timeout_prompts_only_one_owner_once(self):
        self.invoke("--deliver")
        before = len(self.rows)
        clock = [0]
        with patch.object(a.time, "monotonic", lambda: clock[0]), \
             patch.object(a.time, "sleep", lambda delta: clock.__setitem__(0, clock[0]+delta)):
            for _ in range(2):
                self.assertEqual(self.invoke("--deliver", "--watch", "2"), "WAIT_AUTHORS")
                self.head = "b"*40
        self.assertEqual(len(self.rows), before+1)
        self.assertEqual(set(self.rows[-1]["mention_names"]), {self.cfg["ids"]["MLCore"]})
        self.assertNotIn("V3 BUILD", self.rows[-1]["content"])

    def test_other_seat_cannot_issue_tune_repair(self):
        self.invoke("--deliver")
        self.as_role("MLCore", "--post", "BUILD", "1", "a"*40)
        with self.assertRaisesRegex(ValueError,"actor"):
            self.as_role("MLProof", "--post", "REPAIR", "1", "a"*40)

    def test_missing_runbook_and_bad_or_replaced_probe(self):
        self.invoke("--deliver")
        args = ("--post", "BUILD", "1", "a"*40)
        self.probe.write_text("syntax error")
        with self.assertRaisesRegex(ValueError, "compile"):
            self.as_role("MLCore", *args)
        self.probe.write_text("raise Exception")
        (self.build/"RUN.md").unlink()
        with self.assertRaisesRegex(ValueError, "launch"):
            self.as_role("MLCore", *args)
        (self.build/"RUN.md").write_text("fixture")
        self.as_role("MLCore", *args)
        self.as_role("MLTune", "--post","MEASURE","1","a"*40)
        self.probe.write_text("pass")
        with self.assertRaisesRegex(ValueError,"changed independent probe"):
            self.as_role("MLProof", "--post","ACCEPT","1","a"*40)
