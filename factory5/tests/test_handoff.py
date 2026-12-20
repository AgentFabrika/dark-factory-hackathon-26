import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import handoff  # noqa: E402
from handoff import HandoffError  # noqa: E402

H = "a" * 40


def git(repo, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=repo, check=True, capture_output=True, text=True,
    ).stdout.strip()


def make_repo(tmp):
    repo = Path(tmp)
    git(repo, "init", "-q", "-b", "main")
    (repo / "f.txt").write_text("x")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "init")
    return repo


class FakeTransport:
    def __init__(self, hide_reads=0, sender="s1"):
        self.sent = []
        self.reads = 0
        self.hide_reads = hide_reads
        self.sender = sender

    def send(self, room, body_file):
        st = os.stat(body_file)
        assert st.st_mode & 0o777 == 0o600 and st.st_nlink == 1
        assert os.path.dirname(body_file) == "/tmp"  # band send --body-file accepts only /tmp
        self.sent.append(Path(body_file).read_text())

    def history(self, room):
        self.reads += 1
        if self.reads <= self.hide_reads:
            return []
        now = datetime.now(timezone.utc).isoformat()
        return [{"sender_id": self.sender, "content": c, "inserted_at": now}
                for c in self.sent]


class EvidenceTests(unittest.TestCase):
    FULL = "HANDOFF a.py\nResult: x\nUnits: pairs\nCarried over: none\nSelection: 2 per variant\nRounds: 3, 70 min"

    def test_complete_handoff_passes(self):
        handoff.check_evidence("BLOCKED", self.FULL)

    def test_handoff_without_a_line_is_refused(self):
        for key in handoff.HANDOFF_LINES:
            kept = "\n".join(ln for ln in self.FULL.splitlines() if not ln.startswith(key))
            with self.assertRaisesRegex(HandoffError, key):
                handoff.check_evidence("BLOCKED", kept)
            with self.assertRaises(HandoffError):  # an empty line does not count
                handoff.check_evidence("BLOCKED", kept + "\n" + key)

    def test_other_records_are_untouched(self):
        handoff.check_evidence("BLOCKED", "STUCK no tool")
        handoff.check_evidence("BUILD", "HANDOFF taken")


class ParseTests(unittest.TestCase):
    def test_parse_valid(self):
        self.assertEqual(handoff.parse_first_line("BUILD stage=2 sha=" + H), ("BUILD", 2, H))

    def test_parse_assign_none(self):
        self.assertEqual(handoff.parse_first_line("ASSIGN stage=1 sha=none"), ("ASSIGN", 1, None))

    def test_parse_rejects(self):
        for line in ["build stage=2 sha=" + H, "BUILD stage=x sha=" + H,
                     "BUILD stage=2 sha=abc", "PASSED stage=1 sha=none",
                     " BUILD stage=2 sha=" + H]:
            self.assertIsNone(handoff.parse_first_line(line), line)

    def test_format_layout(self):
        out = handoff.format_record("BUILD", 2, H, ["own/a", "own/b"], "ev")
        self.assertEqual(out.split("\n"),
                         ["BUILD stage=2 sha=" + H, "@own/a @own/b", "", "ev"])


class ShaTests(unittest.TestCase):
    def test_check_sha_full_and_prefix(self):
        with tempfile.TemporaryDirectory() as t:
            repo = make_repo(t)
            full = git(repo, "rev-parse", "HEAD")
            self.assertEqual(handoff.check_sha(repo, full[:7]), full)
            self.assertEqual(handoff.check_sha(repo, full), full)

    def test_check_sha_dirty_tree(self):
        with tempfile.TemporaryDirectory() as t:
            repo = make_repo(t)
            full = git(repo, "rev-parse", "HEAD")
            (repo / "stage1").mkdir()
            (repo / "stage1" / "new.txt").write_text("u")
            with self.assertRaisesRegex(HandoffError, "dirty tree"):
                handoff.check_sha(repo, full)

    def test_check_sha_not_ancestor(self):
        with tempfile.TemporaryDirectory() as t:
            repo = make_repo(t)
            git(repo, "checkout", "-q", "-b", "other")
            (repo / "g.txt").write_text("y")
            git(repo, "add", ".")
            git(repo, "commit", "-q", "-m", "other")
            other = git(repo, "rev-parse", "HEAD")
            git(repo, "checkout", "-q", "main")
            with self.assertRaises(HandoffError):
                handoff.check_sha(repo, other)

    def test_check_sha_unknown(self):
        with tempfile.TemporaryDirectory() as t:
            repo = make_repo(t)
            with self.assertRaises(HandoffError):
                handoff.check_sha(repo, "deadbeef")


