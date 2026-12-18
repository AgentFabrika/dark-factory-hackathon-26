"""Small deterministic checks on the archived reference paths for issue #19.

Use both implementations on constructed states. No servers, private keys, models,
containers or scored quarters. The hand-derived expectations also check the parts
of the service shared by the two implementations.
"""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


ARCHIVE = Path(__file__).resolve().parents[2] / "runs/traces/factory5/cold-start"


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class StartingPolicy(unittest.TestCase):
    def policies(self, stage):
        folder = ARCHIVE / f"stage-{stage}"
        external = load(folder / "reference.py")
        planner = load(folder / "source/planner.py")
        return external.choose, planner

    def test_stage_one_tie_and_oldest_fix(self):
        external, planner = self.policies(1)
        state = {
            "deployments": [
                dict(deployment_id=k, criticality=1, windows=[0],
                     packages=[dict(package="lib", version="1.0.0")]) for k in "ba"
            ],
            "advisories": [dict(package="lib", advisory_id="c", severity=60,
                                ranges=[dict(introduced=None, fixed="2.0.0")])],
            "releases": [dict(package="lib", version=v) for v in ("3.0.0", "2.0.0", "1.0.0")],
            "exposures": [dict(deployment_id=k, advisory_id="c", package="lib",
                               version="1.0.0", fix_by=90) for k in "ba"],
        }
        expected = [dict(deployment_id="a", package="lib", version="2.0.0")]
        self.assertEqual(external(0, 1, state), expected)
        self.assertEqual(planner.choose(0, 1, state, reference=True), expected)

    def check_capacity(self, stage, eco, day, accepted, expected):
        external, planner = self.policies(stage)
        with tempfile.TemporaryDirectory() as data:
            with patch.dict(os.environ, EXPOSURE_DATA_DIR=data), patch.dict("sys.modules", planner=planner):
                app = load(ARCHIVE / f"stage-{stage}/source/app.py")
            try:
                versions = ("1.0.0", "2.0.0", "3.0.0")
                state = dict(
                    adv={"c": dict(severity=60, exploited_day=None, ecosystem=eco, package="lib",
                                   ranges=[dict(introduced=None, fixed="2.0.0")])},
                    rel={(eco, "lib", app.ver(v, eco)): dict(version=v, requires=[]) for v in versions},
                    deps={k: dict(criticality=1, windows=[0, 1]) for k in "ab"},
                    installed={k: {(eco, "lib"): "1.0.0"} for k in "ab"},
                    exp={(k, "c"): 0 for k in "ab"}, yanks=set(), freezes=[],
                    acceptances={("a", "c"): 7} if accepted else {},
                )

                def inputs():
                    if stage == 2:
                        return dict(options=app.options(state, day))
                    return app.plan_state(state, day, 1)

                want = [dict(deployment_id=k, ecosystem=eco, package="lib",
                             version="2.0.0") for k in expected]
                self.assertEqual(external(day, 1, inputs()), want)
                self.assertEqual(planner.choose(day, 1, inputs(), reference=True), want)
            finally:
                app.db.close()

    def test_shared_and_nonshared_capacity(self):
        for stage in (2, 3, 4):
            for eco, expected in (("plain", "a"), ("wren", "ab")):
                with self.subTest(stage=stage, ecosystem=eco):
                    self.check_capacity(stage, eco, 7, False, expected)

    def test_stage_four_shared_capacity_through_expiry(self):
        self.check_capacity(4, "wren", 7, True, "b")
        self.check_capacity(4, "wren", 8, True, "ab")
