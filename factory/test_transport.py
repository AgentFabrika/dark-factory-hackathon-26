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
            self.assertEqual(args[1:], ("rev-parse", "HEAD"))
            return "a" * 40
        if args[1] == "status":
            return json.dumps(
                {
                    "data": {
                        "state": "connected",
                        "peer": {
                            "handle": "local/mlflow",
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
        for role in a.ROLES[1:]:
            uid = self.cfg["ids"][role]
            handle = self.cfg["handles"][role]
            self.assertIn("@" + handle, body)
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