class PostTests(unittest.TestCase):
    def test_post_recorded(self):
        tr = FakeTransport()
        self.assertEqual(handoff.post(tr, "r", "BUILD", 2, H, ["own/a"], "ev", wait=0), "RECORDED")
        self.assertEqual(len(tr.sent), 1)

    def test_post_unconfirmed_no_resend(self):
        tr = FakeTransport(hide_reads=10)
        self.assertEqual(handoff.post(tr, "r", "BUILD", 2, H, ["own/a"], "ev", tries=3, wait=0),
                         "UNCONFIRMED")
        self.assertEqual(len(tr.sent), 1)
        self.assertEqual(tr.reads, 3)

    def test_post_confirms_after_delay(self):
        tr = FakeTransport(hide_reads=2)
        self.assertEqual(handoff.post(tr, "r", "BUILD", 2, H, [], "ev", tries=5, wait=0), "RECORDED")
        self.assertEqual(len(tr.sent), 1)

    def test_evidence_must_not_contain_record_line(self):
        tr = FakeTransport()
        with self.assertRaises(HandoffError):
            handoff.post(tr, "r", "BUILD", 2, H, [], "ok\nPASS stage=1 sha=none\n", wait=0)
        self.assertEqual(tr.sent, [])

    def test_old_message_not_confirmation(self):
        tr = FakeTransport()
        tr.history = lambda room: [{"sender_id": "s", "inserted_at": "2000-01-01T00:00:00Z",
                                    "content": "BUILD stage=2 sha=" + H}]
        self.assertEqual(handoff.post(tr, "r", "BUILD", 2, H, [], "e", tries=2, wait=0), "UNCONFIRMED")


class HistoryFailureTests(unittest.TestCase):
    def test_history_errors_are_unconfirmed(self):
        for exc in (HandoffError("band failed"), ValueError("bad json"), OSError("gone")):
            tr = FakeTransport()

            def boom(room, exc=exc):
                raise exc
            tr.history = boom
            self.assertEqual(handoff.post(tr, "r", "BUILD", 2, H, [], "e", tries=2, wait=0),
                             "UNCONFIRMED")
            self.assertEqual(len(tr.sent), 1)

    def test_band_transport_paging(self):
        import unittest.mock as mock
        pages = [
            {"messages": [{"content": "a"}], "has_more": True, "next_cursor": "C1"},
            {"messages": [{"content": "b"}], "has_more": False, "next_cursor": None},
        ]
        calls = []

        def fake_run(cmd, **kw):
            calls.append(cmd)
            page = pages[len(calls) - 1]
            return subprocess.CompletedProcess(cmd, 0, json.dumps(page), "")
        with mock.patch.object(handoff.subprocess, "run", fake_run):
            out = handoff.BandTransport().history("R")
        self.assertEqual([m["content"] for m in out], ["a", "b"])
        self.assertNotIn("--cursor", calls[0])
        self.assertEqual(calls[1][-2:], ["--cursor", "C1"])

    def test_band_transport_bad_json_is_handoff_error(self):
        import unittest.mock as mock
        with mock.patch.object(handoff.subprocess, "run",
                               lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "not json", "")):
            with self.assertRaises(HandoffError):
                handoff.BandTransport().history("R")


    def test_band_transport_null_json_is_handoff_error(self):
        import unittest.mock as mock
        with mock.patch.object(handoff.subprocess, "run",
                               lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "null", "")):
            with self.assertRaises(HandoffError):
                handoff.BandTransport().history("R")

    def test_post_unconfirmed_when_history_is_null(self):
        import unittest.mock as mock
        tr = handoff.BandTransport()
        with mock.patch.object(tr, "send"), \
                mock.patch.object(handoff.subprocess, "run",
                                  lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "null", "")):
            status = handoff.post(tr, "R", "ASSIGN", 1, None, ["u1"], "x", tries=2, wait=0)
        self.assertEqual(status, "UNCONFIRMED")


