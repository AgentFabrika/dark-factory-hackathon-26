"""Boundary tests for the Stage 4 candidate planner (stage-4/exposure/planner.py).

Run from the repository root:

    PYTHONPATH=stage-4 python3 -m unittest stage-4/tests/test_planner.py -v
"""
import copy
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from exposure.planner import fix_window, plan  # noqa: E402
from exposure.versions import in_ranges, parse_version  # noqa: E402

ALL_DAYS = list(range(7))


def R(introduced, fixed):
    return {"introduced": introduced, "fixed": fixed}


def rel(version, yanked=False, requires=None):
    return {"version": version, "yanked": yanked,
            "requires": list(requires or ())}


def adv(ecosystem, package, ranges, severity=60, exploited=None, day=0):
    return {
        "ecosystem": ecosystem,
        "package": package,
        "ranges": ranges,
        "severity": severity,
        "likelihood": 0,
        "published_day": day,
        "exploited_day": exploited,
    }


def exp(deployment_id, advisory_id, ecosystem, package, version,
        opened=0, fix_by=100):
    return {
        "deployment_id": deployment_id,
        "advisory_id": advisory_id,
        "ecosystem": ecosystem,
        "package": package,
        "version": version,
        "via": [],
        "opened_day": opened,
        "fix_by": fix_by,
        "accepted": False,
        "accepted_until": None,
    }


def dep(criticality=3, windows=None, frozen=False, freezes=None, team="t1"):
    return {
        "team_id": team,
        "criticality": criticality,
        "windows": list(ALL_DAYS if windows is None else windows),
        "frozen": frozen,
        "freezes": list(freezes or ()),
    }


def make_snapshot(day=0, slots=1, deployments=None, running=None,
                  releases=None, advisories=None, exposures=None):
    return {
        "day": day,
        "slots": slots,
        "deployments": deployments or {},
        "running": running or {},
        "releases": releases or {},
        "advisories": advisories or {},
        "exposures": exposures or [],
    }


def one_package(ecosystem, current, release_versions, ranges, severity=60,
                day=0, slots=1, criticality=3, windows=None, frozen=False,
                freezes=None, exploited=None, fix_by=100):
    deployment_id = "d1"
    package = "libz"
    advisories = {"A1": adv(ecosystem, package, ranges, severity,
                            exploited, day)}
    exposures = [exp(deployment_id, "A1", ecosystem, package, current,
                     day, fix_by)]
    records = []
    for item in release_versions:
        if isinstance(item, str):
            records.append(rel(item))
        elif isinstance(item, dict):
            records.append(item)
        else:
            records.append(rel(*item))
    return make_snapshot(
        day=day, slots=slots,
        deployments={deployment_id: dep(criticality, windows, frozen,
                                        freezes)},
        running={deployment_id: {ecosystem: {package: current}}},
        releases={ecosystem: {package: records}},
        advisories=advisories,
        exposures=exposures,
    )


def count_slots(upgrades):
    plain = 0
    shared = set()
    for upgrade in upgrades:
        ecosystem = upgrade["ecosystem"]
        if ecosystem == "plain":
            plain += 1
        else:
            shared.add((ecosystem, upgrade["package"],
                        parse_version(upgrade["version"], ecosystem)))
    return plain + len(shared)


def check_plan(testcase, snapshot, upgrades):
    """Check output shape, rules 3 and 4 for a snapshot."""
    testcase.assertIsInstance(upgrades, list)
    day = snapshot["day"]
    slots = snapshot["slots"]
    done = set()
    for upgrade in upgrades:
        testcase.assertEqual(
            set(upgrade), {"deployment_id", "ecosystem", "package",
                           "version"})
        for value in upgrade.values():
            testcase.assertIsInstance(value, str)
        deployment_id = upgrade["deployment_id"]
        ecosystem = upgrade["ecosystem"]
        package = upgrade["package"]
        version = upgrade["version"]
        deployment = snapshot["deployments"].get(deployment_id)
        testcase.assertIsNotNone(deployment)
        testcase.assertIn(day % 7, deployment["windows"])
        testcase.assertFalse(deployment.get("frozen"))
        current = snapshot["running"].get(deployment_id, {}) \
            .get(ecosystem, {}).get(package)
        testcase.assertIsNotNone(current)
        testcase.assertGreater(
            parse_version(version, ecosystem),
            parse_version(current, ecosystem))
        records = snapshot["releases"].get(ecosystem, {}).get(package, [])
        matched = [r for r in records
                   if parse_version(r["version"], ecosystem) ==
                   parse_version(version, ecosystem)]
        testcase.assertTrue(matched, (version, records))
        testcase.assertFalse(matched[0].get("yanked"))
        testcase.assertEqual(matched[0]["version"], version)
        pair = (deployment_id, ecosystem, package)
        testcase.assertNotIn(pair, done)
        done.add(pair)

    used = count_slots(upgrades)
    testcase.assertLessEqual(used, slots)
    if used < slots:
        open_pairs = {}
        for exposure in snapshot["exposures"]:
            if exposure.get("accepted"):
                continue
            pair = (exposure["deployment_id"], exposure["ecosystem"],
                    exposure["package"])
            open_pairs.setdefault(pair, []).append(exposure)
        for pair, exposures in open_pairs.items():
            if pair in done:
                continue
            deployment_id, ecosystem, package = pair
            deployment = snapshot["deployments"].get(deployment_id)
            if deployment is None or deployment.get("frozen"):
                continue
            if day % 7 not in deployment["windows"]:
                continue
            current = snapshot["running"].get(deployment_id, {}) \
                .get(ecosystem, {}).get(package)
            if current is None:
                continue
            for exposure in exposures:
                advisory = snapshot["advisories"].get(
                    exposure["advisory_id"])
                if advisory is None:
                    continue
                for record in snapshot["releases"].get(
                        ecosystem, {}).get(package, []):
                    if record.get("yanked"):
                        continue
                    if parse_version(record["version"], ecosystem) <= \
                            parse_version(current, ecosystem):
                        continue
                    if not in_ranges(record["version"],
                                     advisory["ranges"], ecosystem):
                        testcase.fail(
                            "rule 4: %s/%s %s could close %s" % (
                                deployment_id, package, current,
                                exposure["advisory_id"]))
    return used


