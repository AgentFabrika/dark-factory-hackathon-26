"""Boundary tests for the Stage 1 candidate planner (stage-1/exposure/planner.py).

Run from the repository root:

    PYTHONPATH=stage-1 python3 -m unittest stage-1/tests/test_planner.py -v
"""
import copy
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from exposure.planner import fix_window, parse_version, plan  # noqa: E402


def R(introduced, fixed):
    return {"introduced": introduced, "fixed": fixed}


def adv(package, ranges, severity=50, likelihood=0, day=0, exploited=None):
    return {
        "package": package,
        "ranges": ranges,
        "severity": severity,
        "likelihood": likelihood,
        "published_day": day,
        "exploited_day": exploited,
    }


def exp(deployment_id, advisory_id, package, version, opened=0, fix_by=30):
    return {
        "deployment_id": deployment_id,
        "advisory_id": advisory_id,
        "package": package,
        "version": version,
        "opened_day": opened,
        "fix_by": fix_by,
    }


def dep(criticality=3, windows=(0, 1, 2, 3, 4, 5, 6), team="t1"):
    return {"team_id": team, "criticality": criticality, "windows": list(windows)}


def snap(
    day=0,
    slots=1,
    deployments=None,
    running=None,
    releases=None,
    advisories=None,
    exposures=None,
):
    return {
        "day": day,
        "slots": slots,
        "deployments": deployments or {},
        "running": running or {},
        "releases": releases or {},
        "advisories": advisories or {},
        "exposures": exposures or [],
    }


def _contains(ranges, version):
    at = parse_version(version)
    for one in ranges:
        introduced = one["introduced"]
        fixed = one["fixed"]
        if introduced is not None and at < parse_version(introduced):
            continue
        if fixed is not None and at >= parse_version(fixed):
            continue
        return True
    return False


def validate_plan(snapshot, upgrades):
    """Independent check of spec section 1 rules 3 and 4 (no planner import)."""
    day = snapshot["day"]
    slots = snapshot["slots"]
    assert isinstance(upgrades, list)
    assert len(upgrades) <= slots
    deployments = snapshot["deployments"]
    running = snapshot["running"]
    releases = snapshot["releases"]
    advisories = snapshot["advisories"]
    fields = {"deployment_id", "package", "version"}
    done = set()
    for item in upgrades:
        assert isinstance(item, dict) and set(item) == fields
        assert all(isinstance(item[key], str) for key in fields)
        did, package, version = item["deployment_id"], item["package"], item["version"]
        assert did in deployments
        assert day % 7 in deployments[did]["windows"]
        assert did in running and package in running[did]
        assert version in releases.get(package, ())
        assert parse_version(version) > parse_version(running[did][package])
        assert (did, package) not in done
        done.add((did, package))
    if len(upgrades) < slots:
        for exposure in snapshot["exposures"]:
            did = exposure["deployment_id"]
            package = exposure["package"]
            if (did, package) in done:
                continue
            if did not in deployments or day % 7 not in deployments[did]["windows"]:
                continue
            if did not in running or package not in running[did]:
                continue
            advisory = advisories.get(exposure["advisory_id"])
            if advisory is None:
                continue
            current = parse_version(running[did][package])
            for version in releases.get(package, ()):
                if parse_version(version) > current and not _contains(
                    advisory["ranges"], version
                ):
                    raise AssertionError(
                        "rule 4: unfinished exposure %s/%s for %s"
                        % (did, exposure["advisory_id"], package)
                    )


