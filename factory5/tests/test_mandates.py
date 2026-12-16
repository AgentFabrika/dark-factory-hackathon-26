"""Mandate tests. They enforce docs/superpowers/specs/2026-12-17-mandate-format.md, rules 1-7."""
import os
import re
import sys
import unittest
from pathlib import Path

FACTORY = Path(__file__).resolve().parent.parent
MANDATES = FACTORY / "mandates"
REPO = FACTORY.parent
KICKOFF = Path(os.environ.get("KICKOFF") or REPO.parent / "starfield-buildathon-2026").resolve()

sys.path.insert(0, str(FACTORY))
from handoff import _ROLES, CONTRACT_SEATS, VERBS  # noqa: E402  single source for the role map

SEATS = {
    "conductor.md": ("Conductor", "deepseek-v4-pro", "high"),
    "builder.md": ("Builder", "deepseek-v4.1-flash", "medium"),
    "optimizer.md": ("Optimizer", "deepseek-v4.1-flash", "medium"),
    "verifier.md": ("Verifier", "deepseek-v4-pro", "high"),
    "evaluator.md": ("Evaluator", "deepseek-v4.1-flash", "medium"),
}
SEAT_NAMES = [s for s, _m, _e in SEATS.values()]
PEERS = tuple(CONTRACT_SEATS)
HEADINGS = [
    "## Ground rules",
    "## What you own",
    "## How you take work",
    "## How you hand work off",
    "## What makes you reject or escalate",
    "## How you report evidence",
    "## Before you end your turn",
]
BANNED = ["exposure", "advisory", "deployment", "patch", "quarter", "upgrade", "release", "scan"]
PHRASES = ["handoff.py post", "ledger", "never ask the human", "end your turn"]
WORD_CEILING = 1800
MAX_GROUND_RULES = 12
# Matches `python3 <KIT>/handoff.py post ...` written as one inline code span.
POST_RE = re.compile(r"`python3 <KIT>/handoff\.py post ([^`]*)`")
FENCE_RE = re.compile(r"^```text\n(.*?)^```$", re.MULTILINE | re.DOTALL)


def read(name):
    return (MANDATES / name).read_text(encoding="utf-8")


def section(text, heading):
    start = text.index(heading + "\n") + len(heading) + 1
    nxt = text.find("\n## ", start)
    return text[start:] if nxt == -1 else text[start:nxt + 1]


def table_rows(text):
    """First cells of the decision table in `## How you take work` (header and rule rows dropped)."""
    rows = []
    for ln in section(text, "## How you take work").splitlines():
        if not ln.startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if cells[0] == "You see" or set(cells[0]) <= set("-: "):
            continue
        rows.append(cells)
    return rows


def recipients(to_arg):
    named = [s for s in SEAT_NAMES if s in to_arg]
    return named or list(PEERS)  # a bare placeholder such as `<Seat>` can be any peer


def posts(text):
    """(verb, recipients, example) for every post command, paired with the next ```text block."""
    out = []
    for m in POST_RE.finditer(text):
        verb = re.search(r"--verb (\S+)", m.group(1)).group(1)
        if verb not in VERBS:
            continue  # the generic `--verb <VERB>` template in the ground rules
        to = re.search(r"--to (.+)$", m.group(1)).group(1)
        fence = FENCE_RE.search(text, m.end())
        out.append((verb, recipients(to), fence.group(1) if fence else None, m.group(0)))
    return out


def evidence_prefix(example):
    lines = example.splitlines()
    body = [ln for ln in lines[1:] if ln.strip() and not ln.startswith("@[[")]
    return body[0].split()[0] if body else None