class VersionOrderTests(unittest.TestCase):
    def test_plain_numeric_order(self):
        snap = one_package("plain", "1.9.0", ["1.9.0", "1.10.0"],
                           [R("1.9.0", "1.10.0")])
        self.assertEqual(plan(snap), [{
            "deployment_id": "d1", "ecosystem": "plain",
            "package": "libz", "version": "1.10.0"}])

    def test_wren_numeric_prerelease_identifiers(self):
        snap = one_package("wren", "1.0.0-2", ["1.0.0-2", "1.0.0-10"],
                           [R("1.0.0-1", "1.0.0-10")])
        self.assertEqual(plan(snap)[0]["version"], "1.0.0-10")

    def test_wren_numeric_identifier_newer_than_alphanumeric(self):
        snap = one_package("wren", "1.0.0-a", ["1.0.0-a", "1.0.0-1"],
                           [R("1.0.0-a", "1.0.0-1")])
        self.assertEqual(plan(snap)[0]["version"], "1.0.0-1")

    def test_wren_alphanumeric_identifiers_compare_as_strings(self):
        snap = one_package("wren", "1.0.0-alpha.b",
                           ["1.0.0-alpha.a", "1.0.0-alpha.b",
                            "1.0.0-alpha.c"],
                           [R("1.0.0-alpha.b", "1.0.0-alpha.c")])
        self.assertEqual(plan(snap)[0]["version"], "1.0.0-alpha.c")

    def test_wren_build_metadata_ignored_and_text_preserved(self):
        snap = one_package("wren", "1.0.0-rc.2+b.1",
                           ["1.0.0-rc.2+b.1", "1.0.0-rc.3+exp.7"],
                           [R("1.0.0-rc.2", "1.0.0-rc.3")])
        self.assertEqual(plan(snap)[0]["version"], "1.0.0-rc.3+exp.7")
        self.assertEqual(
            parse_version("1.0.0-rc.2+b.1", "wren"),
            parse_version("1.0.0-rc.2+other", "wren"))
        self.assertGreater(
            parse_version("1.0.0+build", "wren"),
            parse_version("1.0.0-rc.9", "wren"))

    def test_heron_release_padding_and_equal_texts(self):
        snap = one_package("heron", "1.2",
                           ["1.2", "1.2.0.0.0", "1.2.0.0.1"],
                           [R("1.2.0", "1.2.0.0.1")])
        self.assertEqual(plan(snap)[0]["version"], "1.2.0.0.1")
        self.assertEqual(parse_version("1.2", "heron"),
                         parse_version("1.2.0.0.0", "heron"))

    def test_heron_epoch_outranks_release(self):
        snap = one_package("heron", "2.0",
                           ["2.0", "2.0.1", "1!0.0"],
                           [R("2.0", "1!0.0")])
        self.assertEqual(plan(snap)[0]["version"], "1!0.0")

    def test_heron_suffix_order(self):
        self.assertLess(parse_version("2.0.dev9", "heron"),
                        parse_version("2.0a0", "heron"))
        self.assertLess(parse_version("2.0a9", "heron"),
                        parse_version("2.0b0", "heron"))
        self.assertLess(parse_version("2.0b9", "heron"),
                        parse_version("2.0rc0", "heron"))
        self.assertLess(parse_version("2.0rc9", "heron"),
                        parse_version("2.0", "heron"))
        self.assertLess(parse_version("2.0", "heron"),
                        parse_version("2.0.post0", "heron"))
        snap = one_package("heron", "2.0b1",
                           ["2.0a1", "2.0b1", "2.0rc1", "2.0",
                            "2.0.post1"],
                           [R("2.0a1", "2.0.post1")])
        self.assertEqual(plan(snap)[0]["version"], "2.0.post1")
        snap = one_package("heron", "2.0.dev2",
                           ["2.0.dev1", "2.0.dev2", "2.0a1"],
                           [R("2.0.dev1", "2.0a1")])
        self.assertEqual(plan(snap)[0]["version"], "2.0a1")

    def test_crane_epoch_revision_and_digit_runs(self):
        snap = one_package("crane", "1.2", ["1.2", "1.2-1"],
                           [R("1.2", "1.2-1")])
        self.assertEqual(plan(snap)[0]["version"], "1.2-1")
        self.assertEqual(parse_version("1.2", "crane"),
                         parse_version("1.2-0", "crane"))
        self.assertEqual(parse_version("1.2-1", "crane"),
                         parse_version("1.2-001", "crane"))

        snap = one_package("crane", "1.2-1",
                           ["1.2-1", "1.2-01", "1.2-2"],
                           [R("1.2-1", "1.2-2")])
        self.assertEqual(plan(snap)[0]["version"], "1.2-2")

        snap = one_package("crane", "1.2",
                           ["1.2", "9.9", "1:0.1"],
                           [R("1.2", "1:0.1")])
        self.assertEqual(plan(snap)[0]["version"], "1:0.1")

        snap = one_package("crane", "1.2",
                           ["1.2", "1.3", "1.9", "1.10"],
                           [R("1.2", "1.10")])
        self.assertEqual(plan(snap)[0]["version"], "1.10")

    def test_crane_tilde_and_nondigit_order(self):
        snap = one_package("crane", "1.0~rc1",
                           ["1.0~rc1", "1.0~rc2", "1.0"],
                           [R("1.0~rc1", "1.0")])
        self.assertEqual(plan(snap)[0]["version"], "1.0")
        self.assertLess(parse_version("1.0~", "crane"),
                        parse_version("1.0", "crane"))
        self.assertLess(parse_version("1.0a", "crane"),
                        parse_version("1.0.", "crane"))
        self.assertLess(parse_version("1.0.", "crane"),
                        parse_version("1.0+", "crane"))
        self.assertLess(parse_version("1.0", "crane"),
                        parse_version("1.0.0", "crane"))


