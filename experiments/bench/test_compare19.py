"""Synthetic reports only. No private keys, workloads or service connections."""
import json
import unittest
from copy import deepcopy

from .compare19 import PROFILES, compare


class Comparison(unittest.TestCase):
    def setUp(self):
        self.keys = [str(n) * 64 for n in range(1, 5)]
        self.left = []
        for n, profiles in enumerate(PROFILES, 1):
            score = n * 10
            self.left.append(dict(stage=n, key_sha256=self.keys[n-1],
                quarters=[dict(profile=p, start_loss=100, loss=100-score, score=score,
                               calls=12, slowest_seconds=.4) for p in profiles],
                per_profile={p or "all": score for p in profiles},
                estimated_stage_score=score, broken_quarters=0, slowest_seconds=.4))
        self.right = deepcopy(self.left)

    def test_weight_by_stage_and_keep_broken_and_regressing_profiles(self):
        report = self.left[3]
        report["quarters"][2].update(loss=64, score=36)
        report["quarters"][3].update(loss=None, score=0, broke="private diagnostic")
        report.update(broken_quarters=1, estimated_stage_score=29)
        report["per_profile"].update(staggered=36, interrupted=0)
        result = compare(self.keys, self.left, self.right)
        self.assertEqual(result["weighted_estimates"], dict(ata=25.6, irem=30))
        self.assertEqual(result["stages"][3]["ata_worse_or_broken_vs_completed_irem"],
                         dict(staggered=1, interrupted=1))
        for key in ("private diagnostic", "start_loss", '"quarters"'):
            self.assertNotIn(key, json.dumps(result))

    def test_mismatched_arms_and_uncommitted_keys_fail_closed(self):
        for mutate in (lambda r: r.pop(), lambda r: r.reverse(),
                       lambda r: r[3]["quarters"].pop(),
                       lambda r: r[2]["quarters"].reverse(),
                       lambda r: r[0]["quarters"][0].update(start_loss=99),
                       lambda r: r[1]["quarters"][0].update(loss=None),
                       lambda r: r[3]["quarters"][0].update(profile="interrupted"),
                       lambda r: r[3]["quarters"][0].update(slowest_seconds=1.2),
                       lambda r: r[1].update(broken_quarters=1),
                       lambda r: r[0].update(estimated_stage_score=12)):
            other = deepcopy(self.right)
            mutate(other)
            with self.assertRaises(ValueError):
                compare(self.keys, self.left, other)
        with self.assertRaises(ValueError):
            compare(self.keys[::-1], self.left, self.right)
