import os
import re
import sys
import unittest
from pathlib import Path

FACTORY = Path(__file__).resolve().parent.parent
MANDATES = FACTORY / "mandates"
REPO = FACTORY.parent
KICKOFF = Path(os.environ.get("KICKOFF") or REPO.parent / "starfield-buildathon-2026").resolve()

SEATS = {
    "conductor.md": ("deepseek-v4-pro", "high"),
    "builder.md": ("deepseek-v4.1-flash", "medium"),
    "optimizer.md": ("deepseek-v4.1-flash", "medium"),
    "verifier.md": ("deepseek-v4-pro", "high"),
    "evaluator.md": ("deepseek-v4.1-flash", "medium"),
}
BANNED = ["exposure", "advisory", "deployment", "patch", "quarter", "upgrade", "release", "scan"]
PHRASES = ["handoff.py post", "ledger", "never ask the human", "end your turn"]
WORD_CAP = 700


def read(name):
    return (MANDATES / name).read_text(encoding="utf-8")


class MandateTests(unittest.TestCase):
    def test_five_files(self):
        found = sorted(p.name for p in MANDATES.glob("*") if p.is_file())
        self.assertEqual(found, sorted(SEATS))

    def test_headers(self):
        for name, (model, effort) in SEATS.items():
            lines = read(name).splitlines()
            self.assertRegex(lines[0], r"^Harness: OpenCode$", name)
            self.assertRegex(
                lines[1], r"^Model: opencode-go/(deepseek-v4-pro|deepseek-v4\.1-flash)$", name)
            self.assertEqual(lines[1], f"Model: opencode-go/{model}", name)
            self.assertRegex(lines[2], r"^Provider: OpenCode Go$", name)
            self.assertRegex(lines[3], r"^Effort: (high|medium|max)$", name)
            self.assertEqual(lines[3], f"Effort: {effort}", name)

    def test_no_track_vocabulary(self):
        sys.path.insert(0, str(KICKOFF))
        try:
            from harness.vocabulary import for_track, terms_in
        finally:
            sys.path.remove(str(KICKOFF))
        banned = set(for_track("exposure"))
        self.assertTrue(banned, "vocabulary for the exposure track did not load")
        for name in SEATS:
            for n, line in enumerate(read(name).splitlines(), 1):
                for _kind, term in terms_in(line):
                    self.assertNotIn(term, banned, f"{name}:{n} {term}")

    def test_no_track_words(self):
        pattern = re.compile(r"\b(" + "|".join(BANNED) + r")\b", re.IGNORECASE)
        for name in SEATS:
            for n, line in enumerate(read(name).splitlines(), 1):
                self.assertIsNone(pattern.search(line), f"{name}:{n} {line}")

    def test_shared_rules_present(self):
        for name in SEATS:
            text = read(name)
            for phrase in PHRASES:
                self.assertIn(phrase, text, f"{name} lacks {phrase!r}")

    def test_kit_placeholder_not_hardcoded(self):
        for name in SEATS:
            text = read(name)
            self.assertIn("<KIT>", text, name)
            self.assertNotIn("/Users/", text, name)

    def test_clone_repost_and_exit3_rules(self):
        for name in SEATS:
            text = read(name)
            for phrase in ("private/<seat>/repo", "band room messages", "(REPOST)",
                           "Optimizer and Conductor edit and commit in `<RESULT>`"):
                self.assertIn(phrase, text, f"{name} lacks {phrase!r}")

    def test_conductor_actions(self):
        text = read("conductor.md")
        for phrase in ("WAIT_CONTRACTS", "NUDGE:", "FIX:", "CLOSE:", "SHIP_BEST:", "NEXT_STAGE",
                       "nothing ACCEPTed", "DECISION", "FIX sent for", "Stage started"):
            self.assertIn(phrase, text, phrase)

    def test_verifier_does_not_own_differential_check(self):
        self.assertNotIn("Differential", read("verifier.md"))

    def test_ledger_template_has_stage_started(self):
        self.assertIn("Stage started", (FACTORY / "ledger-template.md").read_text())

    def test_optimizer_commits_in_result(self):
        self.assertIn("in `<RESULT>`. Post `BLOCKED` with that `<RESULT>` commit sha", read("optimizer.md"))

    def test_word_cap(self):
        for name in SEATS:
            self.assertLessEqual(len(read(name).split()), WORD_CAP, name)


if __name__ == "__main__":
    unittest.main()