class SlotSharingTests(unittest.TestCase):
    def test_nonplain_same_package_target_shares_one_slot(self):
        snap = make_snapshot(
            slots=1,
            deployments={"d1": dep(2), "d2": dep(5)},
            running={"d1": {"heron": {"libz": "1.0"}},
                     "d2": {"heron": {"libz": "1.0"}}},
            releases={"heron": {"libz": [rel("1.0"), rel("2.0")]}},
            advisories={"A1": adv("heron", "libz",
                                  [R("1.0", "2.0")], severity=60)},
            exposures=[
                exp("d1", "A1", "heron", "libz", "1.0"),
                exp("d2", "A1", "heron", "libz", "1.0"),
            ],
        )
        out = plan(snap)
        self.assertEqual({(u["deployment_id"], u["version"]) for u in out},
                         {("d1", "2.0"), ("d2", "2.0")})
        self.assertEqual(count_slots(out), 1)
        check_plan(self, snap, out)

    def test_plain_same_package_target_takes_one_slot_per_upgrade(self):
        snap = make_snapshot(
            slots=1,
            deployments={"d1": dep(2), "d2": dep(2)},
            running={"d1": {"plain": {"libz": "1.0.0"}},
                     "d2": {"plain": {"libz": "1.0.0"}}},
            releases={"plain": {"libz": [rel("1.0.0"), rel("2.0.0")]}},
            advisories={"A1": adv("plain", "libz",
                                  [R("1.0.0", "2.0.0")])},
            exposures=[
                exp("d1", "A1", "plain", "libz", "1.0.0"),
                exp("d2", "A1", "plain", "libz", "1.0.0"),
            ],
        )
        out = plan(snap)
        self.assertEqual(len(out), 1)
        check_plan(self, snap, out)
        snap["slots"] = 2
        out = plan(snap)
        self.assertEqual(len(out), 2)
        self.assertEqual(count_slots(out), 2)

    def test_ecosystems_never_share_a_slot_for_same_name_and_text(self):
        def build(slots):
            return make_snapshot(
                slots=slots,
                deployments={"d1": dep(1), "d2": dep(5)},
                running={"d1": {"wren": {"libz": "1.0.0"}},
                         "d2": {"crane": {"libz": "1.0"}}},
                releases={
                    "wren": {"libz": [rel("1.0.0"), rel("2.0.0")]},
                    "crane": {"libz": [rel("1.0"), rel("2.0.0")]},
                },
                advisories={
                    "Aw": adv("wren", "libz", [R("1.0.0", "2.0.0")],
                              severity=10),
                    "Ac": adv("crane", "libz", [R("1.0", "2.0.0")],
                              severity=100),
                },
                exposures=[
                    exp("d1", "Aw", "wren", "libz", "1.0.0"),
                    exp("d2", "Ac", "crane", "libz", "1.0"),
                ],
            )
        snap = build(1)
        out = plan(snap)
        self.assertEqual({u["ecosystem"] for u in out}, {"crane"})
        check_plan(self, snap, out)
        snap = build(2)
        out = plan(snap)
        self.assertEqual({u["ecosystem"] for u in out}, {"wren", "crane"})
        self.assertEqual(count_slots(out), 2)
        check_plan(self, snap, out)

    def test_different_targets_on_same_nonplain_package_use_two_slots(self):
        snap = make_snapshot(
            slots=1,
            deployments={"d1": dep(3), "d2": dep(4)},
            running={"d1": {"heron": {"libz": "1.0"}},
                     "d2": {"heron": {"libz": "2.0"}}},
            releases={"heron": {"libz": [rel("1.0"), rel("2.0"),
                                         rel("3.0")]}},
            advisories={
                "A1": adv("heron", "libz", [R("1.0", "2.0")], severity=80),
                "A2": adv("heron", "libz", [R("2.0", "3.0")], severity=50),
                "A3": adv("heron", "libz", [R("3.0", "4.0")],
                          severity=100),
            },
            exposures=[
                exp("d1", "A1", "heron", "libz", "1.0"),
                exp("d2", "A2", "heron", "libz", "2.0"),
            ],
        )
        out = plan(snap)
        self.assertEqual([(u["deployment_id"], u["version"]) for u in out],
                         [("d1", "2.0")])
        self.assertEqual(count_slots(out), 1)
        check_plan(self, snap, out)
        snap["slots"] = 2
        out = plan(snap)
        self.assertEqual({(u["deployment_id"], u["version"]) for u in out},
                         {("d1", "2.0"), ("d2", "3.0")})
        self.assertEqual(count_slots(out), 2)
        check_plan(self, snap, out)

    def test_bundle_sharing_can_beat_two_plain_slots(self):
        snap = make_snapshot(
            slots=2,
            deployments={"pa": dep(1), "pb": dep(1),
                         "ga": dep(1), "gb": dep(1)},
            running={
                "pa": {"plain": {"p": "1.0.0"}},
                "pb": {"plain": {"q": "1.0.0"}},
                "ga": {"heron": {"p": "1.0"}},
                "gb": {"heron": {"p": "1.0"}},
            },
            releases={
                "plain": {
                    "p": [rel("1.0.0"), rel("2.0.0")],
                    "q": [rel("1.0.0"), rel("2.0.0")],
                },
                "heron": {"p": [rel("1.0"), rel("2.0")]},
            },
            advisories={
                "Ap": adv("plain", "p", [R("1.0.0", "2.0.0")],
                          severity=100),
                "Aq": adv("plain", "q", [R("1.0.0", "2.0.0")],
                          severity=100),
                "Ah": adv("heron", "p", [R("1.0", "2.0")], severity=60),
            },
            exposures=[
                exp("pa", "Ap", "plain", "p", "1.0.0"),
                exp("pb", "Aq", "plain", "q", "1.0.0"),
                exp("ga", "Ah", "heron", "p", "1.0"),
                exp("gb", "Ah", "heron", "p", "1.0"),
            ],
        )
        out = plan(snap)
        # heron bundle saves 2*60 = 120 with one slot, plus one plain 100.
        self.assertEqual({(u["deployment_id"], u["ecosystem"])
                          for u in out},
                         {("ga", "heron"), ("gb", "heron"),
                          ("pa", "plain")})
        self.assertEqual(count_slots(out), 2)
        check_plan(self, snap, out)


