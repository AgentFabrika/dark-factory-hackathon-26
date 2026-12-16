"""Unit tests for the stage-1 planning policy (spec sections 1, 10, 14)."""
from __future__ import annotations

import copy
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from exposure import planner  # noqa: E402


def deployment(dep_id, packages, criticality=3, windows=None):
    return {"deployment_id": dep_id, "team_id": "t1", "criticality": criticality,
            "windows": [0, 1, 2, 3, 4, 5, 6] if windows is None else list(windows),
            "packages": dict(packages)}


def advisory(adv_id, package, ranges, severity=50, likelihood=100,
             published_day=0, exploited_day=None):
    return {"advisory_id": adv_id, "package": package,
            "ranges": ranges, "severity": severity, "likelihood": likelihood,
            "published_day": published_day, "exploited_day": exploited_day}


def exposure(dep_id, adv_id, package, version, opened_day=0, fix_by=None, severity=50):
    if fix_by is None:
        fix_by = opened_day + (7 if severity >= 90 else 30 if severity >= 70 else
                               90 if severity >= 40 else 180)
    return {"deployment_id": dep_id, "advisory_id": adv_id, "package": package,
            "version": version, "opened_day": opened_day, "fix_by": fix_by}


def snapshot(day=0, slots=1, deployments=(), advisories=(), releases=None,
             exposures=()):
    return {"day": day, "slots": slots, "deployments": list(deployments),
            "advisories": list(advisories), "releases": releases or {},
            "exposures": list(exposures)}


