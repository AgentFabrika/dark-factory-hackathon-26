import copy
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from exposure.planner import build_plan  # noqa: E402


def vkey(text):
    return tuple(int(part) for part in text.split("."))


def inside(version, ranges):
    at = vkey(version)
    for one in ranges:
        introduced = one["introduced"]
        fixed = one["fixed"]
        if (introduced is None or at >= vkey(introduced)) and \
                (fixed is None or at < vkey(fixed)):
            return True
    return False


def duration(severity):
    return 7 if severity >= 90 else 30 if severity >= 70 else 90 if severity >= 40 else 180


def make_state(*, day=0, slots=1, deployments=None, releases=None,
               advisories=None, exposures=None):
    return {
        "day": day,
        "slots": slots,
        "deployments": deployments or {},
        "releases": releases or {},
        "advisories": advisories or {},
        "exposures": exposures or [],
    }


def advisory(aid, package, ranges, severity=80, exploited_day=None):
    return {
        "advisory_id": aid,
        "package": package,
        "ranges": ranges,
        "severity": severity,
        "likelihood": 0,
        "published_day": 0,
        "exploited_day": exploited_day,
    }


def exposure(deployment_id, aid, package, version, fix_by, opened_day=0):
    return {
        "deployment_id": deployment_id,
        "advisory_id": aid,
        "package": package,
        "version": version,
        "opened_day": opened_day,
        "fix_by": fix_by,
        "exploited": False,
    }


def validate_rules(state, plan):
    assert isinstance(plan, list)
    slots = state["slots"]
    day = state["day"]
    deployments = state["deployments"]
    advisories = state["advisories"]
    releases = state["releases"]
    exposures = state["exposures"]
    assert len(plan) <= slots
    done = set()
    for upgrade in plan:
        assert set(upgrade) == {"deployment_id", "package", "version"}
        deployment_id = upgrade["deployment_id"]
        package = upgrade["package"]
        version = upgrade["version"]
        deployment = deployments[deployment_id]
        assert day % 7 in deployment["windows"]
        running = deployment["packages"][package]
        assert version in releases[package]
        assert vkey(version) > vkey(running)
        pair = (deployment_id, package)
        assert pair not in done
        done.add(pair)
    if len(plan) < slots:
        for item in exposures:
            deployment_id = item["deployment_id"]
            package = item["package"]
            deployment = deployments[deployment_id]
            if day % 7 not in deployment["windows"]:
                continue
            if (deployment_id, package) in done:
                continue
            running = deployment["packages"].get(package)
            if running is None:
                continue
            adv = advisories[item["advisory_id"]]
            for version in releases.get(package, []):
                if vkey(version) > vkey(running) and not inside(version, adv["ranges"]):
                    raise AssertionError(
                        f"rule 4 violated: {(deployment_id, package)} could close via {version}")