def starting_policy(snapshot):
    """Spec section 14 starting policy, implemented independently for comparison."""
    day = snapshot["day"]
    slots = snapshot["slots"]
    if slots <= 0:
        return []
    ranked = []
    for exposure in snapshot["exposures"]:
        did = exposure["deployment_id"]
        deployment = snapshot["deployments"].get(did)
        if deployment is None or day % 7 not in deployment["windows"]:
            continue
        advisory = snapshot["advisories"].get(exposure["advisory_id"])
        if advisory is None:
            continue
        packages = snapshot["running"].get(did)
        if not packages or exposure["package"] not in packages:
            continue
        current = parse_version(packages[exposure["package"]])
        closing = []
        for version in snapshot["releases"].get(exposure["package"], ()):
            if parse_version(version) > current and not _contains(
                advisory["ranges"], version
            ):
                closing.append(parse_version(version))
        if not closing:
            continue
        exploited = advisory["exploited_day"]
        mult = 10 if (exploited is not None and exploited <= day) else 1
        if day > exposure["fix_by"]:
            mult *= 5
        weight = deployment["criticality"] * advisory["severity"] * mult
        ranked.append(
            (-weight, did, exposure["advisory_id"], exposure["package"], min(closing))
        )
    ranked.sort(key=lambda row: (row[0], row[1], row[2]))
    chosen = {}
    for _, did, _, package, target in ranked:
        if len(chosen) >= slots:
            break
        if (did, package) not in chosen:
            chosen[(did, package)] = target
    return [
        {"deployment_id": did, "package": pkg, "version": "%d.%d.%d" % version}
        for (did, pkg), version in sorted(chosen.items())
    ]


