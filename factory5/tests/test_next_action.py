import io
import sys
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import handoff  # noqa: E402
from handoff import Record, next_action, records  # noqa: E402

A, B, C = "a" * 40, "b" * 40, "c" * 40
T0 = datetime(2026, 12, 17, 9, 0, tzinfo=timezone.utc)
SEATS = {"Conductor": "c0", "Builder": "b0", "Optimizer": "o0", "Verifier": "v0", "Evaluator": "e0"}


def rec(verb, seat, sha=None, minute=0, body="", stage=1):
    at = (T0 + timedelta(minutes=minute)).isoformat()
    return Record(verb, stage, sha, body, seat, at)


def contracts(seats=("Builder", "Optimizer", "Verifier", "Evaluator")):
    return [rec("CONTRACT", s, minute=i) for i, s in enumerate(seats)]


def act(recs, now_min=5, started_min=0, objective=True, stage=1):
    return next_action(recs, stage, objective, T0 + timedelta(minutes=now_min),
                       T0 + timedelta(minutes=started_min))


class NextActionTests(unittest.TestCase):
    def test_wait_contracts_until_all(self):
        r = [rec("ASSIGN", "Conductor", minute=0)] + contracts(("Builder", "Optimizer", "Verifier"))
        self.assertEqual(act(r)[0], "WAIT_CONTRACTS")
        r += [rec("CONTRACT", "Evaluator", minute=4)]
        self.assertEqual(act(r)[0], "WAIT_BUILD")

    def test_wait_build_when_not_objective(self):
        self.assertEqual(act(contracts(), objective=False)[0], "WAIT_BUILD")

    def test_close_requires_same_sha(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Verifier", A, 6),
                           rec("PASS", "Evaluator", B, 7)]
        self.assertEqual(act(r, 8)[0], "WAIT_VERDICTS")
        r.append(rec("PASS", "Evaluator", A, 8))
        self.assertEqual(act(r, 9)[0], f"CLOSE:{A}")

    def test_stale_verdict_ignored(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Verifier", A, 6),
                           rec("PASS", "Evaluator", A, 7), rec("BUILD", "Builder", B, 8)]
        self.assertEqual(act(r, 9)[0], "WAIT_VERDICTS")

    def test_fix_then_budget(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("REJECT", "Verifier", A, 6)]
        self.assertEqual(act(r, 7)[0], f"FIX:{A}")
        r += [rec("BUILD", "Builder", B, 8), rec("FAIL", "Evaluator", B, 9)]
        self.assertEqual(act(r, 10)[0], f"FIX:{B}")
        r += [rec("BUILD", "Builder", C, 11), rec("REJECT", "Verifier", C, 12)]
        self.assertEqual(act(r, 13)[0], "SHIP_BEST:none")
        r.insert(len(contracts()) + 1, rec("ACCEPT", "Verifier", A, 5))
        self.assertEqual(act(r, 13)[0], f"SHIP_BEST:{A}")

    def test_nudge_once(self):
        r = contracts(("Builder", "Optimizer", "Verifier"))
        self.assertEqual(act(r, 2 + 16)[0], "NUDGE:Evaluator")
        r.append(rec("BLOCKED", "Conductor", None, 19, "\n\nNUDGED Evaluator"))
        self.assertEqual(act(r, 20)[0], "WAIT_CONTRACTS")

    def test_no_nudge_before_15_min(self):
        r = contracts(("Builder", "Optimizer", "Verifier"))
        self.assertEqual(act(r, 2 + 14)[0], "WAIT_CONTRACTS")

    def test_nudge_picks_first_missing_in_order(self):
        r = [rec("CONTRACT", "Verifier", minute=0)]
        self.assertEqual(act(r, 16)[0], "NUDGE:Builder")

    def test_nudge_builder_and_verdict_seats(self):
        self.assertEqual(act(contracts(), 3 + 46)[0], "NUDGE:Builder")
        r = contracts() + [rec("BUILD", "Builder", A, 5)]
        self.assertEqual(act(r, 21)[0], "NUDGE:Verifier")
        r.append(rec("ACCEPT", "Verifier", A, 6))
        self.assertEqual(act(r, 22)[0], "NUDGE:Evaluator")

    def test_builder_nudge_waits_for_optimization_box(self):
        self.assertEqual(act(contracts(), 3 + 35)[0], "WAIT_BUILD")
        self.assertEqual(act(contracts(), 3 + 46)[0], "NUDGE:Builder")

    def test_builder_nudge_needs_stall_too(self):
        r = contracts() + [rec("BLOCKED", "Optimizer", A, 40, "\n\nHANDOFF module")]
        self.assertEqual(act(r, 3 + 46)[0], "WAIT_BUILD")
        self.assertEqual(act(r, 40 + 16)[0], "NUDGE:Builder")

    def test_stalled_fix_nudges_builder_once(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("REJECT", "Verifier", A, 6),
                           rec("BLOCKED", "Conductor", A, 7, "\n\nFIX round 1 of 2")]
        self.assertEqual(act(r, 6 + 14)[0], f"FIX:{A}")
        self.assertEqual(act(r, 6 + 16)[0], "NUDGE:Builder")
        r.append(rec("BLOCKED", "Conductor", A, 23, "\n\nNUDGED Builder"))
        self.assertEqual(act(r, 6 + 30)[0], f"FIX:{A}")

    def test_stalled_fix_cleared_by_new_build(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("FAIL", "Evaluator", A, 6),
                           rec("BUILD", "Builder", B, 20)]
        self.assertEqual(act(r, 6 + 16)[0], "WAIT_VERDICTS")

    def test_stuck_surfaces_until_decision_names_the_seat(self):
        r = contracts(("Builder", "Optimizer")) + [rec("BLOCKED", "Verifier", None, 3, "@[[c0]]\n\nSTUCK no tool")]
        self.assertEqual(act(r, 4), ("STUCK:Verifier", "STUCK no tool"))
        r.append(rec("BLOCKED", "Conductor", None, 5, "@[[v0]]\n\nDECISION Builder: unrelated"))
        self.assertEqual(act(r, 6)[0], "STUCK:Verifier")
        r.append(rec("BLOCKED", "Conductor", None, 6, "@[[v0]]\n\nDECISION Verifier: use the reference"))
        self.assertEqual(act(r, 7)[0], "WAIT_CONTRACTS")

    def test_second_stuck_needs_second_decision(self):
        r = contracts() + [rec("BLOCKED", "Builder", None, 4, "\n\nSTUCK a"),
                           rec("BLOCKED", "Conductor", None, 5, "\n\nDECISION Builder: x"),
                           rec("BLOCKED", "Builder", None, 6, "\n\nSTUCK b")]
        self.assertEqual(act(r, 7), ("STUCK:Builder", "STUCK b"))

    def test_repost_stuck_answered_by_decision_after_original(self):
        r = contracts() + [rec("BLOCKED", "Builder", None, 4, "\n\nSTUCK a"),
                           rec("BLOCKED", "Conductor", None, 5, "\n\nDECISION Builder: x"),
                           rec("BLOCKED", "Builder", None, 6, "\n\nSTUCK a (REPOST)")]
        self.assertEqual(act(r, 7)[0], "WAIT_BUILD")

    def test_repost_without_original_still_needs_decision(self):
        r = contracts() + [rec("BLOCKED", "Builder", None, 4, "\n\nSTUCK c (REPOST)")]
        self.assertEqual(act(r, 5)[0], "STUCK:Builder")

    def test_decision_match_is_loose_on_case_and_punctuation(self):
        r = contracts() + [rec("BLOCKED", "Verifier", None, 4, "\n\nSTUCK x"),
                           rec("BLOCKED", "Conductor", None, 5, "\n\nDECISION: verifier use the reference")]
        self.assertEqual(act(r, 6)[0], "WAIT_BUILD")

    def test_budget_outranks_open_stuck(self):
        r = contracts() + [rec("BLOCKED", "Verifier", None, 4, "\n\nSTUCK x")]
        self.assertEqual(act(r, 121)[0], "SHIP_BEST:none")

    def test_close_outranks_open_stuck(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("BLOCKED", "Optimizer", A, 6, "\n\nSTUCK x"),
                           rec("ACCEPT", "Verifier", A, 7), rec("PASS", "Evaluator", A, 8)]
        self.assertEqual(act(r, 9)[0], f"CLOSE:{A}")

    def test_fix_rounds_exhausted_outranks_open_stuck(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("REJECT", "Verifier", A, 6),
                           rec("BUILD", "Builder", B, 8), rec("REJECT", "Verifier", B, 9),
                           rec("BUILD", "Builder", C, 11), rec("BLOCKED", "Builder", C, 12, "\n\nSTUCK x"),
                           rec("REJECT", "Verifier", C, 13)]
        self.assertEqual(act(r, 14)[0], "SHIP_BEST:none")

    def test_stuck_from_conductor_or_stranger_ignored(self):
        r = contracts() + [rec("BLOCKED", "Conductor", None, 4, "\n\nSTUCK self")]
        self.assertEqual(act(r, 5)[0], "WAIT_BUILD")

    def test_stalled_fix_measured_from_handoff(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("FAIL", "Evaluator", A, 6),
                           rec("BLOCKED", "Optimizer", C, 15, "@[[b0]]\n\nHANDOFF module")]
        self.assertEqual(act(r, 6 + 16)[0], f"FIX:{A}")
        self.assertEqual(act(r, 15 + 16)[0], "NUDGE:Builder")

    def test_stalled_fix_nudges_again_after_a_later_handoff(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("FAIL", "Evaluator", A, 6),
                           rec("BLOCKED", "Conductor", A, 23, "\n\nNUDGED Builder"),
                           rec("BLOCKED", "Optimizer", C, 30, "\n\nHANDOFF module")]
        self.assertEqual(act(r, 30 + 14)[0], f"FIX:{A}")
        self.assertEqual(act(r, 30 + 16)[0], "NUDGE:Builder")

    def test_stage_budget(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Verifier", A, 6)]
        self.assertEqual(act(r, 121, 0)[0], f"SHIP_BEST:{A}")
        self.assertNotEqual(act(r, 120, 0)[0].split(":")[0], "SHIP_BEST")

    def test_qualified_close_beats_budget(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Verifier", A, 6),
                           rec("PASS", "Evaluator", A, 7)]
        self.assertEqual(act(r, 121, 0)[0], f"CLOSE:{A}")

    def test_close_from_non_conductor_ignored(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("CLOSE", "Builder", A, 6)]
        self.assertEqual(act(r, 7)[0], "WAIT_VERDICTS")

    def test_wrong_role_verdicts_ignored(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Optimizer", A, 6),
                           rec("PASS", "Verifier", A, 7), rec("BUILD", "Verifier", B, 8)]
        self.assertEqual(act(r, 9)[0], "WAIT_VERDICTS")
        self.assertEqual(act(r, 121, 0)[0], "SHIP_BEST:none")

    def test_wrong_role_assign_contract_ignored(self):
        r = [rec("ASSIGN", "Builder", None, 0), rec("CONTRACT", "Conductor", None, 1)]
        self.assertEqual(act(r, 30)[0], "WAIT_CONTRACTS")
        self.assertEqual(act(r, 30)[1].count("Builder"), 1)

    def test_close_record_means_next_stage(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("CLOSE", "Conductor", A, 6)]
        self.assertEqual(act(r, 500)[0], "NEXT_STAGE")

    def test_other_stage_ignored(self):
        r = [rec("CLOSE", "Conductor", A, 1, stage=2)]
        self.assertEqual(act(r)[0], "WAIT_CONTRACTS")

    def test_unknown_sender_ignored(self):
        content = f"BUILD stage=1 sha={A}\n\nbody"
        msgs = [{"sender_id": "zz", "content": content, "inserted_at": "2026-12-17T09:00:00Z"},
                {"sender_id": "b0", "content": f"CONTRACT stage=1 sha={'none'}\n\nx",
                 "inserted_at": "2026-12-17T09:01:00+00:00"}]
        rs = records(msgs, SEATS)
        self.assertEqual([(r.verb, r.sender_id) for r in rs], [("CONTRACT", "Builder")])

    def test_quoted_header_ignored(self):
        content = f"CONTRACT stage=1 sha=none\n\nquoting:\nBUILD stage=1 sha={A}"
        msgs = [{"sender_id": "b0", "content": content, "inserted_at": "2026-12-17T09:00:00"}]
        rs = records(msgs, SEATS)
        self.assertEqual([r.verb for r in rs], ["CONTRACT"])
        self.assertEqual(act(rs)[0], "WAIT_CONTRACTS")

    def test_records_sorted_by_time(self):
        msgs = [{"sender_id": "b0", "content": f"BUILD stage=1 sha={A}", "inserted_at": "2026-12-17T10:00:00Z"},
                {"sender_id": "c0", "content": "ASSIGN stage=1 sha=none", "inserted_at": "2026-12-17T09:00:00Z"}]
        self.assertEqual([r.verb for r in records(msgs, SEATS)], ["ASSIGN", "BUILD"])


class NextCliTests(unittest.TestCase):
    def test_cli_prints_action(self):
        class T:
            def history(self, room):
                return [{"sender_id": "c0", "content": "ASSIGN stage=1 sha=none",
                         "inserted_at": "2026-12-17T09:00:00Z"}]
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "seats.json"
            p.write_text(json.dumps({"room": "r", "seats": {k: {"id": v} for k, v in SEATS.items()}}))
            out = io.StringIO()
            with redirect_stdout(out):
                code = handoff.main(["next", "--room", "r", "--stage", "1", "--objective", "yes",
                                     "--started", "2026-12-17T09:00:00Z", "--now", "2026-12-17T09:05:00Z",
                                     "--seats", str(p)], transport=T())
        self.assertEqual(code, 0)
        self.assertTrue(out.getvalue().startswith("WAIT_CONTRACTS "))
        self.assertEqual(len(out.getvalue().strip().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
