import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import metrics  # noqa: E402

SEATS = {"Conductor": "c0", "Builder": "b0", "Optimizer": "o0", "Verifier": "v0", "Evaluator": "e0"}
A, B = "a" * 40, "b" * 40


def m(sender, content, hhmm):
    return {"sender_id": sender, "content": content, "inserted_at": f"2026-12-17T{hhmm}:00Z"}


class MetricsTest(unittest.TestCase):
    def test_counts_human_after_first(self):
        msgs = [m("h", "task", "09:00"), m("c0", "ASSIGN stage=1 sha=none", "09:01")]
        self.assertEqual(metrics.metrics(msgs, SEATS, {"h"})["human_messages_after_dispatch"], 0)
        msgs.append(m("h", "also this", "09:30"))
        self.assertEqual(metrics.metrics(msgs, SEATS, {"h"})["human_messages_after_dispatch"], 1)

    def test_rejection_changed_work(self):
        msgs = [m("b0", f"BUILD stage=1 sha={A}", "09:00"),
                m("v0", f"REJECT stage=1 sha={A}", "09:10"),
                m("b0", f"BUILD stage=1 sha={B}", "09:20")]
        self.assertEqual(metrics.metrics(msgs, SEATS, set())["rejections_changed_work"], 1)

    def test_stage_minutes(self):
        msgs = [m("c0", "ASSIGN stage=1 sha=none", "10:00"), m("c0", f"CLOSE stage=1 sha={A}", "11:30")]
        r = metrics.metrics(msgs, SEATS, set())
        self.assertEqual(r["stage_minutes"], {1: 90.0})
        self.assertEqual(r["stages_closed"], [1])

    def test_records_per_seat_and_nudges(self):
        msgs = [m("c0", "ASSIGN stage=1 sha=none", "10:00"),
                m("c0", "BLOCKED stage=1 sha=none\n@[[b0]]\nNUDGED Builder: BUILD", "10:20"),
                m("c0", "BLOCKED stage=1 sha=none\n@[[b0]]\nDECISION Builder: x", "10:25"),
                m("b0", f"BUILD stage=1 sha={A}", "10:30")]
        r = metrics.metrics(msgs, SEATS, set())
        self.assertEqual(r["nudges"], 1)
        self.assertEqual(r["records_per_seat"]["Conductor"], 3)
        self.assertEqual(r["records_per_seat"]["Builder"], 1)

    def test_cli_prints_json(self):
        class Fake:
            def history(self, room):
                return [m("h", "task", "09:00"), m("c0", "ASSIGN stage=1 sha=none", "09:01")]

        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "seats.json"
            p.write_text(json.dumps({"room": None, "seats": {k: {"id": v} for k, v in SEATS.items()}}))
            out = io.StringIO()
            with redirect_stdout(out):
                rc = metrics.main(["--room", "R", "--seats", str(p)], transport=Fake())
        self.assertEqual(rc, 0)
        data = json.loads(out.getvalue())
        self.assertEqual(data["human_messages_after_dispatch"], 0)
        self.assertEqual(data["records_per_seat"]["Conductor"], 1)
        self.assertEqual(set(data), {"stages_closed", "stage_minutes", "human_messages_after_dispatch",
                                     "rejections_changed_work", "records_per_seat", "nudges"})


if __name__ == "__main__":
    unittest.main()
