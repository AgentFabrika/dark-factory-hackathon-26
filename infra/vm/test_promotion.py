import unittest
from types import SimpleNamespace as R

from infra.vm.promotion import accepted_revision, compare_pairs

REV = "a" * 40


def record(who, verb, sha=REV):
    return R(sender_id=who, verb=verb, stage=1, sha=sha)


BUILD = record("Builder", "BUILD")
ACCEPT = record("Verifier", "ACCEPT")
PASS = record("Evaluator", "PASS")
CLOSE = record("Conductor", "CLOSE")
GOOD = [BUILD, ACCEPT, PASS, CLOSE]


class Publication(unittest.TestCase):
    def test_paired(self):
        self.assertEqual(accepted_revision(GOOD, 1), REV)
        self.assertEqual(
            accepted_revision(
                [
                    record("Builder", "BUILD", "f" * 40),
                    record("Evaluator", "FAIL", "f" * 40),
                    *GOOD,
                ],
                1,
            ),
            REV,
        )

    def test_false_closures(self):
        for records in (
            [BUILD, CLOSE],
            [ACCEPT, PASS, CLOSE],
            [BUILD, PASS, CLOSE, ACCEPT],
            [BUILD, ACCEPT, record("Builder", "PASS"), CLOSE],
            [BUILD, ACCEPT, record("Evaluator", "PASS", "b" * 40), CLOSE],
            [*GOOD[:-1], record("Verifier", "REJECT"), CLOSE],
            [*GOOD[:-1], record("Builder", "BUILD", "f" * 40), CLOSE],
            [*GOOD, record("Evaluator", "FAIL")],
        ):
            with self.subTest(records=records), self.assertRaises(ValueError):
                accepted_revision(records, 1)


def panel():
    return [
        dict(
            index=i,
            stage=i // 3 + 1,
            profile="normal",
            passed=True,
            days=90,
            peak=0.25,
            loss=100,
        )
        for i in range(12)
    ]


class Selection(unittest.TestCase):
    def test_loss_and_regression(self):
        rows = panel()
        for row in rows:
            row["loss"] = 90
        result = compare_pairs(panel(), rows)
        self.assertTrue(result["improved"])
        self.assertEqual(result["wins"], 12)
        rows[-1].update(loss=110, profile="other")
        reference = panel()
        reference[-1].update(profile="other")
        result = compare_pairs(reference, rows)
        self.assertLess(result["loss_delta"], 0)
        self.assertEqual(result["worse_profiles"], ["4/other"])

    def test_incomplete(self):
        for bad in [
            dict(passed=False, loss=None),
            dict(request_timeout=True),
            dict(peak=1.1),
            dict(days=89),
            dict(loss=None),
            dict(loss=float("nan")),
        ]:
            rows = panel()
            rows[0].update(loss=0)
            rows[-1].update(bad)
            r = compare_pairs(panel(), rows)
            self.assertFalse(r["improved"])
            self.assertIsNone(r["loss_delta"])
            self.assertEqual(r["failed"], [11])

    def test_alignment(self):
        for changes in [dict(index=0), dict(stage=2), dict(profile="other")]:
            rows = panel()
            rows[-1].update(changes)
            with self.assertRaises(ValueError):
                compare_pairs(panel(), rows)
        with self.assertRaises(ValueError):
            compare_pairs(panel(), panel()[:-1])
        with self.assertRaises(ValueError):
            compare_pairs(panel()[:-1], panel()[:-1])