class YankTests(unittest.TestCase):
    def test_yanked_closer_is_not_used(self):
        snap = one_package("plain", "1.0.0",
                           ["1.0.0", ("2.0.0", True)],
                           [R("1.0.0", "2.0.0")])
        self.assertEqual(plan(snap), [])

    def test_yanked_release_skipped_in_favour_of_later_release(self):
        snap = one_package("heron", "1.0",
                           ["1.0", ("2.0", True), ("2.1", False)],
                           [R("1.0", "2.0")], severity=70)
        out = plan(snap)
        self.assertEqual(out[0]["version"], "2.1")
        check_plan(self, snap, out)

    def test_yanked_running_version_can_still_upgrade(self):
        snap = one_package("heron", "1.0",
                           [("1.0", True), ("2.0", True), ("2.1", False)],
                           [R("1.0", "2.0")])
        out = plan(snap)
        self.assertEqual(out[0]["version"], "2.1")

    def test_candidate_uses_oldest_non_yanked_closer_in_segment(self):
        snap = make_snapshot(
            slots=1,
            deployments={"d1": dep(3), "d3": dep(5)},
            running={"d1": {"heron": {"p": "1.0"}},
                     "d3": {"heron": {"p": "1.0"}}},
            releases={"heron": {"p": [rel("1.0"), rel("2.0"),
                                      rel("2.1")]}},
            advisories={"A": adv("heron", "p", [R("1.0", "2.0")],
                                 severity=80)},
            exposures=[
                exp("d1", "A", "heron", "p", "1.0"),
                exp("d3", "A", "heron", "p", "1.0"),
            ],
        )
        out = plan(snap)
        self.assertEqual({(u["deployment_id"], u["version"]) for u in out},
                         {("d1", "2.0"), ("d3", "2.0")})
        check_plan(self, snap, out)


class FreezeTests(unittest.TestCase):
    def test_frozen_on_plan_day_gets_no_upgrade(self):
        snap = one_package("plain", "1.0.0", ["1.0.0", "2.0.0"],
                           [R("1.0.0", "2.0.0")], frozen=True,
                           freezes=[[0, 1]])
        self.assertEqual(plan(snap), [])

    def test_frozen_deployment_excluded_while_peer_upgraded(self):
        snap = make_snapshot(
            slots=2,
            deployments={"d1": dep(3, frozen=True, freezes=[[0, 2]]),
                         "d2": dep(3)},
            running={"d1": {"plain": {"p": "1.0.0"}},
                     "d2": {"plain": {"p": "1.0.0"}}},
            releases={"plain": {"p": [rel("1.0.0"), rel("2.0.0")]}},
            advisories={"A": adv("plain", "p", [R("1.0.0", "2.0.0")])},
            exposures=[
                exp("d1", "A", "plain", "p", "1.0.0"),
                exp("d2", "A", "plain", "p", "1.0.0"),
            ],
        )
        out = plan(snap)
        self.assertEqual({u["deployment_id"] for u in out}, {"d2"})
        check_plan(self, snap, out)

    def test_future_freeze_extends_savings_horizon(self):
        snap = make_snapshot(
            slots=1,
            deployments={
                "a": dep(3),
                "z": dep(3, freezes=[[1, 6]]),
            },
            running={"a": {"plain": {"p": "1.0.0"}},
                     "z": {"plain": {"q": "1.0.0"}}},
            releases={
                "plain": {
                    "p": [rel("1.0.0"), rel("2.0.0")],
                    "q": [rel("1.0.0"), rel("2.0.0")],
                }
            },
            advisories={
                "Ap": adv("plain", "p", [R("1.0.0", "2.0.0")],
                          severity=50),
                "Aq": adv("plain", "q", [R("1.0.0", "2.0.0")],
                          severity=50),
            },
            exposures=[
                exp("a", "Ap", "plain", "p", "1.0.0"),
                exp("z", "Aq", "plain", "q", "1.0.0"),
            ],
        )
        out = plan(snap)
        # z is frozen days 1..6 so its next eligible day is 7 (saving 7 days)
        # while a can re-plan on day 1 (saving 1 day).
        self.assertEqual([u["deployment_id"] for u in out], ["z"])
        check_plan(self, snap, out)

    def test_past_freeze_does_not_affect_horizon(self):
        snap = one_package("plain", "1.0.0", ["1.0.0", "2.0.0"],
                           [R("1.0.0", "2.0.0")], day=5,
                           freezes=[[1, 3]])
        out = plan(snap)
        self.assertEqual(out[0]["version"], "2.0.0")
        check_plan(self, snap, out)


