"""Synthetic relay tests. No model, network, or exposure inputs."""
import json
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import cycle
import test_cycle
import turn


def reply(reason, report="sent"):
    return "\n".join(json.dumps(e) for e in [
        {"type": "text", "part": {"text": report}},
        {"type": "step_finish", "part": {"reason": reason}},
    ]), ""


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.op = Path(tmp.name)
        (self.op / "turns").mkdir()
        (self.op / "until").write_text(str(time.time() + 900))
        for name in ("OP", "ROOT"):
            context = patch.object(turn, name, self.op)
            context.start()
            self.addCleanup(context.stop)
        self.probe = turn.work("proof") / "checks/initial-1.py"
        self.probe.parent.mkdir(parents=True)

    @patch.object(turn.time, "sleep")
    @patch.object(turn.os, "killpg")
    @patch.object(turn.sp, "Popen")
    def test_timeout_after_length_replays_once_with_evidence(self, popen, kill, sleep):
        child = popen.return_value
        child.pid = 123
        child.returncode = 0
        self.probe.write_text("import sys\nassert sys.argv[1]\n")
        child.communicate.side_effect = [
            reply("length"),
            subprocess.TimeoutExpired("synthetic", 1),
            reply("stop", "this partial answer must never count"),
            reply("stop", "final"),
        ]
        self.assertEqual(turn.precheck(1), "final")
        self.assertEqual(turn.precheck(1), "final")
        self.assertEqual(popen.call_count, 3)
        self.assertEqual(kill.call_count, 1)
        base = self.op / "turns/s1-precheck"
        self.assertEqual([json.loads((base / f"attempt-{i}.json").read_text())["reason"]
                          for i in (0, 1)], ["length", "timeout"])
        self.assertIn("Automatic continuation", child.communicate.call_args.args[0])
        self.probe.write_text("import os\n")
        with self.assertRaisesRegex(ValueError, "precheck changed"):
            turn.precheck(1)

    @patch.object(turn.time, "sleep")
    @patch.object(turn.sp, "Popen")
    def test_empty_claim_exhausts_and_stays_failed(self, popen, sleep):
        child = popen.return_value
        child.pid = 123
        child.returncode = 0
        child.communicate.return_value = reply("stop")
        for _ in range(2):
            with self.assertRaisesRegex(RuntimeError, "role turn failed"):
                turn.precheck(1)
        self.assertEqual(popen.call_count, 3)
        self.assertFalse((self.op / "turns/s1-precheck/result.json").exists())

    def test_probe_is_never_executed(self):
        self.probe.write_text("raise RuntimeError('never execute')\n")
        self.assertIsNotNone(turn.initial_probe(1))
        self.probe.write_text("invalid syntax !!")
        self.assertIsNone(turn.initial_probe(1))
        self.probe.unlink()
        self.probe.symlink_to(self.op / "until")
        self.assertIsNone(turn.initial_probe(1))

    def test_precheck_failure_blocks_authors_immediately(self):
        fixture = test_cycle.Relay()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        with patch.object(cycle, "precheck", side_effect=RuntimeError("precheck failed")), \
             patch.object(cycle, "authors") as authors:
            with self.assertRaisesRegex(RuntimeError, "precheck failed"):
                cycle.run_stage(1, {})
            authors.assert_not_called()
        self.assertFalse((fixture.op / "records/s1-verified.json").exists())


if __name__ == "__main__":
    unittest.main()
