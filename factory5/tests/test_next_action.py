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


def objective():
    """An objective stage: ASSIGN says so, and all four contracts are in by minute 3."""
    return [rec("ASSIGN", "Conductor", None, 0, "@[[b0]]\n\npart 1/1\nObjective: yes\nspec")] + contracts()


def good(sha, at, module="none yet"):
    return [rec("BUILD", "Builder", sha, at, f"\n\nModule: {module}"),
            rec("ACCEPT", "Verifier", sha, at + 1), rec("PASS", "Evaluator", sha, at + 2)]


def handoff_rec(sha, at):
    return rec("BLOCKED", "Optimizer", sha, at, "@[[b0]]\n\nHANDOFF module")


def act(recs, now_min=5, started_min=0, stage=1):
    return next_action(recs, stage, T0 + timedelta(minutes=now_min),
                       T0 + timedelta(minutes=started_min))


class NextActionTests(unittest.TestCase):
    def test_wait_contracts_until_all(self):
        r = [rec("ASSIGN", "Conductor", minute=0)] + contracts(("Builder", "Optimizer", "Verifier"))
        self.assertEqual(act(r)[0], "WAIT_CONTRACTS")
        r += [rec("CONTRACT", "Evaluator", minute=4)]
        self.assertEqual(act(r)[0], "WAIT_BUILD")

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
        self.assertEqual(act(r, 361, 0)[0], "SHIP_BEST:none")
        r.insert(len(contracts()) + 1, rec("ACCEPT", "Verifier", A, 5))
        self.assertEqual(act(r, 361, 0)[0], "SHIP_BEST:none")

    def test_objective_stage_waits_for_the_handoff(self):
        r = objective() + good(A, 5)
        self.assertEqual(act(r, 8)[0], "WAIT_BUILD")
        self.assertEqual(act(r, 1 + 55)[0], "WAIT_BUILD")       # Optimizer CONTRACT is at minute 1
        self.assertEqual(act(r, 1 + 86)[0], f"CLOSE:{A}")

    def test_no_objective_closes_at_once(self):
        r = [rec("ASSIGN", "Conductor", None, 0, "\n\npart 1/1\nObjective: no")] + contracts() + good(A, 5)
        self.assertEqual(act(r, 8)[0], f"CLOSE:{A}")

    def test_build_without_the_module_does_not_close(self):
        r = objective() + [handoff_rec(C, 4)] + good(A, 5)
        self.assertEqual(act(r, 8)[0], "WAIT_BUILD")
        r += good(B, 9, module=f"{C}, files unchanged")
        self.assertEqual(act(r, 12)[0], f"CLOSE:{B}")

    def test_untaken_handoff_nudges_the_builder_then_lets_go(self):
        r = objective() + good(A, 5) + [handoff_rec(C, 10)]
        self.assertEqual(act(r, 10 + 15)[0], "WAIT_BUILD")
        self.assertEqual(act(r, 10 + 16)[0], "NUDGE:Builder")
        r.append(rec("BLOCKED", "Conductor", A, 27, "\n\nNUDGED Builder"))
        self.assertEqual(act(r, 10 + 18)[0], "WAIT_BUILD")
        self.assertEqual(act(r, 10 + 31)[0], f"CLOSE:{A}")

    def test_only_the_latest_handoff_counts(self):
        r = objective() + [handoff_rec(C, 4)] + good(A, 5, module=C) + [handoff_rec("d" * 40, 9)]
        self.assertEqual(act(r, 10)[0], "WAIT_BUILD")

    def test_budget_ends_the_wait(self):
        r = objective() + good(A, 5) + [handoff_rec(C, 110)]
        self.assertEqual(act(r, 361, 0)[0], f"CLOSE:{A}")

    def test_optimization_build_is_not_a_fix_round(self):
        r = contracts() + good(A, 5) + [rec("BUILD", "Builder", B, 10), rec("FAIL", "Evaluator", B, 11),
                                        rec("BUILD", "Builder", C, 12), rec("FAIL", "Evaluator", C, 13)]
        action, reason = act(r, 14)
        self.assertEqual(action, f"FIX:{C}")
        self.assertIn("fix round 2", reason)
        d = "d" * 40
        r += [rec("BUILD", "Builder", d, 15), rec("FAIL", "Evaluator", d, 16)]
        self.assertEqual(act(r, 17)[0], f"FIX:{d}")  # no cap on fix rounds (ADR-042)
        self.assertEqual(act(r, 361, 0)[0], f"SHIP_BEST:{A}")

    def test_late_failure_on_an_old_build_is_not_a_fix_round(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("BUILD", "Builder", B, 6),
                           rec("FAIL", "Evaluator", A, 7), rec("REJECT", "Verifier", B, 8)]
        self.assertIn("fix round 1", act(r, 9)[1])

    def test_a_build_in_review_gets_a_grace_past_the_budget(self):
        r = contracts() + good(A, 5) + [rec("BUILD", "Builder", B, 355), rec("ACCEPT", "Verifier", B, 358)]
        self.assertNotIn("SHIP_BEST", act(r, 410, 0)[0])  # time never decides a verdict
        self.assertNotIn("SHIP_BEST", act(r, 418, 0)[0])
        self.assertEqual(act(r, 419, 0)[0], f"SHIP_BEST:{A}")  # but a silent room does not wait forever
        self.assertEqual(act(r + [rec("PASS", "Evaluator", B, 379)], 380, 0)[0], f"CLOSE:{B}")
        self.assertEqual(act(r + [rec("FAIL", "Evaluator", B, 379)], 380, 0)[0], f"SHIP_BEST:{A}")

    def test_a_fix_sent_within_the_budget_still_finishes(self):
        """Time never decides a verdict: a FIX sent before the budget ends gets its BUILD and verdicts."""
        r = contracts() + good(A, 5) + [rec("BUILD", "Builder", B, 350), rec("FAIL", "Evaluator", B, 352),
                                        rec("BLOCKED", "Conductor", B, 355, "\n\nFIX round 1")]
        self.assertNotIn("SHIP_BEST", act(r, 380, 0)[0])
        r2 = r + [rec("BUILD", "Builder", C, 390), rec("ACCEPT", "Verifier", C, 400), rec("PASS", "Evaluator", C, 405)]
        self.assertEqual(act(r2, 406, 0)[0], f"CLOSE:{C}")
        self.assertNotIn("SHIP_BEST", act(r, 414, 0)[0])
        self.assertEqual(act(r, 416, 0)[0], f"SHIP_BEST:{A}")
        late = r[:-1] + [rec("BLOCKED", "Conductor", B, 365, "\n\nFIX round 1")]
        self.assertEqual(act(late, 380, 0)[0], f"SHIP_BEST:{A}")

    def test_ship_best_prefers_accept_and_pass(self):
        r = contracts() + good(A, 5) + [rec("BUILD", "Builder", B, 50), rec("ACCEPT", "Verifier", B, 55),
                                        rec("FAIL", "Evaluator", B, 56)]
        self.assertEqual(act(r, 361, 0)[0], f"SHIP_BEST:{A}")

    def test_ship_best_never_ships_a_failed_or_withdrawn_build(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Verifier", A, 6),
                           rec("FAIL", "Evaluator", A, 7)]
        self.assertEqual(act(r, 361, 0)[0], "SHIP_BEST:none")
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Verifier", A, 6),
                           rec("REJECT", "Verifier", A, 7)]
        self.assertEqual(act(r, 361, 0)[0], "SHIP_BEST:none")

    def test_fix_reason_names_the_optimization_box(self):
        r = objective() + [handoff_rec(C, 4), rec("BUILD", "Builder", A, 5, f"Module: {C}"),
                           rec("FAIL", "Evaluator", A, 6)]
        self.assertIn("optimization box open", act(r, 7)[1])
        r.append(rec("BLOCKED", "Conductor", A, 22, "\n\nNUDGED Builder"))
        self.assertIn("optimization box closed", act(r, 1 + 76)[1])

    def test_open_box_leaves_an_evaluator_failure_to_the_optimizer(self):
        r = objective() + [handoff_rec(C, 4), rec("BUILD", "Builder", A, 5, f"Module: {C}"),
                           rec("FAIL", "Evaluator", A, 6)]
        self.assertEqual(act(r, 6 + 16)[0], f"FIX:{A}")
        self.assertEqual(act(r, 1 + 76)[0], "NUDGE:Builder")
        r.append(handoff_rec("d" * 40, 10))
        self.assertEqual(act(r, 10 + 16)[0], "NUDGE:Builder")

    def test_open_box_gives_the_optimizer_only_the_first_fix_round(self):
        D = "d" * 40
        r = objective() + [handoff_rec(C, 4), rec("BUILD", "Builder", A, 5, f"Module: {C}"),
                           rec("FAIL", "Evaluator", A, 6), handoff_rec(D, 10),
                           rec("BUILD", "Builder", B, 12, f"Module: {D}"), rec("FAIL", "Evaluator", B, 14)]
        self.assertEqual(act(r, 14 + 16)[0], "NUDGE:Builder")

    def test_open_box_does_not_hold_back_a_verifier_reject(self):
        r = objective() + [handoff_rec(C, 4), rec("BUILD", "Builder", A, 5, f"Module: {C}"),
                           rec("FAIL", "Evaluator", A, 6), rec("REJECT", "Verifier", A, 6)]
        self.assertEqual(act(r, 6 + 16)[0], "NUDGE:Builder")

    def test_box_is_anchored_on_the_first_optimizer_contract(self):
        r = objective() + good(A, 5) + [rec("CONTRACT", "Optimizer", minute=30)]
        self.assertEqual(act(r, 1 + 86)[0], f"CLOSE:{A}")

    def test_nudge_once(self):
        r = contracts(("Builder", "Optimizer", "Verifier"))
        self.assertEqual(act(r, 2 + 16)[0], "NUDGE:Evaluator")
        r.append(rec("BLOCKED", "Conductor", None, 19, "\n\nNUDGED Evaluator"))
        self.assertEqual(act(r, 20)[0], "WAIT_CONTRACTS")

    def test_no_nudge_before_15_min(self):
        r = contracts(("Builder", "Optimizer", "Verifier"))
        self.assertEqual(act(r, 2 + 14)[0], "WAIT_CONTRACTS")

    def test_silent_seat_does_not_hold_back_the_first_build(self):
        # The Optimizer never posts its CONTRACT; the other three post at minute 1.
        r = [rec("ASSIGN", "Conductor", None, 0, "@[[b0]]\n\npart 1/1\nObjective: yes\nspec")]
        r += [rec("CONTRACT", s, minute=1) for s in ("Builder", "Verifier", "Evaluator")]
        r.append(rec("BLOCKED", "Conductor", None, 17, "\n\nNUDGED Optimizer"))
        self.assertEqual(act(r, 1 + 30)[0], "WAIT_CONTRACTS")
        action, reason = act(r, 1 + 76)
        self.assertEqual(action, "NUDGE:Builder")
        self.assertNotIn("contracts complete", reason)
        # The Builder posts the reference build and it is judged: close, whoever stayed silent.
        r += good(A, 48)
        self.assertEqual(act(r, 52)[0], f"CLOSE:{A}")

    def test_wait_build_reason_does_not_claim_complete_contracts(self):
        r = [rec("CONTRACT", s, minute=1) for s in ("Builder", "Verifier", "Evaluator")]
        r.append(rec("BLOCKED", "Conductor", None, 17, "\n\nNUDGED Optimizer"))
        r.append(rec("BLOCKED", "Conductor", None, 47, "\n\nNUDGED Builder"))
        action, reason = act(r, 1 + 50)
        self.assertEqual(action, "WAIT_BUILD")
        self.assertIn("first BUILD", reason)
        self.assertNotIn("contracts complete", reason)

    def test_nudge_picks_first_missing_in_order(self):
        r = [rec("CONTRACT", "Verifier", minute=0)]
        self.assertEqual(act(r, 16)[0], "NUDGE:Builder")

    def test_nudge_builder_and_verdict_seats(self):
        self.assertEqual(act(contracts(), 3 + 46)[0], "NUDGE:Builder")
        r = contracts() + [rec("BUILD", "Builder", A, 5)]
        self.assertEqual(act(r, 21)[0], "NUDGE:Verifier")
        r.append(rec("ACCEPT", "Verifier", A, 6))
        self.assertEqual(act(r, 22)[0], "NUDGE:Evaluator")

    def test_first_build_is_not_held_for_the_optimization_box(self):
        # ADR-036: the first BUILD is due as soon as the reference passes its checks.
        self.assertEqual(act(contracts(), 3 + 14)[0], "WAIT_BUILD")
        self.assertEqual(act(contracts(), 3 + 16)[0], "NUDGE:Builder")
        self.assertEqual(act(objective(), 3 + 16)[0], "NUDGE:Builder")

    def test_builder_nudge_needs_stall_too(self):
        r = contracts() + [rec("BLOCKED", "Optimizer", A, 40, "\n\nHANDOFF module")]
        self.assertEqual(act(r, 3 + 46)[0], "WAIT_BUILD")
        self.assertEqual(act(r, 40 + 16)[0], "NUDGE:Builder")

    def test_stalled_fix_nudges_builder_once(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("REJECT", "Verifier", A, 6),
                           rec("BLOCKED", "Conductor", A, 7, "\n\nFIX round 1")]
        self.assertEqual(act(r, 6 + 14)[0], f"FIX:{A}")
        self.assertEqual(act(r, 6 + 16)[0], "NUDGE:Builder")
        r.append(rec("BLOCKED", "Conductor", A, 23, "\n\nNUDGED Builder"))
        self.assertEqual(act(r, 6 + 30)[0], f"FIX:{A}")

    def test_stalled_fix_cleared_by_new_build(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("FAIL", "Evaluator", A, 6),
                           rec("BUILD", "Builder", B, 20)]
        self.assertEqual(act(r, 6 + 16)[0], "WAIT_VERDICTS")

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

    def test_ship_best_prefers_a_measured_build_over_an_unjudged_one(self):
        ev = "\n\nFailed: objective\nLatency at max volume: p50 98 ms, p99 165 ms, budget 1000 ms\n"
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Verifier", A, 6),
                           rec("BUILD", "Builder", B, 10), rec("ACCEPT", "Verifier", B, 11),
                           rec("FAIL", "Evaluator", B, 12, ev)]
        self.assertEqual(act(r, 361, 0)[0], f"SHIP_BEST:{B}")

    def test_ship_best_skips_objective_fail_without_measured_latency(self):
        ev = "\n\nFailed: objective\nLatency at max volume: not measured\n"
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Verifier", A, 6),
                           rec("FAIL", "Evaluator", A, 7, ev)]
        self.assertEqual(act(r, 361, 0)[0], "SHIP_BEST:none")

    def test_ship_best_skips_a_latency_fail(self):
        ev = "\n\nFailed: latency\nLatency at max volume: p50 1464 ms, p99 2281 ms, budget 1000 ms\n"
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Verifier", A, 6),
                           rec("FAIL", "Evaluator", A, 7, ev)]
        self.assertEqual(act(r, 361, 0)[0], "SHIP_BEST:none")

    def test_stage_budget(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Verifier", A, 6)]
        self.assertNotEqual(act(r, 66, 0)[0].split(":")[0], "SHIP_BEST")
        self.assertEqual(act(r, 361, 0)[0], f"SHIP_BEST:{A}")  # in review, but silent for over 1 h
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("REJECT", "Verifier", A, 6)]
        self.assertEqual(act(r, 361, 0)[0], "SHIP_BEST:none")

    def test_qualified_close_beats_budget(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Verifier", A, 6),
                           rec("PASS", "Evaluator", A, 7)]
        self.assertEqual(act(r, 361, 0)[0], f"CLOSE:{A}")

    def test_close_from_non_conductor_ignored(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("CLOSE", "Builder", A, 6)]
        self.assertEqual(act(r, 7)[0], "WAIT_VERDICTS")

    def test_wrong_role_verdicts_ignored(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Optimizer", A, 6),
                           rec("PASS", "Verifier", A, 7), rec("BUILD", "Verifier", B, 8)]
        self.assertEqual(act(r, 9)[0], "WAIT_VERDICTS")
        self.assertEqual(act(r, 361, 0)[0], "SHIP_BEST:none")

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
                code = handoff.main(["next", "--room", "r", "--stage", "1",
                                     "--started", "2026-12-17T09:00:00Z", "--now", "2026-12-17T09:05:00Z",
                                     "--seats", str(p)], transport=T())
        self.assertEqual(code, 0)
        self.assertTrue(out.getvalue().startswith("WAIT_CONTRACTS "))
        self.assertEqual(len(out.getvalue().strip().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