class PlannerTests(unittest.TestCase):
    def test_spec_example(self):
        state = make_state(
            day=7, slots=1,
            deployments={"d1": {"criticality": 3, "windows": [0],
                                "packages": {"libz": "1.0.0"}}},
            releases={"libz": ["1.0.0", "1.2.0"]},
            advisories={"A1": advisory(
                "A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                severity=75)},
            exposures=[exposure("d1", "A1", "libz", "1.0.0", 30)],
        )
        self.assertEqual(build_plan(state),
                         [{"deployment_id": "d1", "package": "libz",
                           "version": "1.2.0"}])

    def test_slots_zero(self):
        state = make_state(
            day=0, slots=0,
            deployments={"d1": {"criticality": 3, "windows": [0],
                                "packages": {"libz": "1.0.0"}}},
            releases={"libz": ["1.0.0", "1.2.0"]},
            advisories={"A1": advisory(
                "A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}])},
            exposures=[exposure("d1", "A1", "libz", "1.0.0", 30)],
        )
        self.assertEqual(build_plan(state), [])

    def test_version_order_and_target(self):
        state = make_state(
            day=0, slots=1,
            deployments={"d1": {"criticality": 2, "windows": [0],
                                "packages": {"libz": "1.9.0"}}},
            releases={"libz": ["1.10.0", "1.9.0"]},
            advisories={"A1": advisory(
                "A1", "libz", [{"introduced": "1.9.0", "fixed": "1.10.0"}])},
            exposures=[exposure("d1", "A1", "libz", "1.9.0", 30)],
        )
        self.assertEqual(build_plan(state)[0]["version"], "1.10.0")

    def test_target_version_closes_all_exposures_for_pair(self):
        state = make_state(
            day=0, slots=1,
            deployments={"d1": {"criticality": 3, "windows": [0],
                                "packages": {"libz": "1.0.0"}}},
            releases={"libz": ["1.3.0", "1.0.0", "1.2.0", "1.1.0"]},
            advisories={
                "A1": advisory("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                               severity=80),
                "A2": advisory("A2", "libz", [{"introduced": "1.0.0", "fixed": "1.3.0"}],
                               severity=60),
            },
            exposures=[exposure("d1", "A1", "libz", "1.0.0", 30),
                       exposure("d1", "A2", "libz", "1.0.0", 90)],
        )
        self.assertEqual(build_plan(state)[0]["version"], "1.3.0")

    def test_target_version_avoids_opening_new_exposure(self):
        state = make_state(
            day=0, slots=1,
            deployments={"d1": {"criticality": 3, "windows": [0],
                                "packages": {"libz": "1.0.0"}}},
            releases={"libz": ["1.0.0", "1.2.0", "1.3.0"]},
            advisories={
                "A1": advisory("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                               severity=80),
                "A2": advisory("A2", "libz", [{"introduced": "1.2.0", "fixed": "1.3.0"}],
                               severity=100),
            },
            exposures=[exposure("d1", "A1", "libz", "1.0.0", 30)],
        )
        self.assertEqual(build_plan(state)[0]["version"], "1.3.0")

    def test_pair_total_weight_beats_single_exposure(self):
        state = make_state(
            day=0, slots=1,
            deployments={
                "d1": {"criticality": 1, "windows": [0],
                       "packages": {"p1": "1.0.0"}},
                "d2": {"criticality": 1, "windows": [0],
                       "packages": {"p2": "1.0.0"}},
            },
            releases={"p1": ["1.0.0", "1.1.0"], "p2": ["1.0.0", "1.1.0"]},
            advisories={
                "A1": advisory("A1", "p1", [{"introduced": "1.0.0", "fixed": "1.1.0"}],
                               severity=80),
                "A2": advisory("A2", "p2", [{"introduced": "1.0.0", "fixed": "1.1.0"}],
                               severity=80),
                "A3": advisory("A3", "p2", [{"introduced": "1.0.0", "fixed": "1.1.0"}],
                               severity=80),
            },
            exposures=[exposure("d1", "A1", "p1", "1.0.0", 30),
                       exposure("d2", "A2", "p2", "1.0.0", 30),
                       exposure("d2", "A3", "p2", "1.0.0", 30)],
        )
        plan = build_plan(state)
        self.assertEqual(plan, [{"deployment_id": "d2", "package": "p2",
                                 "version": "1.1.0"}])

    def test_sparse_window_gets_urgency(self):
        state = make_state(
            day=0, slots=1,
            deployments={
                "d1": {"criticality": 1, "windows": [0, 1, 2, 3, 4, 5, 6],
                       "packages": {"p1": "1.0.0"}},
                "d2": {"criticality": 1, "windows": [0],
                       "packages": {"p2": "1.0.0"}},
            },
            releases={"p1": ["1.0.0", "1.1.0"], "p2": ["1.0.0", "1.1.0"]},
            advisories={
                "A1": advisory("A1", "p1", [{"introduced": "1.0.0", "fixed": "1.1.0"}]),
                "A2": advisory("A2", "p2", [{"introduced": "1.0.0", "fixed": "1.1.0"}]),
            },
            exposures=[exposure("d1", "A1", "p1", "1.0.0", 30),
                       exposure("d2", "A2", "p2", "1.0.0", 30)],
        )
        plan = build_plan(state)
        self.assertEqual(plan, [{"deployment_id": "d2", "package": "p2",
                                 "version": "1.1.0"}])

    def test_rule4_fills_all_closable_pairs_and_ignores_others(self):
        state = make_state(
            day=0, slots=5,
            deployments={
                "d1": {"criticality": 2, "windows": [0],
                       "packages": {"p1": "1.0.0", "p2": "1.0.0", "p3": "1.0.0",
                                    "p4": "1.0.0"}},
                "d2": {"criticality": 2, "windows": [1],
                       "packages": {"p5": "1.0.0"}},
            },
            releases={
                "p1": ["1.0.0", "1.1.0"], "p2": ["1.0.0", "1.1.0"],
                "p3": ["1.0.0", "1.1.0"], "p4": ["1.0.0", "1.1.0"],
                "p5": ["1.0.0", "1.1.0"],
            },
            advisories={
                "A1": advisory("A1", "p1", [{"introduced": "1.0.0", "fixed": "1.1.0"}]),
                "A2": advisory("A2", "p2", [{"introduced": "1.0.0", "fixed": "1.1.0"}]),
                "A3": advisory("A3", "p3", [{"introduced": "1.0.0", "fixed": None}]),
                "A5": advisory("A5", "p5", [{"introduced": "1.0.0", "fixed": "1.1.0"}]),
            },
            exposures=[exposure("d1", "A1", "p1", "1.0.0", 30),
                       exposure("d1", "A2", "p2", "1.0.0", 30),
                       exposure("d1", "A3", "p3", "1.0.0", 30),
                       exposure("d2", "A5", "p5", "1.0.0", 30)],
        )
        plan = build_plan(state)
        self.assertEqual({(u["deployment_id"], u["package"]) for u in plan},
                         {("d1", "p1"), ("d1", "p2")})
        validate_rules(state, plan)

    def test_at_most_one_upgrade_per_pair(self):
        state = make_state(
            day=0, slots=5,
            deployments={"d1": {"criticality": 2, "windows": [0],
                                "packages": {"p1": "1.0.0"}}},
            releases={"p1": ["1.0.0", "1.1.0"]},
            advisories={
                "A1": advisory("A1", "p1", [{"introduced": "1.0.0", "fixed": "1.1.0"}]),
                "A2": advisory("A2", "p1", [{"introduced": "1.0.0", "fixed": "1.1.0"}]),
            },
            exposures=[exposure("d1", "A1", "p1", "1.0.0", 30),
                       exposure("d1", "A2", "p1", "1.0.0", 30)],
        )
        plan = build_plan(state)
        self.assertEqual(len(plan), 1)
        validate_rules(state, plan)

    def test_deterministic_sorted_output_and_no_mutation(self):
        state = make_state(
            day=0, slots=3,
            deployments={
                "d2": {"criticality": 1, "windows": [0],
                       "packages": {"p2": "1.0.0"}},
                "d1": {"criticality": 1, "windows": [0],
                       "packages": {"p1": "1.0.0"}},
            },
            releases={"p1": ["1.0.0", "1.1.0"], "p2": ["1.0.0", "1.1.0"]},
            advisories={
                "A1": advisory("A1", "p1", [{"introduced": "1.0.0", "fixed": "1.1.0"}]),
                "A2": advisory("A2", "p2", [{"introduced": "1.0.0", "fixed": "1.1.0"}]),
            },
            exposures=[exposure("d2", "A2", "p2", "1.0.0", 30),
                       exposure("d1", "A1", "p1", "1.0.0", 30)],
        )
        original = copy.deepcopy(state)
        first = build_plan(state)
        second = build_plan(state)
        self.assertEqual(first, second)
        self.assertEqual(state, original)
        self.assertEqual([(u["deployment_id"], u["package"]) for u in first],
                         [("d1", "p1"), ("d2", "p2")])

    def test_random_states_satisfy_rules(self):
        rng = random.Random(20261215)
        for _ in range(200):
            state = random_state(rng)
            original = copy.deepcopy(state)
            plan = build_plan(state)
            validate_rules(state, plan)
            self.assertEqual(state, original)


def random_state(rng):
    day = rng.randint(0, 20)
    packages = [f"p{i}" for i in range(rng.randint(1, 5))]
    releases = {}
    for package in packages:
        versions = set()
        for _ in range(rng.randint(1, 6)):
            versions.add(f"{rng.randint(1, 5)}.{rng.randint(0, 3)}.{rng.randint(0, 3)}")
        values = sorted(versions, key=vkey)
        releases[package] = values

    advisories = {}
    advisories_by_package = {}
    for index in range(rng.randint(1, 8)):
        aid = f"A{index}"
        package = rng.choice(packages)
        ranges = []
        for _ in range(rng.randint(1, 3)):
            introduced = (f"{rng.randint(1, 5)}.{rng.randint(0, 3)}.{rng.randint(0, 3)}"
                          if rng.random() < 0.85 else None)
            fixed = (f"{rng.randint(1, 5)}.{rng.randint(0, 3)}.{rng.randint(0, 3)}"
                     if rng.random() < 0.7 else None)
            if introduced is not None and fixed is not None and vkey(fixed) <= vkey(introduced):
                fixed = None
            ranges.append({"introduced": introduced, "fixed": fixed})
        severity = rng.randint(0, 100)
        exploited_day = rng.choice([None, None, rng.randint(0, day)])
        adv = advisory(aid, package, ranges, severity=severity,
                       exploited_day=exploited_day)
        advisories[aid] = adv
        advisories_by_package.setdefault(package, []).append(adv)

    deployments = {}
    exposures = []
    for index in range(rng.randint(1, 6)):
        deployment_id = f"d{index}"
        windows = sorted(rng.sample(range(7), rng.randint(1, 7)))
        running = {}
        for package in packages:
            if rng.random() < 0.7:
                version = rng.choice(releases[package])
                running[package] = version
                for adv in advisories_by_package.get(package, []):
                    if inside(version, adv["ranges"]):
                        opened_day = rng.randint(0, day)
                        fix_by = opened_day + duration(adv["severity"])
                        exposures.append(exposure(
                            deployment_id, adv["advisory_id"], package, version,
                            fix_by, opened_day=opened_day))
        deployments[deployment_id] = {
            "criticality": rng.randint(1, 5),
            "windows": windows,
            "packages": running,
        }
    slots = rng.randint(0, 8)
    return make_state(day=day, slots=slots, deployments=deployments,
                      releases=releases, advisories=advisories, exposures=exposures)


if __name__ == "__main__":
    unittest.main()
