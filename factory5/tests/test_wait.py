import io
import json
import tempfile
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import handoff  # noqa: E402


class FakeBand:
    """Stands in for subprocess.run: records band calls and answers inbox listings."""

    def __init__(self, queued, wait_rc=0, list_rc=0, wait_hangs=False, ack_rc=0, missing=False):
        self.queued = list(queued)
        self.calls = []
        self.wait_rc, self.list_rc, self.wait_hangs = wait_rc, list_rc, wait_hangs
        self.ack_rc, self.missing = ack_rc, missing

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        if self.missing:
            raise FileNotFoundError(2, "No such file or directory", "band")
        if cmd[:3] == ["band", "inbox", "--wait"]:
            if self.wait_hangs:
                raise subprocess.TimeoutExpired(cmd, kw.get("timeout"))
            return subprocess.CompletedProcess(cmd, self.wait_rc, "", "")
        if cmd[:2] == ["band", "inbox"] and "--json-lines" in cmd:
            out = "".join(m + "\n" for m in self.queued)
            return subprocess.CompletedProcess(cmd, self.list_rc, out, "boom" if self.list_rc else "")
        if cmd[:2] == ["band", "ack"]:
            return subprocess.CompletedProcess(cmd, self.ack_rc, "", "")
        raise AssertionError(f"unexpected command {cmd}")


def run_wait(band, argv=("wait", "--room", "r1"), sleeps=None):
    out = io.StringIO()
    sleep = mock.Mock()
    with mock.patch.object(handoff.subprocess, "run", band), \
            mock.patch.object(handoff.time, "sleep", sleep), redirect_stdout(out), redirect_stderr(io.StringIO()):
        rc = handoff.main(list(argv))
    if sleeps is not None:
        sleeps.extend(c.args[0] for c in sleep.call_args_list)
    return rc, out.getvalue().strip()


class WaitTests(unittest.TestCase):
    def test_woke_acks_every_listed_message(self):
        band = FakeBand(['{"id": "m1", "content": "x"}', '{"message_id": "m2"}'])
        rc, out = run_wait(band)
        self.assertEqual((rc, out), (0, "WOKE 2"))
        self.assertEqual(band.calls[0], ["band", "inbox", "--wait", "--room", "r1", "--timeout", "100"])
        self.assertEqual(band.calls[1], ["band", "inbox", "--room", "r1", "--json-lines"])
        self.assertEqual(band.calls[2:], [["band", "ack", "m1"], ["band", "ack", "m2"]])

    def test_woke_prints_sender_and_first_evidence_line(self):
        content = "BLOCKED stage=1 sha=none\n@[[u1]]\n\nSTUCK no tool\nmore"
        band = FakeBand([json.dumps({"id": "m1", "sender_id": "u1", "content": content}),
                         json.dumps({"id": "m2", "sender_id": "u9", "content": "BLOCKED stage=1 sha=none\n\nSTUCK x"})])
        with tempfile.TemporaryDirectory() as d:
            sp = Path(d) / "seats.json"
            sp.write_text(json.dumps({"seats": {"Verifier": {"id": "u1"}}}))
            rc, out = run_wait(band, ("wait", "--room", "r1", "--seats", str(sp)))
        self.assertEqual((rc, out), (0, "WOKE 2\nVerifier: STUCK no tool\nu9: STUCK x"))

    def test_seat_entry_without_id_falls_back_to_sender_ids(self):
        content = "BLOCKED stage=1 sha=none\n\nSTUCK x"
        band = FakeBand([json.dumps({"id": "m1", "sender_id": "u1", "content": content})])
        with tempfile.TemporaryDirectory() as d:
            sp = Path(d) / "seats.json"
            sp.write_text(json.dumps({"seats": {"Verifier": {"handle": "v"}}}))
            rc, out = run_wait(band, ("wait", "--room", "r1", "--seats", str(sp)))
        self.assertEqual((rc, out), (0, "WOKE 1\nu1: STUCK x"))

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

    def test_early_return_with_nothing_acked_sleeps_the_rest(self):
        for band in (FakeBand(['{"content": "no id"}']), FakeBand(['{"id": "m1"}'], ack_rc=1),
                     FakeBand([], wait_rc=1)):
            sleeps = []
            self.assertEqual(run_wait(band, sleeps=sleeps), (0, "TIMEOUT"))
            self.assertEqual(len(sleeps), 1)
            self.assertGreater(sleeps[0], 90)

    def test_woke_does_not_sleep(self):
        sleeps = []
        run_wait(FakeBand(['{"id": "m1"}']), sleeps=sleeps)
        self.assertEqual(sleeps, [])

    def test_only_successful_acks_count(self):
        band = FakeBand(['{"id": "m1"}', '{"id": "m2"}'], ack_rc=1)
        self.assertEqual(run_wait(band), (0, "TIMEOUT"))

    def test_band_not_found_refuses(self):
        self.assertEqual(run_wait(FakeBand([], missing=True))[0], 2)

    def test_timeout_below_one_refuses(self):
        band = FakeBand([])
        self.assertEqual(run_wait(band, ("wait", "--room", "r1", "--timeout", "0"))[0], 2)
        self.assertEqual(band.calls, [])

    def test_listing_failure_refuses(self):
        band = FakeBand([], list_rc=1)
        rc, _ = run_wait(band)
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