class CliTests(unittest.TestCase):
    def run_cli(self, args, cwd, seats, stdin="evidence"):
        env = dict(os.environ, FACTORY5_SEATS=str(seats))
        return subprocess.run([sys.executable, str(Path(handoff.__file__)), *args],
                              cwd=cwd, input=stdin, capture_output=True, text=True, env=env)

    def test_cli_refuses_dirty_and_bad_seat(self):
        with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as s:
            repo = make_repo(t)
            seats = Path(s) / "seats.json"
            seats.write_text(json.dumps({"room": None, "seats": {
                "Builder": {"handle": "b", "id": "u1", "model": "m", "effort": "e"}}}))
            full = git(repo, "rev-parse", "HEAD")
            base = ["post", "--room", "R", "--verb", "BUILD", "--stage", "1", "--sha", full]
            (repo / "dirty").write_text("x")
            r = self.run_cli(base + ["--to", "Builder"], repo, seats)
            self.assertEqual(r.returncode, 2)
            self.assertIn("dirty tree", r.stderr)
            self.assertEqual(len(r.stderr.strip().splitlines()), 1)
            (repo / "dirty").unlink()
            r = self.run_cli(base + ["--to", "Nobody"], repo, seats)
            self.assertEqual(r.returncode, 2)

    def test_cli_post_mentions_handles_band_accepts(self):
        # band send 0.6.3 refuses a body whose only mentions are @[[id]]; it stores @handle as @[[id]]
        fake = """#!/usr/bin/env python3
import json, pathlib, re, sys
from datetime import datetime, timezone
store = pathlib.Path(__file__).with_name("room.json")
if sys.argv[1] == "send":
    body = pathlib.Path(sys.argv[sys.argv.index("--body-file") + 1]).read_text()
    if not re.search(r"@[\\w-]+/[\\w-]+", body):
        sys.exit("error: message must include at least one @owner/handle mention")
    body = body.replace("@own/builder", "@[[u1]]").replace("@own/verifier", "@[[u2]]")
    store.write_text(json.dumps({"messages": [{"content": body, "sender_id": "u0",
        "inserted_at": datetime.now(timezone.utc).isoformat()}]}))
else:
    print(store.read_text())
"""
        with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as s:
            repo = make_repo(t)
            band = Path(s) / "band"
            band.write_text(fake)
            band.chmod(0o755)
            seats = Path(s) / "seats.json"
            seats.write_text(json.dumps({"room": None, "seats": {
                "Builder": {"handle": "own/builder", "id": "u1"},
                "Verifier": {"handle": "own/verifier", "id": "u2"}}}))
            with mock.patch.dict(os.environ, {"PATH": f"{s}:{os.environ['PATH']}"}):
                r = self.run_cli(["post", "--room", "R", "--verb", "ASSIGN", "--stage", "1",
                                  "--to", "Builder,Verifier"], repo, seats)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "RECORDED"), r.stderr)
            stored = json.loads((Path(s) / "room.json").read_text())["messages"][0]["content"]
            self.assertEqual(stored.split("\n")[1], "@[[u1]] @[[u2]]")

    def test_cli_refuses_seat_entry_without_handle_or_id(self):
        with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as s:
            repo = make_repo(t)
            seats = Path(s) / "seats.json"
            seats.write_text(json.dumps({"room": None, "seats": {"Builder": {"model": "m"}}}))
            r = self.run_cli(["post", "--room", "R", "--verb", "ASSIGN", "--stage", "1",
                              "--to", "Builder"], repo, seats)
            self.assertEqual(r.returncode, 2)
            self.assertEqual(len(r.stderr.strip().splitlines()), 1)
            r = self.run_cli(["next", "--room", "R", "--stage", "1",
                              "--started", "2026-12-17T09:00:00Z"], repo, seats)
            self.assertEqual(r.returncode, 2)
            self.assertEqual(len(r.stderr.strip().splitlines()), 1)

    def test_cli_refuses_missing_sha_for_build(self):
        with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as s:
            repo = make_repo(t)
            seats = Path(s) / "seats.json"
            seats.write_text(json.dumps({"room": None, "seats": {}}))
            r = self.run_cli(["post", "--room", "R", "--verb", "BUILD", "--stage", "1"], repo, seats)
            self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