class MandateTests(unittest.TestCase):
    def test_five_files(self):
        found = sorted(p.name for p in MANDATES.glob("*") if p.is_file())
        self.assertEqual(found, sorted(SEATS))

    # Rule 1
    def test_headers(self):
        for name, (seat, model, effort) in SEATS.items():
            lines = read(name).splitlines()
            self.assertEqual(lines[0], "Harness: OpenCode", name)
            self.assertEqual(lines[1], f"Model: opencode-go/{model}", name)
            self.assertEqual(lines[2], "Provider: OpenCode Go", name)
            self.assertEqual(lines[3], f"Effort: {effort}", name)
            self.assertEqual(lines[4], "", name)
            self.assertEqual(lines[5], f"# {seat}", name)

    # Rule 2
    def test_sections_in_order(self):
        for name in SEATS:
            found = [ln for ln in read(name).splitlines() if ln.startswith("## ")]
            self.assertEqual(found, HEADINGS, name)

    # Rule 3
    def test_ground_rules_shared_and_capped(self):
        blocks = {name: section(read(name), "## Ground rules") for name in SEATS}
        first = blocks["conductor.md"]
        for name, block in blocks.items():
            self.assertEqual(block, first, f"{name} ground rules differ from conductor.md")
        rules = [ln for ln in first.splitlines() if ln.strip()]
        self.assertTrue(rules)
        self.assertLessEqual(len(rules), MAX_GROUND_RULES)
        for i, ln in enumerate(rules, 1):
            self.assertTrue(ln.startswith(f"{i}. "), f"ground rule {i} is not numbered: {ln}")

    # Rule 4
    def test_verbs_posted_only_by_permitted_seats(self):
        for name, (seat, _m, _e) in SEATS.items():
            found = posts(read(name))
            self.assertTrue(found, f"{name} has no post command")
            for verb, _to, _ex, cmd in found:
                allowed = _ROLES.get(verb, tuple(SEAT_NAMES))
                self.assertIn(seat, allowed, f"{name} posts {verb}: {cmd}")

    def test_every_post_has_a_matching_example(self):
        for name in SEATS:
            for verb, _to, example, cmd in posts(section(read(name), "## How you hand work off")):
                self.assertIsNotNone(example, f"{name}: no example after {cmd}")
                self.assertTrue(example.startswith(f"{verb} stage=<N> sha="), f"{name}: {cmd}")
                self.assertRegex(example.splitlines()[1], r"^@\[\[<agent-uuid>\]\]", f"{name}: {cmd}")

    def test_examples_use_placeholders_not_real_data(self):
        real = re.compile(r"\b[0-9a-f]{40}\b|\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
        for name in SEATS:
            self.assertIsNone(real.search(read(name)), name)

    # Rule 5, plus the same check for every verb a mandate sends to a seat
    def test_every_record_sent_has_a_row_at_the_recipient(self):
        rows = {seat: [r[0] for r in table_rows(read(name))] for name, (seat, _m, _e) in SEATS.items()}
        for name, (sender, _m, _e) in SEATS.items():
            for verb, to, example, cmd in posts(read(name)):
                for seat in to:
                    if seat == sender:
                        continue
                    if verb == "BLOCKED":
                        prefix = evidence_prefix(example)
                        self.assertIsNotNone(prefix, f"{name}: {cmd}")
                        hits = [r for r in rows[seat] if "`BLOCKED`" in r and f"`{prefix}`" in r]
                        self.assertEqual(len(hits), 1, f"{seat} needs one row for BLOCKED {prefix} from {name}")
                    else:
                        hits = [r for r in rows[seat] if f"`{verb}`" in r and "`BLOCKED`" not in r]
                        self.assertTrue(hits, f"{seat} has no row for {verb} from {name}")

    def test_blocked_prefixes_covered(self):
        prefixes = {}
        for name in SEATS:
            for verb, to, example, _cmd in posts(read(name)):
                if verb == "BLOCKED":
                    prefixes.setdefault(evidence_prefix(example), set()).update(to)
        for p in ("FIX", "HANDOFF", "DECISION", "NUDGED", "STUCK"):
            self.assertIn(p, prefixes, f"no mandate sends BLOCKED {p}")

    def test_conductor_is_woken_by_contract_handoff_and_mismatch(self):
        for name in SEATS:
            for verb, to, example, cmd in posts(read(name)):
                if verb == "CONTRACT" or (verb == "BLOCKED" and evidence_prefix(example) in ("HANDOFF", "MISMATCH")):
                    self.assertIn("Conductor", to, f"{name}: {cmd}")

    def test_conductor_bounded_wait(self):
        text = read("conductor.md")
        self.assertIn("python3 <KIT>/handoff.py wait --room <ROOM>", text)
        self.assertNotIn("band inbox", text)
        self.assertIn("ended your turn only after writing `outcome: all stages closed`", text)
        self.assertIn("unless your mandate gives a bounded wait", text)

    def test_no_optional_brackets_in_commands(self):
        for name in SEATS:
            for m in POST_RE.finditer(read(name)):
                self.assertNotIn("[,", m.group(0).split("--to", 1)[1], f"{name}: {m.group(0)}")

    def test_nothing_new_row(self):
        for name in SEATS:
            hits = [r for r in table_rows(read(name)) if "Nothing new" in r[0]]
            self.assertEqual(len(hits), 1, name)
            for cells in table_rows(read(name)):
                self.assertEqual(len(cells), 3, f"{name}: {cells}")

    def test_before_you_end_your_turn_has_three_to_five_checks(self):
        for name in SEATS:
            items = [ln for ln in section(read(name), "## Before you end your turn").splitlines()
                     if re.match(r"^(\d+\.|-) ", ln)]
            self.assertTrue(3 <= len(items) <= 5, f"{name}: {len(items)} checks")

    # Rule 6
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

    # Rule 7
    def test_word_ceiling(self):
        for name in SEATS:
            self.assertLessEqual(len(read(name).split()), WORD_CEILING, name)

    # Phrase checks kept from the first two review rounds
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
        for phrase in ("WAIT_CONTRACTS", "WAIT_BUILD", "WAIT_VERDICTS", "NUDGE:", "FIX:", "CLOSE:",
                       "SHIP_BEST:", "NEXT_STAGE", "nothing ACCEPTed", "DECISION", "FIX sent for",
                       "Stage started", "never use `--sha none`"):
            self.assertIn(phrase, text, phrase)

    def test_conductor_handles_ship_best_none(self):
        rows = [r for r in table_rows(read("conductor.md")) if "SHIP_BEST:none" in r[0]]
        self.assertEqual(len(rows), 1)
        self.assertIn("nothing ACCEPTed", rows[0][1])

    def test_verifier_does_not_own_differential_check(self):
        self.assertNotIn("Differential", read("verifier.md"))
        self.assertNotIn("differential", read("verifier.md"))

    def test_ledger_template_has_stage_started(self):
        self.assertIn("Stage started", (FACTORY / "ledger-template.md").read_text())

    def test_optimizer_commits_in_result(self):
        self.assertIn("in `<RESULT>`. Post `BLOCKED` with that `<RESULT>` commit sha", read("optimizer.md"))


if __name__ == "__main__":
    unittest.main()