class RuleAndWeightTests(unittest.TestCase):
    def test_slots_zero_returns_empty(self):
        snap = one_package("plain", "1.0.0", ["1.0.0", "2.0.0"],
                           [R("1.0.0", "2.0.0")], slots=0)
        self.assertEqual(plan(snap), [])

    def test_rule4_forces_negative_net_closers_when_slots_remain(self):
        snap = make_snapshot(
            slots=5,
            deployments={"d1": dep(1), "d2": dep(1)},
            running={"d1": {"plain": {"p": "1.0.0"}},
                     "d2": {"plain": {"q": "1.0.0"}}},
            releases={
                "plain": {
                    "p": [rel("1.0.0"), rel("2.0.0")],
                    "q": [rel("1.0.0"), rel("2.0.0")],
                }
            },
            advisories={
                "Ap": adv("plain", "p", [R("1.0.0", "2.0.0")],
                          severity=1),
                "Aq": adv("plain", "q", [R("1.0.0", "2.0.0")],
                          severity=1),
                "Badp": adv("plain", "p", [R("2.0.0", "3.0.0")],
                            severity=100),
                "Badq": adv("plain", "q", [R("2.0.0", "3.0.0")],
                            severity=100),
            },
            exposures=[
                exp("d1", "Ap", "plain", "p", "1.0.0"),
                exp("d2", "Aq", "plain", "q", "1.0.0"),
            ],
        )
        out = plan(snap)
        self.assertEqual({u["deployment_id"] for u in out}, {"d1", "d2"})
        check_plan(self, snap, out)

    def test_rule4_forces_negative_shared_group_when_slots_remain(self):
        snap = make_snapshot(
            slots=5,
            deployments={"d1": dep(1), "d2": dep(1)},
            running={"d1": {"heron": {"p": "1.0"}},
                     "d2": {"heron": {"p": "1.0"}}},
            releases={"heron": {"p": [rel("1.0"), rel("2.0")]}},
            advisories={
                "Ap": adv("heron", "p", [R("1.0", "2.0")], severity=1),
                "Bad": adv("heron", "p", [R("2.0", "3.0")], severity=100),
            },
            exposures=[
                exp("d1", "Ap", "heron", "p", "1.0"),
                exp("d2", "Ap", "heron", "p", "1.0"),
            ],
        )
        out = plan(snap)
        self.assertEqual({u["deployment_id"] for u in out}, {"d1", "d2"})
        self.assertEqual(count_slots(out), 1)
        check_plan(self, snap, out)

    def test_scarce_slots_pick_least_negative_closer_when_no_positive(self):
        snap = make_snapshot(
            slots=1,
            deployments={"d1": dep(1), "d2": dep(1)},
            running={"d1": {"plain": {"p": "1.0.0"}},
                     "d2": {"plain": {"q": "1.0.0"}}},
            releases={
                "plain": {
                    "p": [rel("1.0.0"), rel("2.0.0")],
                    "q": [rel("1.0.0"), rel("2.0.0")],
                }
            },
            advisories={
                "Ap": adv("plain", "p", [R("1.0.0", "2.0.0")],
                          severity=1),
                "Aq": adv("plain", "q", [R("1.0.0", "2.0.0")],
                          severity=2),
                "Bad": adv("plain", "p", [R("2.0.0", "3.0.0")],
                           severity=100),
                "Badq": adv("plain", "q", [R("2.0.0", "3.0.0")],
                            severity=100),
            },
            exposures=[
                exp("d1", "Ap", "plain", "p", "1.0.0"),
                exp("d2", "Aq", "plain", "q", "1.0.0"),
            ],
        )
        out = plan(snap)
        self.assertEqual(len(out), 1)
        self.assertIn(out[0]["deployment_id"], {"d1", "d2"})
        check_plan(self, snap, out)

    def test_slots_above_pair_count_never_adds_nonclosing_upgrades(self):
        snap = one_package("plain", "1.0.0", ["1.0.0", "2.0.0"],
                           [R("1.0.0", "2.0.0")], slots=100)
        out = plan(snap)
        self.assertEqual(len(out), 1)
        check_plan(self, snap, out)

    def test_fix_window_boundaries(self):
        self.assertEqual(fix_window(90), 7)
        self.assertEqual(fix_window(89), 30)
        self.assertEqual(fix_window(70), 30)
        self.assertEqual(fix_window(69), 90)
        self.assertEqual(fix_window(40), 90)
        self.assertEqual(fix_window(39), 180)

    def test_overdue_and_exploited_weights_change_selection(self):
        def build(exposure_fix_a, exposure_fix_b, exploited_a=None,
                  exploited_b=None, day=0):
            return make_snapshot(
                day=day, slots=1,
                deployments={"d1": dep(2), "d2": dep(2)},
                running={"d1": {"plain": {"p": "1.0.0"}},
                         "d2": {"plain": {"q": "1.0.0"}}},
                releases={
                    "plain": {
                        "p": [rel("1.0.0"), rel("2.0.0")],
                        "q": [rel("1.0.0"), rel("2.0.0")],
                    }
                },
                advisories={
                    "Ap": adv("plain", "p", [R("1.0.0", "2.0.0")],
                              severity=50, exploited=exploited_a),
                    "Aq": adv("plain", "q", [R("1.0.0", "2.0.0")],
                              severity=50, exploited=exploited_b),
                },
                exposures=[
                    exp("d1", "Ap", "plain", "p", "1.0.0",
                        fix_by=exposure_fix_a),
                    exp("d2", "Aq", "plain", "q", "1.0.0",
                        fix_by=exposure_fix_b),
                ],
            )
        # overdue at day 0: d1 fix_by -1 vs d2 fix_by 10.
        snap = build(-1, 10)
        self.assertEqual([u["deployment_id"] for u in plan(snap)], ["d1"])
        # exploited at day 0 on d2 only.
        snap = build(100, 100, exploited_b=0)
        self.assertEqual([u["deployment_id"] for u in plan(snap)], ["d2"])
        # future exploit within the horizon (window only day 0 -> day 7).
        def build_future():
            return make_snapshot(
                day=0, slots=1,
                deployments={
                    "d1": dep(1, windows=[0]),
                    "d2": dep(1, windows=[0]),
                },
                running={"d1": {"plain": {"p": "1.0.0"}},
                         "d2": {"plain": {"q": "1.0.0"}}},
                releases={
                    "plain": {
                        "p": [rel("1.0.0"), rel("2.0.0")],
                        "q": [rel("1.0.0"), rel("2.0.0")],
                    }
                },
                advisories={
                    "Ap": adv("plain", "p", [R("1.0.0", "2.0.0")],
                              severity=50, exploited=3),
                    "Aq": adv("plain", "q", [R("1.0.0", "2.0.0")],
                              severity=50),
                },
                exposures=[
                    exp("d1", "Ap", "plain", "p", "1.0.0"),
                    exp("d2", "Aq", "plain", "q", "1.0.0"),
                ],
            )
        snap = build_future()
        self.assertEqual([u["deployment_id"] for u in plan(snap)], ["d1"])

    def test_latent_exposure_avoidance(self):
        snap = make_snapshot(
            slots=1,
            deployments={"d1": dep(1)},
            running={"d1": {"plain": {"p": "1.0.0"}}},
            releases={"plain": {"p": [rel("1.0.0"), rel("2.0.0"),
                                      rel("3.0.0")]}},
            advisories={
                "Open": adv("plain", "p", [R("1.0.0", "2.0.0")],
                            severity=10),
                "Latent": adv("plain", "p", [R("2.0.0", "3.0.0")],
                              severity=100),
            },
            exposures=[exp("d1", "Open", "plain", "p", "1.0.0")],
        )
        out = plan(snap)
        self.assertEqual(out[0]["version"], "3.0.0")
        check_plan(self, snap, out)

    def test_multiple_ranges_require_outside_every_range(self):
        snap = one_package(
            "plain", "1.0.0",
            ["1.0.0", "2.0.0", "3.0.0"],
            [R("1.0.0", "2.0.0"), R("3.0.0", "4.0.0")])
        out = plan(snap)
        self.assertEqual(out[0]["version"], "2.0.0")
        check_plan(self, snap, out)

    def test_null_range_bounds(self):
        snap = one_package("heron", "1.0", ["1.0", "2.0"],
                           [R(None, None)])
        self.assertEqual(plan(snap), [])
        snap = one_package("heron", "1.0", ["1.0", "2.0"],
                           [R(None, "2.0")])
        self.assertEqual(plan(snap)[0]["version"], "2.0")
        snap = one_package("heron", "1.0", ["1.0", "2.0"],
                           [R("1.0", None)])
        self.assertEqual(plan(snap), [])

    def test_noneligible_and_unknown_entries_ignored(self):
        snap = one_package("plain", "1.0.0", ["1.0.0", "2.0.0"],
                           [R("1.0.0", "2.0.0")], windows=[1])
        self.assertEqual(plan(snap), [])
        snap = one_package("plain", "1.0.0", ["1.0.0", "2.0.0"],
                           [R("1.0.0", "2.0.0")])
        snap["exposures"].append(
            exp("d1", "missing", "plain", "libz", "1.0.0"))
        self.assertEqual(plan(snap)[0]["version"], "2.0.0")
        self.assertEqual(plan(make_snapshot()), [])


