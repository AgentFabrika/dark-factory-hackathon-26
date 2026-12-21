import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import handoff  # noqa: E402

ROOM = "11111111-2222-3333-4444-555555555555"
SEATS = {s: {"handle": f"me/{s.lower()}", "id": f"{s[0]}0"} for s in
         ("Conductor", "Builder", "Optimizer", "Verifier", "Evaluator")}


def done(out="", rc=0, err=""):
    return subprocess.CompletedProcess([], rc, out, err)


class FakeBand:
    """Answers `band sessions` and `band runtime new-conversation` per handle."""

    def __init__(self, sessions=None, reset_rc=0):
        self.sessions = sessions if sessions is not None else {}
        self.reset_rc = reset_rc
        self.calls = []

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        handle = cmd[cmd.index("--as") + 1]
        if cmd[1] == "sessions":
            rows = self.sessions.get(handle)
            if rows is None:
                rows = [{"room": None, "runtime_session_id": "parked"},
                        {"room": ROOM, "runtime_session_id": f"rs-{handle}"}]
            return done(json.dumps(rows))
        return done(rc=self.reset_rc, err="" if self.reset_rc == 0 else "not allowed")


class FreshTests(unittest.TestCase):
    def test_resets_each_seat_in_the_room(self):
        band = FakeBand()
        lines = handoff.fresh(ROOM, SEATS, ["Builder", "Verifier"], run=band)
        self.assertEqual(lines, ["Builder: fresh", "Verifier: fresh"])
        resets = [c for c in band.calls if c[1] == "runtime"]
        self.assertEqual(resets[0], ["band", "runtime", "new-conversation", "--as", "me/builder",
                                     "--runtime-session", "rs-me/builder", "--confirm-new-conversation"])
        self.assertEqual(len(resets), 2)

    def test_never_resets_the_parked_session(self):
        band = FakeBand()
        handoff.fresh(ROOM, SEATS, ["Builder"], run=band)
        self.assertNotIn("parked", [c[c.index("--runtime-session") + 1] for c in band.calls if c[1] == "runtime"])

    def test_no_session_in_room_is_reported_not_raised(self):
        band = FakeBand(sessions={"me/builder": [{"room": "other", "runtime_session_id": "x"}]})
        lines = handoff.fresh(ROOM, SEATS, ["Builder", "Evaluator"], run=band)
        self.assertTrue(lines[0].startswith("Builder: failed"))
        self.assertEqual(lines[1], "Evaluator: fresh")

    def test_refused_reset_is_reported(self):
        lines = handoff.fresh(ROOM, SEATS, ["Optimizer"], run=FakeBand(reset_rc=1))
        self.assertEqual(lines, ["Optimizer: failed: not allowed"])

    def test_timeout_and_bad_json_are_reported(self):
        def slow(cmd, **kw):
            raise subprocess.TimeoutExpired(cmd, 1)
        self.assertTrue(handoff.fresh(ROOM, SEATS, ["Builder"], run=slow)[0].startswith("Builder: failed"))
        self.assertTrue(handoff.fresh(ROOM, SEATS, ["Builder"], run=lambda c, **k: done("not json"))[0]
                        .startswith("Builder: failed"))

    def test_cli_defaults_to_the_four_peers_and_exits_4_on_failure(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "seats.json"
            p.write_text(json.dumps({"room": None, "seats": SEATS}))
            band = FakeBand()
            out = io.StringIO()
            with redirect_stdout(out):
                rc = handoff.main(["fresh", "--room", ROOM, "--seats", str(p)], band_run=band)
            self.assertEqual(rc, 0)
            self.assertEqual(out.getvalue().split("\n")[:4],
                             ["Builder: fresh", "Optimizer: fresh", "Verifier: fresh", "Evaluator: fresh"])
            with redirect_stdout(io.StringIO()):
                rc = handoff.main(["fresh", "--room", ROOM, "--seats", str(p), "--to", "Builder"],
                                  band_run=FakeBand(reset_rc=1))
            self.assertEqual(rc, 4)

    def test_cli_refuses_an_unknown_seat(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "seats.json"
            p.write_text(json.dumps({"room": None, "seats": SEATS}))
            rc = handoff.main(["fresh", "--room", ROOM, "--seats", str(p), "--to", "Nobody"], band_run=FakeBand())
            self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
