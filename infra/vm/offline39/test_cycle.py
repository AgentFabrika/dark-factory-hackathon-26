"""No model, runner or external connection. Exercise the relay against a disposable Git history."""

import contextlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import authors
import cycle
import gates
import prep
import turn
from gates import git, save


class Relay(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = Path(d.name)
        root = p / "test"
        repo = root / "band-work/result"
        kit = root / "factory"
        for v in [
            p / "turns",
            p / "records",
            repo,
            kit,
            *[root / "band-work" / r for r in prep.ROLES],
        ]:
            v.mkdir(exist_ok=True, parents=True)
        self.op = p
        self.repo = repo
        self.root = root
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        for module in (prep, turn, authors, gates, cycle):
            for k, v in {
                "OP": p,
                "ROOT": root,
                "REPO": repo,
                "TRACE": p / "records",
                "KIT": kit,
            }.items():
                if hasattr(module, k):
                    self.stack.enter_context(patch.object(module, k, v))
        git(repo, "init", "-qb", "main")
        git(
            repo,
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "--allow-empty",
            "-qm",
            "empty",
        )
        (p / "starter").write_text(gates.head())
        self.stack.enter_context(
            patch.object(cycle, "spec", lambda n: "brief " + str(n))
        )
        self.stack.enter_context(patch.object(cycle, "plan", lambda n: "contract"))
        self.stack.enter_context(patch.object(cycle, "precheck", lambda n: "precheck"))
        self.stack.enter_context(patch.object(authors, "ask", self.author))
        self.stack.enter_context(patch.object(cycle, "instructions", self.answer))
        self.stack.enter_context(patch.object(cycle, "check", self.smoke))
        self.reject = 0

    def author(self, key, role, n, *args):
        d = turn.work(role) / f"stage-{n}"
        for fn in (
            ["Dockerfile", "RUN.md", "app.py"] if role == "core" else ["planner.py"]
        ):
            (d / fn).write_text("unit test " + key)
        return "local test"

    def answer(self, key, role, n, *args):
        if role == "proof" and self.reject > 0:
            self.reject -= 1
            return "REJECT"
        return dict(proof="ACCEPT", core="BUILD", flow="CLOSE", tune="MEASURE")[role]

    def smoke(self, n, rev):
        c = dict(
            collected=1,
            passed=1,
            failed=0,
            errors=0,
            skipped=0,
            leaks=0,
            fabrications=0,
            xfailed=0,
            deselected=0,
        )
        out = self.root / "proof" / f"{n}-{rev}"
        out.mkdir(parents=True, exist_ok=True)
        stages = {str(i): "pass" for i in range(1, n + 1)}
        r = dict(
            ready=True,
            track="exposure",
            revision=rev,
            schema_version=2,
            mode="isolated",
            state="completed",
            implementation_stage=str(n),
            claimed_stage=str(n),
            share=1.0,
            overshoot=None,
            stages=stages,
            checks={i: c for i in stages},
        )
        save(out / "report.json", r)
        return r

    def test_repair_four_stages_resume(self):
        self.reject = 1
        frozen = {}
        for n in range(1, 5):
            frozen[n] = cycle.run_stage(n, frozen)
        self.assertTrue((self.op / "records/s1-r0-repair.json").exists())
        self.assertTrue((self.op / "records/s1-r1-build.json").exists())
        old = gates.head()
        for n in range(1, 5):
            self.assertEqual(cycle.run_stage(n, {}), frozen[n])
        self.assertEqual(old, gates.head())
        self.assertEqual(len([x for x in cycle.read_events() if x[0] == "CLOSE"]), 4)

    def test_rejections_cannot_be_overridden_by_flow(self):
        self.reject = 3
        with self.assertRaisesRegex(RuntimeError, "repairs exhausted"):
            cycle.run_stage(1, {})
        self.assertFalse((self.op / "records/s1-verified.json").exists())
        self.assertFalse((self.root / "factory/stage-2.md").exists())

    def test_older_tree_stays_frozen(self):
        first = cycle.run_stage(1, {})
        (self.repo / "stage-1/app.py").write_text("changed")
        with self.assertRaises(ValueError):
            cycle.run_stage(2, {1: first})

    def test_symlink(self):
        d = turn.work("core") / "stage-1"
        d.mkdir()
        (d / "dummy").symlink_to(self.op / "starter")
        with self.assertRaises(ValueError):
            gates.integration("bad", "core", 1)


class Cutoff(unittest.TestCase):
    def test_short_retry_is_narrow(self):
        self.assertFalse(turn.compact_retry([]))
        self.assertTrue(turn.compact_retry(["length"]))
        self.assertTrue(turn.compact_retry(["length", "length"]))
        self.assertFalse(turn.compact_retry(["error", "length"]))
        self.assertFalse(turn.compact_retry(["length", "timeout"]))
        self.assertFalse(turn.compact_retry(["length"] * 3))

    def test_cutoff_never_counts_as_delivery(self):
        self.assertFalse(turn.delivered("BUILD", "length", 0, []))
        self.assertFalse(turn.delivered("", "stop", 0, []))
        self.assertFalse(turn.delivered("BUILD", "stop", 1, []))
        self.assertTrue(turn.delivered("BUILD", "stop", 0, []))


if __name__ == "__main__":
    unittest.main()