class ShapeAndRandomTests(unittest.TestCase):
    def test_determinism_shape_order_and_no_mutation(self):
        snap = make_snapshot(
            slots=3,
            deployments={"b": dep(2), "a": dep(4)},
            running={
                "b": {"heron": {"z": "1.0"}, "plain": {"a": "1.0.0"}},
                "a": {"wren": {"y": "1.0.0"}, "plain": {"b": "1.0.0"}},
            },
            releases={
                "plain": {
                    "a": [rel("1.0.0"), rel("2.0.0")],
                    "b": [rel("1.0.0"), rel("2.0.0")],
                },
                "wren": {"y": [rel("1.0.0"), rel("2.0.0")]},
                "heron": {"z": [rel("1.0"), rel("2.0")]},
            },
            advisories={
                "A1": adv("plain", "a", [R("1.0.0", "2.0.0")]),
                "A2": adv("plain", "b", [R("1.0.0", "2.0.0")]),
                "A3": adv("wren", "y", [R("1.0.0", "2.0.0")]),
                "A4": adv("heron", "z", [R("1.0", "2.0")]),
            },
            exposures=[
                exp("b", "A1", "plain", "a", "1.0.0"),
                exp("a", "A2", "plain", "b", "1.0.0"),
                exp("a", "A3", "wren", "y", "1.0.0"),
                exp("b", "A4", "heron", "z", "1.0"),
            ],
        )
        original = copy.deepcopy(snap)
        first = plan(snap)
        self.assertEqual(snap, original)
        self.assertEqual(first, plan(copy.deepcopy(snap)))
        keys = [(u["deployment_id"], u["ecosystem"], u["package"])
                for u in first]
        self.assertEqual(keys, sorted(keys))
        check_plan(self, snap, first)
        # reversed input lists must not change the decision
        for value in snap["releases"].values():
            for records in value.values():
                records.reverse()
        snap["exposures"].reverse()
        self.assertEqual(first, plan(snap))

    def test_random_snapshots_satisfy_rules_three_and_four(self):
        rng = random.Random(20261219)

        def version_text(ecosystem, number):
            if ecosystem == "plain":
                return "%d.%d.%d" % (number, number % 4, number % 7)
            if ecosystem == "wren":
                if number % 3 == 0:
                    return "%d.%d.%d-rc.%d" % (number // 3 + 1,
                                               number % 4, number % 7,
                                               number % 5)
                return "%d.%d.%d" % (number // 3 + 1, number % 4,
                                     number % 7)
            if ecosystem == "heron":
                return "%d.%d%s" % (number // 4 + 1, number % 4,
                                    (".post%d" % (number % 3)
                                     if number % 5 == 0 else ""))
            if ecosystem == "crane":
                return "%d.%d-%d" % (number // 3 + 1, number % 4,
                                     number % 5)
            raise AssertionError(ecosystem)

        def generate(trial):
            day = rng.randint(0, 12)
            slots = rng.choice([0, 1, 2, 3, 4, 6, 10])
            deployments = {}
            running = {}
            ids = []
            for index in range(rng.randint(1, 7)):
                deployment_id = "d%02d" % index
                ids.append(deployment_id)
                windows = sorted(rng.sample(range(7), rng.randint(1, 5)))
                frozen = rng.random() < 0.15
                freezes = []
                if rng.random() < 0.25:
                    start = day + rng.randint(0, 4)
                    until = start + rng.randint(0, 4)
                    freezes.append([start, until])
                    frozen = frozen or start <= day <= until
                deployments[deployment_id] = dep(
                    rng.randint(1, 5), windows, frozen, freezes)
                running[deployment_id] = {}
            releases = {}
            advisories = {}
            exposures = []
            for package_index in range(rng.randint(1, 4)):
                ecosystem = rng.choice(["plain", "wren", "heron",
                                        "crane"])
                package = "pkg%d" % package_index
                texts = []
                for version_index in range(1, rng.randint(2, 6)):
                    text = version_text(ecosystem, version_index)
                    if text not in texts:
                        texts.append(text)
                records = [rel(text, yanked=rng.random() < 0.2)
                           for text in texts]
                releases.setdefault(ecosystem, {})[package] = records
                for deployment_id in ids:
                    if rng.random() < 0.75:
                        running[deployment_id].setdefault(
                            ecosystem, {})[package] = rng.choice(texts)
                for advisory_index in range(rng.randint(1, 4)):
                    advisory_id = "A%d_%d" % (package_index,
                                              advisory_index)
                    left = rng.randint(0, len(texts) - 1)
                    right = rng.randint(left, len(texts) - 1)
                    introduced = texts[left] if rng.random() < 0.8 else None
                    fixed = texts[right] if rng.random() < 0.7 else None
                    if introduced is not None and fixed is not None and \
                            parse_version(introduced, ecosystem) >= \
                            parse_version(fixed, ecosystem):
                        continue
                    severity = rng.choice([0, 39, 40, 69, 70, 89, 90, 100])
                    advisories[advisory_id] = adv(
                        ecosystem, package,
                        [R(introduced, fixed)], severity,
                        rng.choice([None, day - 1, day, day + 2]), day)
                    for deployment_id in ids:
                        current = running[deployment_id].get(
                            ecosystem, {}).get(package)
                        if current is None:
                            continue
                        if in_ranges(current, advisories[advisory_id]
                                     ["ranges"], ecosystem):
                            if rng.random() < 0.85:
                                exposures.append(exp(
                                    deployment_id, advisory_id, ecosystem,
                                    package, current, max(0, day - 2),
                                    day + rng.choice([-1, 7, 30, 90, 180])))
            return make_snapshot(day, slots, deployments, running,
                                 releases, advisories, exposures)

        for trial in range(160):
            snapshot = generate(trial)
            original = copy.deepcopy(snapshot)
            result = plan(snapshot)
            self.assertEqual(snapshot, original)
            check_plan(self, snapshot, result)
            self.assertEqual(result, plan(copy.deepcopy(snapshot)))


