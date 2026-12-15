import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import planning


def make_snapshot(day=7, slots=2, deployments=None, releases=None,
                  advisories=None, open_exposures=None):
    return {
        "day": day,
        "slots": slots,
        "highest_day": day,
        "releases": releases or {},
        "advisories": advisories or [],
        "deployments": deployments or [],
        "open_exposures": open_exposures or [],
    }


def dep(deployment_id, windows, packages, criticality=3, team_id="t1"):
    return {"deployment_id": deployment_id, "team_id": team_id,
            "criticality": criticality, "windows": windows,
            "packages": packages, "last_scan_day": 0}


def adv(advisory_id, package, ranges, severity=75, likelihood=100,
        published_day=0, exploited_day=None):
    return {"advisory_id": advisory_id, "package": package, "ranges": ranges,
            "severity": severity, "likelihood": likelihood,
            "published_day": published_day, "exploited_day": exploited_day}


def exp(deployment_id, advisory_id, package, version, opened_day=0, fix_by=30,
        exploited=False, weight=75):
    return {"deployment_id": deployment_id, "advisory_id": advisory_id,
            "package": package, "version": version, "opened_day": opened_day,
            "fix_by": fix_by, "exploited": exploited, "weight": weight}


class PlanningTests(unittest.TestCase):
    def test_interface_example(self):
        snapshot = make_snapshot(
            day=7, slots=2,
            deployments=[dep("d1", [0, 3], {"libz": "1.0.0"})],
            releases={"libz": ["1.0.0", "1.1.0", "1.2.0"]},
            advisories=[adv("A1", "libz",
                            [{"introduced": "1.0.0", "fixed": "1.2.0"}])],
            open_exposures=[exp("d1", "A1", "libz", "1.0.0", weight=75)])
        want = [{"deployment_id": "d1", "package": "libz", "version": "1.2.0"}]
        self.assertEqual(planning.plan_starting(snapshot), want)
        self.assertEqual(planning.plan_day(snapshot), want)

    def test_starting_ranks_by_weight_then_ids(self):
        snapshot = make_snapshot(
            day=7, slots=1,
            deployments=[dep("d2", [0], {"libz": "1.0.0"}, criticality=3),
                         dep("d1", [0], {"libz": "1.0.0"}, criticality=3)],
            releases={"libz": ["1.0.0", "1.2.0"]},
            advisories=[adv("A1", "libz",
                            [{"introduced": "1.0.0", "fixed": "1.2.0"}])],
            open_exposures=[
                exp("d2", "A1", "libz", "1.0.0", weight=75),
                exp("d1", "A1", "libz", "1.0.0", weight=75)])
        got = planning.plan_starting(snapshot)
        self.assertEqual(got, [{"deployment_id": "d1", "package": "libz",
                                "version": "1.2.0"}])
        snapshot["deployments"][0]["criticality"] = 4
        self.assertEqual(planning.plan_starting(snapshot),
                         [{"deployment_id": "d2", "package": "libz",
                           "version": "1.2.0"}])

    def test_starting_tie_breaks_on_advisory_id(self):
        snapshot = make_snapshot(
            day=7, slots=1,
            deployments=[dep("d1", [0], {"libz": "1.0.0"})],
            releases={"libz": ["1.0.0", "1.2.0"]},
            advisories=[
                adv("A2", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}]),
                adv("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}])],
            open_exposures=[
                exp("d1", "A2", "libz", "1.0.0", weight=75),
                exp("d1", "A1", "libz", "1.0.0", weight=75)])
        self.assertEqual(planning.plan_starting(snapshot), [
            {"deployment_id": "d1", "package": "libz", "version": "1.2.0"}])

    def test_starting_oldest_closing_version_semantic_order(self):
        snapshot = make_snapshot(
            day=7, slots=1,
            deployments=[dep("d1", [0], {"libz": "1.0.0"})],
            releases={"libz": ["1.0.0", "1.2.0", "1.9.0", "1.10.0", "2.0.0"]},
            advisories=[adv("A1", "libz",
                            [{"introduced": "1.0.0", "fixed": "1.2.0"}])],
            open_exposures=[exp("d1", "A1", "libz", "1.0.0")])
        self.assertEqual(planning.plan_starting(snapshot), [
            {"deployment_id": "d1", "package": "libz", "version": "1.2.0"}])
        snapshot["releases"]["libz"] = ["1.0.0", "1.9.0", "1.10.0"]
        snapshot["advisories"][0]["ranges"] = [
            {"introduced": "1.0.0", "fixed": "1.10.0"}]
        snapshot["open_exposures"][0]["version"] = "1.0.0"
        self.assertEqual(planning.plan_starting(snapshot), [
            {"deployment_id": "d1", "package": "libz", "version": "1.10.0"}])

    def test_starting_skips_pair_already_planned_and_outside_window(self):
        snapshot = make_snapshot(
            day=7, slots=5,
            deployments=[dep("d1", [0], {"libz": "1.0.0"}),
                         dep("d2", [1], {"libz": "1.0.0"})],
            releases={"libz": ["1.0.0", "1.2.0"]},
            advisories=[
                adv("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}]),
                adv("A2", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}])],
            open_exposures=[
                exp("d1", "A1", "libz", "1.0.0", weight=100),
                exp("d1", "A2", "libz", "1.0.0", weight=90),
                exp("d2", "A1", "libz", "1.0.0", weight=100)])
        self.assertEqual(planning.plan_starting(snapshot), [
            {"deployment_id": "d1", "package": "libz", "version": "1.2.0"}])

    def test_candidate_closes_multiple_advisories_and_avoids_new(self):
        snapshot = make_snapshot(
            day=7, slots=1,
            deployments=[dep("d1", [0], {"libz": "1.0.0"}, criticality=4)],
            releases={"libz": ["1.0.0", "1.1.0", "1.2.0", "2.0.0"]},
            advisories=[
                adv("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                    severity=80),
                adv("A2", "libz", [{"introduced": "1.2.0", "fixed": "2.0.0"}],
                    severity=90)],
            open_exposures=[exp("d1", "A1", "libz", "1.0.0", weight=320)])
        self.assertEqual(planning.plan_day(snapshot), [
            {"deployment_id": "d1", "package": "libz", "version": "2.0.0"}])

    def test_candidate_net_penalty_can_prefer_no_new_exposure(self):
        snapshot = make_snapshot(
            day=7, slots=1,
            deployments=[dep("d1", [0], {"libz": "1.0.0"}, criticality=1)],
            releases={"libz": ["1.0.0", "1.2.0", "2.0.0", "3.0.0"]},
            advisories=[
                adv("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                    severity=50),
                adv("A2", "libz", [{"introduced": "1.2.0", "fixed": "2.0.0"}],
                    severity=100),
                adv("A3", "libz", [{"introduced": "2.0.0", "fixed": "3.0.0"}],
                    severity=100)],
            open_exposures=[exp("d1", "A1", "libz", "1.0.0", weight=50)])
        # 1.2.0 closes A1 but opens A2; 2.0.0 closes A1 but opens A3; 3.0.0 closes
        # A1 and opens nothing.
        self.assertEqual(planning.plan_day(snapshot), [
            {"deployment_id": "d1", "package": "libz", "version": "3.0.0"}])

    def test_candidate_rule4_includes_all_eligible_pairs(self):
        snapshot = make_snapshot(
            day=7, slots=10,
            deployments=[dep("d1", [0], {"a": "1.0.0", "b": "1.0.0"}),
                         dep("d2", [0], {"a": "1.0.0"})],
            releases={"a": ["1.0.0", "2.0.0"], "b": ["1.0.0", "2.0.0"]},
            advisories=[
                adv("A1", "a", [{"introduced": "1.0.0", "fixed": "2.0.0"}]),
                adv("B1", "b", [{"introduced": "1.0.0", "fixed": "2.0.0"}])],
            open_exposures=[
                exp("d1", "A1", "a", "1.0.0"),
                exp("d1", "B1", "b", "1.0.0"),
                exp("d2", "A1", "a", "1.0.0")])
        got = planning.plan_day(snapshot)
        self.assertEqual(len(got), 3)
        self.assertEqual({(u["deployment_id"], u["package"], u["version"])
                          for u in got},
                         {("d1", "a", "2.0.0"), ("d1", "b", "2.0.0"),
                          ("d2", "a", "2.0.0")})

    def test_candidate_slot_cap_and_no_eligible_exposures(self):
        snapshot = make_snapshot(
            day=7, slots=1,
            deployments=[dep("d1", [0], {"a": "1.0.0"}, criticality=2),
                         dep("d2", [0], {"a": "1.0.0"}, criticality=5)],
            releases={"a": ["1.0.0", "2.0.0"]},
            advisories=[adv("A1", "a",
                            [{"introduced": "1.0.0", "fixed": "2.0.0"}])],
            open_exposures=[exp("d1", "A1", "a", "1.0.0", weight=150),
                            exp("d2", "A1", "a", "1.0.0", weight=375)])
        self.assertEqual(planning.plan_day(snapshot), [
            {"deployment_id": "d2", "package": "a", "version": "2.0.0"}])

        snapshot["releases"]["a"] = ["1.0.0"]
        self.assertEqual(planning.plan_day(snapshot), [])
        snapshot["slots"] = 0
        snapshot["releases"]["a"] = ["1.0.0", "2.0.0"]
        self.assertEqual(planning.plan_day(snapshot), [])

    def test_candidate_does_not_create_exposure_for_unexploited_advisory(self):
        snapshot = make_snapshot(
            day=7, slots=1,
            deployments=[dep("d1", [0], {"a": "1.0.0"}, criticality=5)],
            releases={"a": ["1.0.0", "2.0.0"]},
            advisories=[
                adv("A1", "a", [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                    severity=10),
                adv("A2", "a", [{"introduced": "1.5.0", "fixed": "3.0.0"}],
                    severity=100, exploited_day=5)],
            open_exposures=[exp("d1", "A1", "a", "1.0.0", weight=50)])
        # 2.0.0 closes A1 and lies inside A2 (exploited), so net is negative; rule 4
        # still requires it because it closes an open exposure.
        self.assertEqual(planning.plan_day(snapshot), [
            {"deployment_id": "d1", "package": "a", "version": "2.0.0"}])

    def test_candidate_skips_non_exposed_packages_and_deterministic_ties(self):
        snapshot = make_snapshot(
            day=7, slots=5,
            deployments=[dep("d1", [0], {"a": "1.0.0", "b": "1.0.0"})],
            releases={"a": ["1.0.0", "2.0.0"], "b": ["1.0.0", "2.0.0"]},
            advisories=[adv("A1", "a",
                            [{"introduced": "1.0.0", "fixed": "2.0.0"}])],
            open_exposures=[exp("d1", "A1", "a", "1.0.0")])
        self.assertEqual(planning.plan_day(snapshot), [
            {"deployment_id": "d1", "package": "a", "version": "2.0.0"}])

        snapshot["open_exposures"] = [
            exp("d1", "A1", "a", "1.0.0", weight=300)]
        snapshot["deployments"] = [
            dep("d1", [0], {"a": "1.0.0", "b": "1.0.0"}),
            dep("d2", [0], {"a": "1.0.0"})]
        snapshot["releases"]["b"] = ["1.0.0"]
        snapshot["advisories"] = [
            adv("A1", "a", [{"introduced": "1.0.0", "fixed": "2.0.0"}])]
        snapshot["open_exposures"] = [
            exp("d2", "A1", "a", "1.0.0", weight=300),
            exp("d1", "A1", "a", "1.0.0", weight=300)]
        self.assertEqual(planning.plan_day(snapshot), [
            {"deployment_id": "d1", "package": "a", "version": "2.0.0"},
            {"deployment_id": "d2", "package": "a", "version": "2.0.0"}])


if __name__ == "__main__":
    unittest.main()
