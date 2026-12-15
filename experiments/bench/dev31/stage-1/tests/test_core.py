import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from exposure import rules


class RulesTest(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(rules.version_key("1.10.0"), (1, 10, 0))
        self.assertEqual(rules.version_key("0.0.0"), (0, 0, 0))
        self.assertEqual(rules.version_key("999999999.999999999.999999999"),
                         (999999999, 999999999, 999999999))
        for bad in ("1.2", "01.2.3", "1.02.3", "1.2.03", "1.2.3.4", "1.2.3-rc",
                    "1000000000.0.0", "1.2.3\n", "", 123, None):
            with self.assertRaises(ValueError):
                rules.version_key(bad)
        self.assertGreater(rules.version_key("1.10.0"), rules.version_key("1.9.0"))

    def test_ranges(self):
        ranges = [{"introduced": "1.0.0", "fixed": "1.2.0"},
                  {"introduced": "2.0.0", "fixed": None}]
        self.assertTrue(rules.in_ranges("1.0.0", ranges))
        self.assertTrue(rules.in_ranges("1.1.9", ranges))
        self.assertFalse(rules.in_ranges("1.9.0", ranges))
        self.assertTrue(rules.in_ranges("2.0.0", ranges))
        self.assertTrue(rules.in_ranges("9.0.0", ranges))
        self.assertTrue(rules.in_ranges("0.1.0", [{"introduced": None,
                                                  "fixed": "1.0.0"}]))

    def test_bands_and_weight(self):
        self.assertEqual(rules.fix_by_day(10, 90), 17)
        self.assertEqual(rules.fix_by_day(10, 89), 40)
        self.assertEqual(rules.fix_by_day(10, 70), 40)
        self.assertEqual(rules.fix_by_day(10, 69), 100)
        self.assertEqual(rules.fix_by_day(10, 40), 100)
        self.assertEqual(rules.fix_by_day(10, 39), 190)
        self.assertEqual(rules.exposure_weight(3, 75, None, 0, 30), 225)
        self.assertEqual(rules.exposure_weight(3, 75, 5, 5, 30), 2250)
        self.assertEqual(rules.exposure_weight(3, 75, None, 31, 30), 1125)
        self.assertEqual(rules.exposure_weight(3, 75, 5, 31, 30), 11250)
        self.assertEqual(rules.exposure_weight(3, 75, 6, 5, 30), 225)

    def _state(self):
        return {
            "day": 7,
            "slots": 2,
            "deployments": {
                "d1": {"criticality": 3, "windows": [0], "packages": {"libz": "1.0.0"}},
                "d2": {"criticality": 5, "windows": [0], "packages": {"libz": "1.0.0"}},
                "d3": {"criticality": 5, "windows": [1], "packages": {"libz": "1.0.0"}},
            },
            "releases": {"libz": ["1.0.0", "1.1.0", "1.2.0"]},
            "advisories": {
                "A1": {"advisory_id": "A1", "package": "libz",
                       "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                       "severity": 50, "likelihood": 100, "published_day": 0,
                       "exploited_day": None},
                "A2": {"advisory_id": "A2", "package": "libz",
                       "ranges": [{"introduced": "1.0.0", "fixed": "1.1.0"}],
                       "severity": 90, "likelihood": 100, "published_day": 0,
                       "exploited_day": None},
            },
            "exposures": [
                {"deployment_id": "d1", "advisory_id": "A1", "package": "libz",
                 "version": "1.0.0", "opened_day": 0, "fix_by": 90, "exploited": False},
                {"deployment_id": "d1", "advisory_id": "A2", "package": "libz",
                 "version": "1.0.0", "opened_day": 0, "fix_by": 7, "exploited": False},
                {"deployment_id": "d2", "advisory_id": "A1", "package": "libz",
                 "version": "1.0.0", "opened_day": 0, "fix_by": 90, "exploited": False},
                {"deployment_id": "d3", "advisory_id": "A1", "package": "libz",
                 "version": "1.0.0", "opened_day": 0, "fix_by": 90, "exploited": False},
            ],
        }

    def test_starting_policy_and_validation(self):
        state = self._state()
        self.assertEqual(rules.starting_policy({**state, "slots": 0}), [])
        plan = rules.starting_policy(state)
        self.assertEqual(plan, [
            {"deployment_id": "d1", "package": "libz", "version": "1.1.0"},
            {"deployment_id": "d2", "package": "libz", "version": "1.2.0"},
        ])
        self.assertEqual(rules.validate_plan(state, plan, 2), plan)
        with self.assertRaises(ValueError):
            rules.validate_plan(state, plan[:1], 2)
        with self.assertRaises(ValueError):
            rules.validate_plan(state, [
                {"deployment_id": "d1", "package": "libz", "version": "1.2.0"},
                {"deployment_id": "d1", "package": "libz", "version": "1.2.0"}], 2)
        with self.assertRaises(ValueError):
            rules.validate_plan(state, [
                {"deployment_id": "d3", "package": "libz", "version": "1.2.0"}], 1)
        with self.assertRaises(ValueError):
            rules.validate_plan(state, [
                {"deployment_id": "d1", "package": "libz", "version": "1.0.0"}], 1)
        with self.assertRaises(ValueError):
            rules.validate_plan(state, plan, 1)
        self.assertEqual(rules.validate_plan(
            state, [{"deployment_id": "d1", "package": "libz", "version": "1.2.0"}], 1),
            [{"deployment_id": "d1", "package": "libz", "version": "1.2.0"}])


if __name__ == "__main__":
    unittest.main()