class DependencyRuleTests(unittest.TestCase):
    def test_rule3_rejects_target_requiring_missing_package(self):
        # Release app 2.0 requires absent pkg zzz; cannot upgrade app alone.
        snap = one_package("heron", "1.0",
                           [rel("1.0"), rel("2.0", requires=[
                               {"package": "zzz",
                                "range": R("1.0", None)}])],
                           [R("1.0", "2.0")])
        self.assertEqual(plan(snap), [])

    def test_rule3_bundle_upgrades_dependency_to_satisfy_requirement(self):
        snap = make_snapshot(
            slots=2,
            deployments={"d1": dep(3)},
            running={"d1": {"heron": {"app": "1.0", "lib": "1.0"}}},
            releases={"heron": {
                "app": [rel("1.0"), rel("2.0", requires=[
                    {"package": "lib", "range": R("1.1", None)}])],
                "lib": [rel("1.0"), rel("1.1")],
            }},
            advisories={
                "Alib": adv("heron", "lib", [R("1.0", "1.1")],
                            severity=80),
                "Aapp": adv("heron", "app", [R("1.0", "2.0")],
                            severity=80),
            },
            exposures=[
                exp("d1", "Alib", "heron", "lib", "1.0"),
                exp("d1", "Aapp", "heron", "app", "1.0"),
            ],
        )
        out = plan(snap)
        self.assertEqual({u["package"] for u in out}, {"app", "lib"})
        check_plan(self, snap, out)

    def test_rule3_incoming_requirement_blocks_breaking_consumer(self):
        # app 1.0 requires lib < 2.0, so lib 2.0 alone is forbidden unless
        # app also upgrades to a release that accepts lib 2.0.
        snap = make_snapshot(
            slots=2,
            deployments={"d1": dep(3)},
            running={"d1": {"heron": {"app": "1.0", "lib": "1.0"}}},
            releases={"heron": {
                "app": [rel("1.0", requires=[
                            {"package": "lib", "range": R(None, "2.0")}]),
                        rel("2.0", requires=[
                            {"package": "lib", "range": R("2.0", None)}])],
                "lib": [rel("1.0"), rel("2.0"), rel("2.1")],
            }},
            advisories={"Alib": adv("heron", "lib",
                                    [R("1.0", "2.1")], severity=80)},
            exposures=[exp("d1", "Alib", "heron", "lib", "1.0")],
        )
        out = plan(snap)
        self.assertEqual({(u["package"], u["version"]) for u in out},
                         {("lib", "2.1"), ("app", "2.0")})
        check_plan(self, snap, out)

    def test_rule4_spec_example_three_slot_bundle(self):
        # api 2.0 requires lib 1.1+; worker 2.0 requires lib [1.1, 2.0).
        snap = make_snapshot(
            slots=3,
            deployments={"d1": dep(3)},
            running={"d1": {"heron": {
                "lib": "1.0", "api": "1.0", "worker": "1.0"}}},
            releases={"heron": {
                "lib": [rel("1.0"), rel("1.1"), rel("2.0")],
                "api": [rel("1.0", requires=[
                            {"package": "lib", "range": R(None, "1.1")}]),
                        rel("2.0", requires=[
                            {"package": "lib", "range": R("1.1", None)}])],
                "worker": [rel("1.0", requires=[
                               {"package": "lib", "range": R(None, "1.1")}]),
                           rel("2.0", requires=[
                               {"package": "lib",
                                "range": R("1.1", "2.0")}])],
            }},
            advisories={
                "Alib": adv("heron", "lib", [R("1.0", "1.1")],
                            severity=90),
            },
            exposures=[exp("d1", "Alib", "heron", "lib", "1.0")],
        )
        out = plan(snap)
        self.assertEqual(
            {(u["package"], u["version"]) for u in out},
            {("lib", "1.1"), ("api", "2.0"), ("worker", "2.0")})
        check_plan(self, snap, out)
        snap["slots"] = 2
        # No rule-3-allowed set fits in two slots; exposure may stay open.
        self.assertEqual(plan(snap), [])

    def test_requirements_with_crane_heron_wren_ordering(self):
        snap = make_snapshot(
            slots=2,
            deployments={"d1": dep(2)},
            running={"d1": {"wren": {"app": "1.0.0", "lib": "1.0.0"}}},
            releases={"wren": {
                "app": [rel("1.0.0", requires=[
                            {"package": "lib", "range": R(None, "1.1.0")}]),
                        rel("2.0.0-rc.1", requires=[
                            {"package": "lib",
                             "range": R("1.0.0", "2.0.0")}])],
                "lib": [rel("1.0.0"), rel("1.1.0"), rel("2.0.0")],
            }},
            advisories={"Alib": adv("wren", "lib", [R("1.0.0", "1.1.0")],
                                    severity=70)},
            exposures=[exp("d1", "Alib", "wren", "lib", "1.0.0")],
        )
        out = plan(snap)
        self.assertEqual({(u["package"], u["version"]) for u in out},
                         {("lib", "1.1.0"), ("app", "2.0.0-rc.1")})
        check_plan(self, snap, out)

    def test_ordering_of_upgrade_output(self):
        snap = make_snapshot(
            slots=4,
            deployments={"b": dep(2), "a": dep(2)},
            running={
                "a": {"plain": {"z": "1.0.0", "y": "1.0.0"}},
                "b": {"heron": {"x": "1.0"}},
            },
            releases={
                "plain": {"z": [rel("1.0.0"), rel("2.0.0")],
                          "y": [rel("1.0.0"), rel("2.0.0")]},
                "heron": {"x": [rel("1.0"), rel("2.0")]},
            },
            advisories={
                "Az": adv("plain", "z", [R("1.0.0", "2.0.0")]),
                "Ay": adv("plain", "y", [R("1.0.0", "2.0.0")]),
                "Ax": adv("heron", "x", [R("1.0", "2.0")]),
            },
            exposures=[
                exp("a", "Az", "plain", "z", "1.0.0"),
                exp("a", "Ay", "plain", "y", "1.0.0"),
                exp("b", "Ax", "heron", "x", "1.0"),
            ],
        )
        out = plan(snap)
        keys = [(u["deployment_id"], u["ecosystem"], u["package"])
                for u in out]
        self.assertEqual(keys, sorted(keys))
        check_plan(self, snap, out)


