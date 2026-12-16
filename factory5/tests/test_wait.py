import io
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import handoff  # noqa: E402


class FakeBand:
    """Stands in for subprocess.run: records band calls and answers inbox listings."""

    def __init__(self, queued, wait_rc=0, list_rc=0, wait_hangs=False):
        self.queued = list(queued)
        self.calls = []
        self.wait_rc, self.list_rc, self.wait_hangs = wait_rc, list_rc, wait_hangs

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        if cmd[:3] == ["band", "inbox", "--wait"]:
            if self.wait_hangs:
                raise subprocess.TimeoutExpired(cmd, kw.get("timeout"))
            return subprocess.CompletedProcess(cmd, self.wait_rc, "", "")
        if cmd[:2] == ["band", "inbox"] and "--json-lines" in cmd:
            out = "".join(m + "\n" for m in self.queued)
            return subprocess.CompletedProcess(cmd, self.list_rc, out, "boom" if self.list_rc else "")
        if cmd[:2] == ["band", "ack"]:
            return subprocess.CompletedProcess(cmd, 0, "", "")
        raise AssertionError(f"unexpected command {cmd}")


def run_wait(band, argv=("wait", "--room", "r1")):
    out = io.StringIO()
    with mock.patch.object(handoff.subprocess, "run", band), redirect_stdout(out):
        rc = handoff.main(list(argv))
    return rc, out.getvalue().strip()


class WaitTests(unittest.TestCase):
    def test_woke_acks_every_listed_message(self):
        band = FakeBand(['{"id": "m1", "content": "x"}', '{"message_id": "m2"}'])
        rc, out = run_wait(band)
        self.assertEqual((rc, out), (0, "WOKE 2"))
        self.assertEqual(band.calls[0], ["band", "inbox", "--wait", "--room", "r1", "--timeout", "110"])
        self.assertEqual(band.calls[1], ["band", "inbox", "--room", "r1", "--json-lines"])
        self.assertEqual(band.calls[2:], [["band", "ack", "m1"], ["band", "ack", "m2"]])

    def test_timeout_when_queue_empty(self):
        band = FakeBand([])
        self.assertEqual(run_wait(band), (0, "TIMEOUT"))
        self.assertFalse([c for c in band.calls if c[1] == "ack"])

    def test_timeout_is_configurable(self):
        band = FakeBand([])
        run_wait(band, ("wait", "--room", "r1", "--timeout", "30"))
        self.assertEqual(band.calls[0][-2:], ["--timeout", "30"])

    def test_hung_wait_counts_as_timeout(self):
        band = FakeBand([], wait_hangs=True)
        self.assertEqual(run_wait(band), (0, "TIMEOUT"))

    def test_message_without_id_is_skipped(self):
        band = FakeBand(['{"content": "no id"}', "not json", '{"id": "m3"}'])
        self.assertEqual(run_wait(band), (0, "WOKE 1"))
        self.assertEqual(band.calls[2:], [["band", "ack", "m3"]])

    def test_listing_failure_refuses(self):
        band = FakeBand([], list_rc=1)
        rc, _ = run_wait(band)
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
