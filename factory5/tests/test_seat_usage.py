"""seat_usage.py reads token counts and times from each seat's OpenCode database, never text."""
import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import seat_usage  # noqa: E402

FLASH = "opencode-go/deepseek-v4.1-flash"


def make_db(ws, seat, sessions, minutes=(), model="deepseek-v4.1-flash"):
    folder = Path(ws) / "band-work/private" / seat / ".seat/data/opencode"
    folder.mkdir(parents=True)
    c = sqlite3.connect(folder / "opencode.db")
    c.execute("create table session_v2 (id, model, cost, tokens_input, tokens_output, tokens_reasoning,"
              " tokens_cache_read, tokens_cache_write, time_created, time_updated)")
    c.execute("create table session_message (session_id, type, data)")
    for i, (cost, *tokens) in enumerate(sessions):
        c.execute("insert into session_v2 values (?,?,?,?,?,?,?,?,?,?)",
                  (f"s{i}", json.dumps({"id": model, "providerID": "opencode-go"}), cost, *tokens, 0, 60000))
    for m in minutes:
        data = {"time": {"created": 1000, "completed": 1000 + m * 60000}, "text": "SECRET TEXT"}
        c.execute("insert into session_message values ('s0', 'assistant', ?)", (json.dumps(data),))
    c.commit()
    c.close()


def run(ws):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = seat_usage.main([str(ws)])
    return code, out.getvalue(), err.getvalue()


class SeatUsageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = Path(tmp.name)

    def fill(self, skip=()):
        for seat in seat_usage.SEATS:
            if seat not in skip:
                make_db(self.ws, seat.lower(), [(0, 10, 2, 3, 100, 5), (0, 1, 1, 1, 1, 1)], [2, 3])

    def test_sums_sessions_and_minutes_per_seat(self):
        self.fill()
        row = seat_usage.read_seat(self.ws, "Builder")[FLASH]
        self.assertEqual((row["sessions"], row["input"], row["output"], row["reasoning"],
                          row["cache_read"], row["cache_write"]), (2, 11, 3, 4, 101, 6))
        self.assertEqual(row["minutes"], 5)

    def test_prints_a_row_per_seat_and_a_total_without_text(self):
        self.fill()
        code, out, _ = run(self.ws)
        self.assertEqual(code, 0)
        for seat in seat_usage.SEATS:
            self.assertIn(f"| {seat} | `{FLASH}` |", out)
        self.assertIn("| Total | | 55 |", out)
        self.assertNotIn("SECRET", out)

    def test_zero_cost_is_not_reported_as_free(self):
        self.fill()
        self.assertIn("from the provider page", run(self.ws)[1])

    def test_missing_seat_fails_by_name(self):
        self.fill(skip=("Verifier",))
        code, _, err = run(self.ws)
        self.assertEqual(code, 1)
        self.assertIn("Verifier", err)

    def test_leaves_the_seat_state_unchanged(self):
        self.fill()
        before = {p: p.stat().st_mtime_ns for p in self.ws.rglob("*")}
        run(self.ws)
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.ws.rglob("*")})


if __name__ == "__main__":
    unittest.main()