class AcceptedRiskTests(unittest.TestCase):
    def test_accepted_exposure_on_plan_day_is_ignored_by_planner(self):
        snap = make_snapshot(
            slots=2,
            deployments={"d1": dep(3)},
            running={"d1": {"plain": {"p": "1.0.0"}}},
            releases={"plain": {"p": [rel("1.0.0"), rel("2.0.0")]}},
            advisories={"A": adv("plain", "p", [R("1.0.0", "2.0.0")],
                                 severity=100)},
            exposures=[
                dict(exp("d1", "A", "plain", "p", "1.0.0"),
                     accepted=True, accepted_until=40),
            ],
        )
        self.assertEqual(plan(snap), [])

    def test_accepted_exposure_does_not_count_for_rule4(self):
        snap = make_snapshot(
            slots=2,
            deployments={"d1": dep(3), "d2": dep(3)},
            running={
                "d1": {"plain": {"p": "1.0.0"}},
                "d2": {"plain": {"q": "1.0.0"}},
            },
            releases={
                "plain": {
                    "p": [rel("1.0.0"), rel("2.0.0")],
                    "q": [rel("1.0.0"), rel("2.0.0")],
                }
            },
            advisories={
                "Ap": adv("plain", "p", [R("1.0.0", "2.0.0")], severity=100),
                "Aq": adv("plain", "q", [R("1.0.0", "2.0.0")], severity=50),
            },
            exposures=[
                dict(exp("d1", "Ap", "plain", "p", "1.0.0"),
                     accepted=True, accepted_until=40),
                exp("d2", "Aq", "plain", "q", "1.0.0"),
            ],
        )
        out = plan(snap)
        self.assertEqual([(u["deployment_id"], u["version"]) for u in out],
                         [("d2", "2.0.0")])
        check_plan(self, snap, out)

    def test_unaccepted_peer_still_drives_rule4_when_other_accepted(self):
        snap = make_snapshot(
            slots=1,
            deployments={"d1": dep(2), "d2": dep(3)},
            running={
                "d1": {"plain": {"p": "1.0.0"}},
                "d2": {"plain": {"q": "1.0.0"}},
            },
            releases={
                "plain": {
                    "p": [rel("1.0.0"), rel("2.0.0")],
                    "q": [rel("1.0.0"), rel("2.0.0")],
                }
            },
            advisories={
                "Ap": adv("plain", "p", [R("1.0.0", "2.0.0")], severity=10),
                "Aq": adv("plain", "q", [R("1.0.0", "2.0.0")], severity=80),
            },
            exposures=[
                dict(exp("d1", "Ap", "plain", "p", "1.0.0"),
                     accepted=True, accepted_until=40),
                exp("d2", "Aq", "plain", "q", "1.0.0"),
            ],
        )
        out = plan(snap)
        self.assertEqual([u["deployment_id"] for u in out], ["d2"])
        check_plan(self, snap, out)


if __name__ == "__main__":
    unittest.main()