class BoundaryTests(unittest.TestCase):
    def test_version_parsing_and_numeric_order(self):
        self.assertEqual(parse_version("0.0.0"), (0, 0, 0))
        self.assertLess(parse_version("1.9.0"), parse_version("1.10.0"))
        self.assertLess(parse_version("1.10.9"), parse_version("1.11.0"))
        self.assertEqual(parse_version("999999999.0.1"), (999999999, 0, 1))
        for bad in [
            "01.0.0", "1.0", "1.0.0.0", "1.0.0\n", "1.0.0 ", "a.b.c",
            "", "1.-1.0", "1.0.1000000000",
        ]:
            with self.assertRaises(ValueError):
                parse_version(bad)

        s = snap(
            releases={"libz": ["1.9.0", "1.10.0", "1.0.0"]},
            deployments={"d1": dep()},
            running={"d1": {"libz": "1.9.0"}},
            advisories={"A": adv("libz", [R("1.0.0", None)])},
            exposures=[exp("d1", "A", "libz", "1.9.0")],
        )
        # Newer versions are compared numerically and an open-ended range
        # has no closing release. Nothing valid can be done.
        self.assertEqual(plan(s), [])

    def test_fix_windows_boundaries(self):
        self.assertEqual(fix_window(100), 7)
        self.assertEqual(fix_window(90), 7)
        self.assertEqual(fix_window(89), 30)
        self.assertEqual(fix_window(70), 30)
        self.assertEqual(fix_window(69), 90)
        self.assertEqual(fix_window(40), 90)
        self.assertEqual(fix_window(39), 180)
        self.assertEqual(fix_window(0), 180)

    def test_slots_zero_returns_empty_and_input_not_mutated(self):
        s = snap(
            slots=0,
            deployments={"d1": dep()},
            running={"d1": {"libz": "1.0.0"}},
            releases={"libz": ["1.0.0", "1.2.0"]},
            advisories={"A": adv("libz", [R("1.0.0", "1.2.0")])},
            exposures=[exp("d1", "A", "libz", "1.0.0")],
        )
        before = copy.deepcopy(s)
        self.assertEqual(plan(s), [])
        self.assertEqual(s, before)
        s["slots"] = 4
        before = copy.deepcopy(s)
        out = plan(s)
        self.assertEqual(s, before)
        self.assertEqual(len(out), 1)

    def test_window_membership_and_day_mod_seven(self):
        s = snap(
            deployments={"d1": dep(windows=(2, 5))},
            running={"d1": {"libz": "1.0.0"}},
            releases={"libz": ["1.0.0", "1.2.0"]},
            advisories={"A": adv("libz", [R("1.0.0", "1.2.0")])},
            exposures=[exp("d1", "A", "libz", "1.0.0")],
        )
        for day, expected in [(0, 0), (1, 0), (2, 1), (3, 0), (4, 0), (5, 1), (6, 0)]:
            s["day"] = day
            self.assertEqual(len(plan(s)), expected, "day %d" % day)
        s["day"] = 9  # 9 mod 7 == 2
        self.assertEqual(len(plan(s)), 1)
        s["day"] = 12  # 12 mod 7 == 5
        self.assertEqual(len(plan(s)), 1)

    def test_only_running_packages_and_newer_releases(self):
        s = snap(
            slots=5,
            deployments={"d1": dep()},
            running={"d1": {"libz": "1.2.0"}},
            releases={"libz": ["1.0.0", "1.2.0"], "other": ["2.0.0"]},
            advisories={
                "A": adv("libz", [R("1.0.0", "2.0.0")]),
                "B": adv("other", [R("1.0.0", "3.0.0")]),
            },
            exposures=[
                exp("d1", "A", "libz", "1.2.0"),
                exp("d1", "B", "other", "2.0.0"),
            ],
        )
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual(out, [])
        # Running nothing cannot produce upgrades even with open exposures.
        s["running"]["d1"] = {}
        self.assertEqual(plan(s), [])

    def test_at_most_slots_one_per_pair_shape_and_order(self):
        deployments = {}
        running = {}
        exposures = []
        for i in range(3):
            did = "d%d" % i
            deployments[did] = dep()
            running[did] = {"libz": "1.0.0"}
            exposures.append(exp(did, "A", "libz", "1.0.0"))
        s = snap(
            slots=2,
            deployments=deployments,
            running=running,
            releases={"libz": ["1.0.0", "1.2.0"]},
            advisories={"A": adv("libz", [R("1.0.0", "1.2.0")])},
            exposures=exposures,
        )
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual(len(out), 2)
        self.assertEqual([u["deployment_id"] for u in out], ["d0", "d1"])
        self.assertEqual(len({(u["deployment_id"], u["package"]) for u in out}), 2)
        for item in out:
            self.assertEqual(set(item), {"deployment_id", "package", "version"})
            self.assertTrue(all(isinstance(v, str) for v in item.values()))
        s["slots"] = 99
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual(len(out), 3)
        self.assertEqual(
            out,
            [
                {"deployment_id": "d0", "package": "libz", "version": "1.2.0"},
                {"deployment_id": "d1", "package": "libz", "version": "1.2.0"},
                {"deployment_id": "d2", "package": "libz", "version": "1.2.0"},
            ],
        )

    def test_rule4_fills_spare_slots_with_negative_net_pairs(self):
        s = snap(
            slots=4,
            deployments={"d1": dep()},
            running={"d1": {"libz": "1.0.0"}},
            releases={"libz": ["1.0.0", "1.1.0"]},
            advisories={
                "A": adv("libz", [R("1.0.0", "1.1.0")], severity=1),
                "B": adv("libz", [R("1.0.1", "2.0.0")], severity=100),
            },
            exposures=[exp("d1", "A", "libz", "1.0.0", fix_by=30)],
        )
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual(
            out, [{"deployment_id": "d1", "package": "libz", "version": "1.1.0"}]
        )
        self.assertEqual(len(starting_policy(s)), 1)

    def test_rule4_requires_every_closable_pair_when_slots_remain(self):
        s = snap(
            slots=5,
            deployments={"d1": dep(), "d2": dep(windows=(0,)), "d3": dep()},
            running={
                "d1": {"liba": "1.0.0", "libb": "1.0.0"},
                "d2": {"libc": "1.0.0"},
                "d3": {"libd": "1.0.0"},
            },
            releases={
                "liba": ["1.0.0", "2.0.0"],
                "libb": ["1.0.0", "2.0.0"],
                "libc": ["1.0.0", "2.0.0"],
                "libd": ["1.0.0", "2.0.0"],
            },
            advisories={
                "A": adv("liba", [R("1.0.0", "2.0.0")]),
                "C": adv("libc", [R("1.0.0", "2.0.0")]),
                "D": adv("libd", [R("1.0.0", "2.0.0")]),
            },
            exposures=[
                exp("d1", "A", "liba", "1.0.0"),
                exp("d2", "C", "libc", "1.0.0"),
            ],
        )
        out = plan(s)
        validate_plan(s, out)
        # d1/libb has no open exposure; d3/libd has none; d2 is not windowed.
        self.assertEqual(
            out,
            [
                {"deployment_id": "d1", "package": "liba", "version": "2.0.0"},
                {"deployment_id": "d2", "package": "libc", "version": "2.0.0"},
            ],
        )

    def test_scarce_slots_pick_largest_net_and_break_ties_by_ids(self):
        s = snap(
            slots=2,
            deployments={"d1": dep(), "d2": dep(), "d3": dep()},
            running={
                "d1": {"libz": "1.0.0"},
                "d2": {"libz": "1.0.0"},
                "d3": {"libz": "1.0.0"},
            },
            releases={"libz": ["1.0.0", "2.0.0"]},
            advisories={
                "A": adv("libz", [R("1.0.0", "2.0.0")], severity=10),
                "B": adv("libz", [R("1.0.0", "2.0.0")], severity=90),
                "C": adv("libz", [R("1.0.0", "2.0.0")], severity=50),
            },
            exposures=[
                exp("d1", "A", "libz", "1.0.0"),
                exp("d2", "B", "libz", "1.0.0"),
                exp("d3", "C", "libz", "1.0.0"),
            ],
        )
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual([u["deployment_id"] for u in out], ["d2", "d3"])

        # Equal weights: lower deployment_id, then lower package wins.
        s2 = snap(
            slots=1,
            deployments={"d1": dep(), "d2": dep()},
            running={"d1": {"liba": "1.0.0", "libb": "1.0.0"}, "d2": {"liba": "1.0.0"}},
            releases={"liba": ["1.0.0", "2.0.0"], "libb": ["1.0.0", "2.0.0"]},
            advisories={
                "A": adv("liba", [R("1.0.0", "2.0.0")], severity=50),
                "B": adv("libb", [R("1.0.0", "2.0.0")], severity=50),
            },
            exposures=[
                exp("d1", "A", "liba", "1.0.0"),
                exp("d1", "B", "libb", "1.0.0"),
                exp("d2", "A", "liba", "1.0.0"),
            ],
        )
        out2 = plan(s2)
        validate_plan(s2, out2)
        self.assertEqual(
            [(u["deployment_id"], u["package"]) for u in out2], [("d1", "liba")]
        )

    def test_prefers_version_closing_all_open_exposures(self):
        s = snap(
            deployments={"d1": dep()},
            running={"d1": {"libz": "1.0.0"}},
            releases={"libz": ["1.0.0", "1.3.0", "2.0.0"]},
            advisories={
                "A": adv("libz", [R("1.0.0", "1.3.0")], severity=50),
                "B": adv("libz", [R("1.0.0", "2.0.0")], severity=50),
            },
            exposures=[
                exp("d1", "A", "libz", "1.0.0"),
                exp("d1", "B", "libz", "1.0.0"),
            ],
        )
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual(out[0]["version"], "2.0.0")
        # The starting policy only tracks the first exposure and picks 1.3.0.
        self.assertEqual(starting_policy(s)[0]["version"], "1.3.0")

    def test_avoids_opening_published_latent_exposure(self):
        s = snap(
            deployments={"d1": dep()},
            running={"d1": {"libz": "1.0.0"}},
            releases={"libz": ["1.0.0", "1.2.0", "1.5.0"]},
            advisories={
                "A": adv("libz", [R("1.0.0", "1.2.0")]),
                "B": adv("libz", [R("1.1.0", "1.5.0")]),
            },
            exposures=[exp("d1", "A", "libz", "1.0.0")],
        )
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual(
            out, [{"deployment_id": "d1", "package": "libz", "version": "1.5.0"}]
        )
        # The starting policy takes the oldest closing version and lands in B.
        self.assertEqual(starting_policy(s)[0]["version"], "1.2.0")

    def test_null_range_bounds(self):
        s = snap(
            deployments={"d1": dep()},
            running={"d1": {"libz": "1.0.0"}},
            releases={"libz": ["1.0.0", "1.2.0"]},
            advisories={"A": adv("libz", [R(None, "1.2.0")])},
            exposures=[exp("d1", "A", "libz", "1.0.0")],
        )
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual(out[0]["version"], "1.2.0")

        s2 = snap(
            deployments={"d1": dep()},
            running={"d1": {"libz": "1.0.0"}},
            releases={"libz": ["1.0.0", "9.9.9"]},
            advisories={"A": adv("libz", [R("1.0.0", None)])},
            exposures=[exp("d1", "A", "libz", "1.0.0")],
        )
        self.assertEqual(plan(s2), [])

    def test_multiple_ranges_require_outside_every_range(self):
        s = snap(
            deployments={"d1": dep()},
            running={"d1": {"libz": "1.0.0"}},
            releases={"libz": ["1.0.0", "1.2.0", "1.5.0", "2.0.0"]},
            advisories={
                "A": adv("libz", [R("1.0.0", "1.2.0"), R("1.4.0", "2.0.0")])
            },
            exposures=[exp("d1", "A", "libz", "1.0.0")],
        )
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual(
            out, [{"deployment_id": "d1", "package": "libz", "version": "2.0.0"}]
        )

    def test_future_exploited_day_only_counts_from_its_day(self):
        s = snap(
            day=0,
            slots=1,
            deployments={
                "d1": dep(windows=(0,)),
                "d2": dep(windows=(0,)),
            },
            running={"d1": {"libz": "1.0.0"}, "d2": {"libz": "1.0.0"}},
            releases={"libz": ["1.0.0", "2.0.0"]},
            advisories={
                "A": adv("libz", [R("1.0.0", "2.0.0")], severity=40, exploited=None),
                "B": adv("libz", [R("1.0.0", "2.0.0")], severity=40, exploited=2),
            },
            exposures=[
                exp("d1", "A", "libz", "1.0.0", fix_by=100),
                exp("d2", "B", "libz", "1.0.0", fix_by=100),
            ],
        )
        out = plan(s)
        validate_plan(s, out)
        # B is normal for days 0-1, then 10x for days 2-6, so d2 wins.
        self.assertEqual([u["deployment_id"] for u in out], ["d2"])
        s["advisories"]["B"]["exploited_day"] = None
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual([u["deployment_id"] for u in out], ["d1"])

    def test_overdue_jump_beats_larger_day_zero_weight(self):
        s = snap(
            day=0,
            slots=1,
            deployments={
                "d1": dep(criticality=1, windows=(0,)),
                "d2": dep(criticality=1),
            },
            running={"d1": {"libz": "1.0.0"}, "d2": {"libz": "1.0.0"}},
            releases={"libz": ["1.0.0", "2.0.0"]},
            advisories={
                "A": adv("libz", [R("1.0.0", "2.0.0")], severity=100),
                "B": adv("libz", [R("1.0.0", "2.0.0")], severity=300),
            },
            exposures=[
                exp("d1", "A", "libz", "1.0.0", fix_by=1),
                exp("d2", "B", "libz", "1.0.0", fix_by=100),
            ],
        )
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual([u["deployment_id"] for u in out], ["d1"])
        # Starting policy ranks by day-zero weight alone and picks d2.
        self.assertEqual(
            [u["deployment_id"] for u in starting_policy(s)], ["d2"]
        )

    def test_sparse_window_values_the_gap_to_next_eligible_day(self):
        s = snap(
            day=0,
            slots=1,
            deployments={
                "d_sparse": dep(criticality=1, windows=(0,)),
                "d_daily": dep(criticality=1),
            },
            running={"d_sparse": {"libz": "1.0.0"}, "d_daily": {"libz": "1.0.0"}},
            releases={"libz": ["1.0.0", "2.0.0"]},
            advisories={
                "A": adv("libz", [R("1.0.0", "2.0.0")], severity=100),
                "B": adv("libz", [R("1.0.0", "2.0.0")], severity=100),
            },
            exposures=[
                exp("d_sparse", "A", "libz", "1.0.0", fix_by=100),
                exp("d_daily", "B", "libz", "1.0.0", fix_by=100),
            ],
        )
        out = plan(s)
        validate_plan(s, out)
        # d_sparse cannot be touched again for seven days, d_daily tomorrow.
        self.assertEqual([u["deployment_id"] for u in out], ["d_sparse"])

    def test_shared_saving_across_exposures_beats_one_heavier_exposure(self):
        s = snap(
            day=0,
            slots=1,
            deployments={"d1": dep(criticality=3), "d2": dep(criticality=3)},
            running={"d1": {"liba": "1.0.0"}, "d2": {"libb": "1.0.0"}},
            releases={"liba": ["1.0.0", "2.0.0"], "libb": ["1.0.0", "2.0.0"]},
            advisories={
                "A": adv("liba", [R("1.0.0", "2.0.0")], severity=40),
                "B": adv("liba", [R("1.0.0", "2.0.0")], severity=40),
                "C": adv("liba", [R("1.0.0", "2.0.0")], severity=40),
                "D": adv("libb", [R("1.0.0", "2.0.0")], severity=100),
            },
            exposures=[
                exp("d1", "A", "liba", "1.0.0", fix_by=30),
                exp("d1", "B", "liba", "1.0.0", fix_by=30),
                exp("d1", "C", "liba", "1.0.0", fix_by=30),
                exp("d2", "D", "libb", "1.0.0", fix_by=30),
            ],
        )
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual(
            [(u["deployment_id"], u["package"]) for u in out], [("d1", "liba")]
        )
        self.assertEqual(
            [u["deployment_id"] for u in starting_policy(s)], ["d2"]
        )

    def test_unknown_advisory_or_nonwindowed_exposure_is_ignored(self):
        s = snap(
            slots=3,
            deployments={"d1": dep(windows=(0,))},
            running={"d1": {"libz": "1.0.0"}},
            releases={"libz": ["1.0.0", "2.0.0"]},
            advisories={"A": adv("libz", [R("1.0.0", "2.0.0")])},
            exposures=[
                exp("d1", "missing", "libz", "1.0.0"),
                exp("d1", "A", "libz", "1.0.0"),
            ],
        )
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual(
            out, [{"deployment_id": "d1", "package": "libz", "version": "2.0.0"}]
        )
        s["exposures"] = [exp("d1", "missing", "libz", "1.0.0")]
        self.assertEqual(plan(s), [])

    def test_no_closing_release_or_no_exposure_gives_empty(self):
        s = snap(
            slots=5,
            deployments={"d1": dep()},
            running={"d1": {"libz": "1.0.0", "clean": "1.0.0"}},
            releases={"libz": ["1.0.0"], "clean": ["1.0.0", "2.0.0"]},
            advisories={"A": adv("libz", [R("1.0.0", "2.0.0")])},
            exposures=[exp("d1", "A", "libz", "1.0.0")],
        )
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual(out, [])

    def test_deterministic_under_input_order(self):
        s = snap(
            day=3,
            slots=2,
            deployments={"d1": dep(windows=(3,)), "d2": dep(windows=(3,))},
            running={"d1": {"liba": "1.0.0", "libb": "1.0.0"}, "d2": {"liba": "1.0.0"}},
            releases={"liba": ["1.0.0", "2.0.0"], "libb": ["1.0.0", "2.0.0"]},
            advisories={
                "A": adv("liba", [R("1.0.0", "2.0.0")], severity=50),
                "B": adv("libb", [R("1.0.0", "2.0.0")], severity=50),
            },
            exposures=[
                exp("d1", "A", "liba", "1.0.0"),
                exp("d2", "A", "liba", "1.0.0"),
                exp("d1", "B", "libb", "1.0.0"),
            ],
        )
        first = plan(copy.deepcopy(s))
        validate_plan(s, first)
        reversed_s = {
            "day": s["day"],
            "slots": s["slots"],
            "deployments": dict(reversed(list(s["deployments"].items()))),
            "running": dict(reversed(list(s["running"].items()))),
            "releases": dict(reversed(list(s["releases"].items()))),
            "advisories": dict(reversed(list(s["advisories"].items()))),
            "exposures": list(reversed(s["exposures"])),
        }
        self.assertEqual(plan(reversed_s), first)
        self.assertEqual(plan(copy.deepcopy(s)), first)

    def test_oversized_slots_still_capped_by_eligible_pairs(self):
        s = snap(
            slots=1000,
            deployments={"d1": dep()},
            running={"d1": {"libz": "1.0.0"}},
            releases={"libz": ["1.0.0", "2.0.0"]},
            advisories={"A": adv("libz", [R("1.0.0", "2.0.0")])},
            exposures=[exp("d1", "A", "libz", "1.0.0")],
        )
        out = plan(s)
        validate_plan(s, out)
        self.assertEqual(len(out), 1)

    def test_random_snapshots_satisfy_rules_three_and_four(self):
        rng = random.Random(20261219)

        def rv():
            return "%d.%d.%d" % (
                rng.randint(0, 2),
                rng.randint(0, 9),
                rng.randint(0, 9),
            )

        for _ in range(250):
            packages = ["p%d" % i for i in range(rng.randint(1, 3))]
            releases = {
                p: sorted(
                    {rv() for _ in range(rng.randint(1, 10))},
                    key=parse_version,
                )
                for p in packages
            }
            deployments = {}
            running = {}
            for i in range(rng.randint(1, 3)):
                did = "d%02d" % i
                deployments[did] = dep(
                    criticality=rng.randint(1, 5),
                    windows=sorted(rng.sample(range(7), rng.randint(1, 7))),
                )
                running[did] = {
                    p: rng.choice(releases[p])
                    for p in packages
                    if rng.random() < 0.8
                }
            advisories = {}
            for i in range(rng.randint(0, 5)):
                aid = "A%02d" % i
                p = rng.choice(packages)
                rng_ranges = []
                for _ in range(rng.randint(1, 3)):
                    a = rng.choice(releases[p] + [None])
                    b = rng.choice(releases[p] + [None])
                    if a is not None and b is not None:
                        if parse_version(a) > parse_version(b):
                            a, b = b, a
                        elif parse_version(a) == parse_version(b):
                            b = None
                    rng_ranges.append(R(a, b))
                advisories[aid] = adv(
                    p,
                    rng_ranges,
                    severity=rng.choice([0, 39, 40, 69, 70, 89, 90, 100]),
                    exploited=rng.choice([None, rng.randint(0, 20)]),
                )
            exposures = []
            for did, run in running.items():
                for p, cur in run.items():
                    for aid, a in advisories.items():
                        if a["package"] != p:
                            continue
                        if not _contains(a["ranges"], cur):
                            continue
                        if rng.random() < 0.6:
                            opened = rng.randint(0, 20)
                            exposures.append(
                                exp(
                                    did,
                                    aid,
                                    p,
                                    cur,
                                    opened=opened,
                                    fix_by=opened + fix_window(a["severity"]),
                                )
                            )
            s = snap(
                day=rng.randint(0, 40),
                slots=rng.choice([0, 1, 2, 3, 5, 10]),
                deployments=deployments,
                running=running,
                releases=releases,
                advisories=advisories,
                exposures=exposures,
            )
            before = copy.deepcopy(s)
            out = plan(s)
            self.assertEqual(s, before)
            validate_plan(s, out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
