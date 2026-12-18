import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from infra.vm import evaluate, room_state

SHA = "a" * 40


class TestEvaluator(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for d in ("requests", "proof", "results"):
            (self.root / d).mkdir()
        self.job = self.root / "requests" / ("1-" + SHA)
        self.job.touch()
        self.path = self.root / "proof" / self.job.name / "report.json"
        self.raw = dict(
            track="exposure",
            schema_version=2,
            mode="isolated",
            revision=SHA,
            claimed_stage=None,
            implementation_stage="1",
            state="error",
            stages={"1": "error"},
            checks={},
            share=0,
            overshoot=None,
            private="SECRET",
        )
        self.calls = 0

    def simulate(self, *args, **kwargs):
        self.calls += 1
        if self.raw is None:
            raise subprocess.TimeoutExpired("test", 850)
        out = Path(args[0][-1])
        out.mkdir()
        (out / "report.json").write_text(json.dumps(self.raw))
        return subprocess.CompletedProcess(
            [], 0 if self.raw["state"] == "completed" else 1
        )

    def submit(self):
        with (
            patch.object(evaluate, "base", self.root),
            patch.object(evaluate, "cmd", return_value=SHA),
            patch.object(evaluate.subprocess, "run", self.simulate),
        ):
            evaluate.check(self.root, self.job)
            self.assertFalse(self.job.exists())
            self.job.touch()
            evaluate.check(self.root, self.job)
            self.assertFalse(self.job.exists())
        self.assertEqual(self.calls, 1)
        text = self.path.read_text()
        self.assertNotIn("SECRET", text)
        return json.loads(text)

    def test_unclaimed_startup_error(self):
        r = self.submit()
        self.assertFalse(r["ready"])
        self.assertIsNone(r["claimed_stage"])
        self.assertEqual(r["failure"], "startup")

    def test_timeout(self):
        self.raw = None
        self.assertEqual(self.submit()["failure"], "timeout")

    def test_wrong_sha(self):
        self.raw["revision"] = "b" * 40
        r = self.submit()
        self.assertFalse(r["ready"])
        self.assertEqual(r["failure"], "invalid_report")

    def test_partial(self):
        self.raw.update(
            state="completed",
            checks={"1": {"passed": 1, "collected": 8, "details": "SECRET"}},
        )
        r = self.submit()
        self.assertFalse(r["ready"])
        self.assertEqual(r["failure"], "checks")

    def test_success(self):
        self.raw.update(
            state="completed",
            claimed_stage="1",
            share=1.0,
            stages={"1": "pass"},
            checks={
                "1": dict(
                    passed=8,
                    collected=8,
                    private="SECRET",
                    failed=0,
                    errors=0,
                    skipped=0,
                    leaks=0,
                    fabrications=0,
                    xfailed=0,
                    deselected=0,
                )
            },
        )
        self.assertTrue(self.submit()["ready"])


class TestStop(unittest.TestCase):
    def test_headers(self):
        prefix = "@[[12345678-1234-1234-1234-123456789abc]] "
        for s in (
            "V3 STOP 1 687a839",
            prefix + "V3 STOP 1 687a839\n\nDetails",
            prefix + prefix + "V3 STOP 2 " + SHA,
        ):
            self.assertTrue(room_state.is_stop(s))
        for s in (
            "quoted V3 STOP 2 abc",
            "@[[bogus]] V3 STOP 2 abc",
            "example\nV3 STOP 2 abc",
            "V3 STOPPED 2 abc",
            "V3 CLOSE 1 " + SHA,
        ):
            self.assertFalse(room_state.is_stop(s))


class TestPerformance(unittest.TestCase):
    def test_completed_peak_does_not_erase_a_timeout(self):
        from infra.vm.quarter import timing

        self.assertEqual(
            timing(False, 0.28, "POST /example: no response within 1 s"),
            {"completed_peak_s": 0.28, "request_timeout": True, "method": "POST"},
        )
        self.assertEqual(
            timing(False, 0.28, "unknown"),
            {"completed_peak_s": 0.28, "request_timeout": None},
        )
        self.assertFalse(timing(True, 0.36, "")["request_timeout"])