class PlannerTests(unittest.TestCase):
    def test_no_slots_returns_empty(self):
        snap = snapshot(day=0, slots=0,
                        deployments=[deployment("d1", {"libz": "1.0.0"})],
                        advisories=[advisory("A1", "libz",
                                             [{"introduced": "1.0.0", "fixed": "1.2.0"}])],
                        releases={"libz": ["1.0.0", "1.2.0"]},
                        exposures=[exposure("d1", "A1", "libz", "1.0.0")])
        self.assertEqual(planner.make_plan(snap), [])

    def test_basic_exposure_picks_newest_release(self):
        snap = snapshot(day=0, slots=1,
                        deployments=[deployment("d1", {"libz": "1.0.0"})],
                        advisories=[advisory(
                            "A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}])],
                        releases={"libz": ["1.0.0", "1.2.0", "1.10.0"]},
                        exposures=[exposure("d1", "A1", "libz", "1.0.0")])
        self.assertEqual(planner.make_plan(snap), [
            {"deployment_id": "d1", "package": "libz", "version": "1.10.0"}])

    def test_aggregates_multiple_advisories_on_same_package(self):
        snap = snapshot(
            day=0, slots=1,
            deployments=[deployment("d1", {"libz": "1.0.0"})],
            advisories=[
                advisory("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}], 50),
                advisory("A2", "libz", [{"introduced": "1.0.0", "fixed": "1.5.0"}], 50),
            ],
            releases={"libz": ["1.0.0", "1.2.0", "1.5.0", "1.6.0"]},
            exposures=[exposure("d1", "A1", "libz", "1.0.0", severity=50),
                       exposure("d1", "A2", "libz", "1.0.0", severity=50)])
        self.assertEqual(planner.make_plan(snap), [
            {"deployment_id": "d1", "package": "libz", "version": "1.6.0"}])

    def test_picks_version_maximizing_closed_weight_not_always_newest(self):
        ranges = [{"introduced": "1.0.0", "fixed": "1.5.0"},
                  {"introduced": "2.0.0", "fixed": None}]
        snap = snapshot(
            day=0, slots=1,
            deployments=[deployment("d1", {"libz": "1.0.0"})],
            advisories=[advisory("A1", "libz", ranges, 50)],
            releases={"libz": ["1.0.0", "1.5.0", "3.0.0"]},
            exposures=[exposure("d1", "A1", "libz", "1.0.0", severity=50)])
        # 3.0.0 is inside the second range; 1.5.0 closes the exposure.
        self.assertEqual(planner.make_plan(snap), [
            {"deployment_id": "d1", "package": "libz", "version": "1.5.0"}])

    def test_ranking_uses_total_pair_weight_and_multipliers(self):
        snap = snapshot(
            day=10, slots=1,
            deployments=[deployment("d1", {"libz": "1.0.0"}, criticality=3),
                         deployment("d2", {"libz": "1.0.0"}, criticality=5)],
            advisories=[
                advisory("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}], 100),
                advisory("A2", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}], 50),
            ],
            releases={"libz": ["1.0.0", "1.2.0"]},
            exposures=[
                exposure("d1", "A1", "libz", "1.0.0"),
                exposure("d1", "A2", "libz", "1.0.0"),
                exposure("d2", "A1", "libz", "1.0.0"),
            ])
        # d1 closes weight 3*150=450; d2 closes 5*100=500, so d2 wins one slot.
        got = planner.make_plan(snap)
        self.assertEqual([u["deployment_id"] for u in got], ["d2"])
        snap["slots"] = 2
        got = planner.make_plan(snap)
        self.assertEqual([u["deployment_id"] for u in got], ["d2", "d1"])

    def test_exploited_and_overdue_multipliers(self):
        snap = snapshot(
            day=10, slots=1,
            deployments=[deployment("d1", {"libz": "1.0.0", "libq": "1.0.0"},
                                    criticality=1),
                         deployment("d2", {"libz": "1.0.0"}, criticality=1)],
            advisories=[
                advisory("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                         severity=100, exploited_day=10),
                advisory("A2", "libq", [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                         severity=100),
            ],
            releases={"libz": ["1.0.0", "1.2.0"], "libq": ["1.0.0", "1.2.0"]},
            exposures=[
                exposure("d1", "A1", "libz", "1.0.0", opened_day=0, fix_by=10),
                exposure("d1", "A2", "libq", "1.0.0", opened_day=0, fix_by=120),
            ])
        # A1 weight = 1*100*10=1000 (day == fix_by, not overdue); A2=100.
        self.assertEqual(planner.make_plan(snap)[0]["package"], "libz")

    def test_zero_severity_exposure_still_closed_for_rule_four(self):
        snap = snapshot(
            day=0, slots=1,
            deployments=[deployment("d1", {"libz": "1.0.0"})],
            advisories=[advisory("A1", "libz",
                                 [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                                 severity=0)],
            releases={"libz": ["1.0.0", "1.2.0"]},
            exposures=[exposure("d1", "A1", "libz", "1.0.0", severity=0)])
        self.assertEqual(planner.make_plan(snap), [
            {"deployment_id": "d1", "package": "libz", "version": "1.2.0"}])

    def test_skips_deployment_outside_window(self):
        snap = snapshot(
            day=2, slots=1,
            deployments=[deployment("d1", {"libz": "1.0.0"}, windows=[0])],
            advisories=[advisory("A1", "libz",
                                 [{"introduced": "1.0.0", "fixed": "1.2.0"}])],
            releases={"libz": ["1.0.0", "1.2.0"]},
            exposures=[exposure("d1", "A1", "libz", "1.0.0")])
        self.assertEqual(planner.make_plan(snap), [])

    def test_at_most_one_upgrade_per_deployment_package(self):
        snap = snapshot(
            day=0, slots=5,
            deployments=[deployment("d1", {"libz": "1.0.0"})],
            advisories=[
                advisory("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}]),
                advisory("A2", "libz", [{"introduced": "1.0.0", "fixed": "1.5.0"}]),
            ],
            releases={"libz": ["1.0.0", "1.2.0", "1.5.0"]},
            exposures=[exposure("d1", "A1", "libz", "1.0.0"),
                       exposure("d1", "A2", "libz", "1.0.0")])
        self.assertEqual(planner.make_plan(snap), [
            {"deployment_id": "d1", "package": "libz", "version": "1.5.0"}])

    def test_deterministic_tie_break_uses_ids(self):
        snap = snapshot(
            day=0, slots=1,
            deployments=[deployment("d2", {"libz": "1.0.0"}),
                         deployment("d1", {"libz": "1.0.0"})],
            advisories=[advisory("A1", "libz",
                                 [{"introduced": "1.0.0", "fixed": "1.2.0"}])],
            releases={"libz": ["1.0.0", "1.2.0"]},
            exposures=[exposure("d2", "A1", "libz", "1.0.0"),
                       exposure("d1", "A1", "libz", "1.0.0")])
        self.assertEqual([u["deployment_id"] for u in planner.make_plan(snap)], ["d1"])

    def test_derives_exposures_when_snapshot_omits_them(self):
        snap = snapshot(
            day=0, slots=1,
            deployments=[deployment("d1", {"libz": "1.0.0"})],
            advisories=[advisory("A1", "libz",
                                 [{"introduced": "1.0.0", "fixed": "1.2.0"}])],
            releases={"libz": ["1.0.0", "1.2.0"]})
        snap.pop("exposures")
        self.assertEqual(planner.make_plan(snap), [
            {"deployment_id": "d1", "package": "libz", "version": "1.2.0"}])

    def test_does_not_mutate_snapshot(self):
        snap = snapshot(
            day=1, slots=2,
            deployments=[deployment("d1", {"libz": "1.0.0"})],
            advisories=[advisory("A1", "libz",
                                 [{"introduced": "1.0.0", "fixed": "1.2.0"}])],
            releases={"libz": ["1.0.0", "1.2.0"]},
            exposures=[exposure("d1", "A1", "libz", "1.0.0")])
        before = copy.deepcopy(snap)
        planner.make_plan(snap)
        self.assertEqual(snap, before)


    def test_max_volume_exposure_set_plans_within_budget(self):
        import time
        packages = [f"p{p:03d}" for p in range(100)]
        releases = {pkg: [f"1.{j}.0" for j in range(30)] for pkg in packages}
        deployments = []
        advisories = []
        exposures = []
        for d in range(300):
            dep_id = f"d{d:03d}"
            deployments.append(deployment(dep_id, {"p000": "1.0.0"},
                                          criticality=1 + d % 5))
            for a in range(600):
                adv_id = f"A{a:04d}"
                if d == 0:
                    advisories.append(advisory(
                        adv_id, "p000", [{"introduced": "1.0.0", "fixed": "1.29.0"}],
                        severity=75))
                exposures.append({"deployment_id": dep_id, "advisory_id": adv_id,
                                  "package": "p000", "version": "1.0.0",
                                  "opened_day": 0, "fix_by": 30})
        snap = snapshot(day=0, slots=1000, deployments=deployments,
                        advisories=advisories, releases=releases, exposures=exposures)
        started = time.perf_counter()
        got = planner.make_plan(snap)
        elapsed = time.perf_counter() - started
        self.assertEqual(len(got), 300)
        self.assertTrue(all(u["package"] == "p000" and u["version"] == "1.29.0"
                            for u in got))
        self.assertLess(elapsed, 1.0)

if __name__ == "__main__":
    unittest.main()
