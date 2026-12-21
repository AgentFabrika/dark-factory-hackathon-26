"""Mandate tests. They enforce docs/superpowers/specs/2026-12-17-mandate-format.md, rules 1-7."""
import json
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
    "conductor.md": ("Conductor", "deepseek-v4.1-flash", "high"),
    "builder.md": ("Builder", "deepseek-v4.1-flash", "high"),
    "optimizer.md": ("Optimizer", "deepseek-v4.1-flash", "high"),
    "verifier.md": ("Verifier", "deepseek-v4.1-flash", "high"),
    "evaluator.md": ("Evaluator", "deepseek-v4.1-flash", "high"),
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
WORD_CEILING = 1810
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

    def test_accept_lists_what_was_not_run(self):
        ex = next(e for v, _t, e, _c in posts(read("verifier.md")) if v == "ACCEPT")
        self.assertIn("Not run:", ex)

    def test_rejections_say_what_the_spec_allows(self):
        for name, verb in (("verifier.md", "REJECT"), ("evaluator.md", "FAIL")):
            ex = [e for v, _t, e, _c in posts(read(name)) if v == verb and e]
            self.assertTrue(any("Allowed:" in e for e in ex), name)

    def test_ui_seats_know_the_browser(self):
        for name in ("verifier.md", "builder.md"):
            self.assertIn("$FACTORY5_BROWSER", read(name), name)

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

    def test_example_seats_match_headers(self):
        seats = json.loads((FACTORY / "seats.example.json").read_text())["seats"]
        for name, (seat, model, effort) in SEATS.items():
            self.assertEqual(seats[seat]["model"], f"opencode-go/{model}", seat)
            self.assertEqual(seats[seat]["effort"], effort, seat)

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

    def test_pass_reaches_the_optimizer(self):
        to = [t for v, t, _e, _c in posts(read("evaluator.md")) if v == "PASS"]
        self.assertEqual(to, [["Conductor", "Builder", "Optimizer"]])

    def test_optimizer_contract_states_the_decision_model(self):
        ex = next(e for v, _t, e, _c in posts(read("optimizer.md")) if v == "CONTRACT")
        for field in ("Unknown:", "Learned over time:", "Committed:"):
            self.assertIn(field, ex)

    def test_optimizer_owns_the_input_snapshot(self):
        self.assertNotIn("yours stands: the Optimizer adapts", read("builder.md"))
        self.assertIn("The Optimizer decides the input snapshot", read("builder.md"))
        self.assertIn("Your input snapshot stands", read("optimizer.md"))

    def test_build_carries_the_claim_for_the_evaluator(self):
        ex = next(e for v, _t, e, _c in posts(read("builder.md")) if v == "BUILD")
        self.assertIn("Claim:", ex)

    def test_rule_nine_allows_the_named_simulator(self):
        for name in SEATS:
            self.assertIn("Exception, wherever it is stored: a simulator the task names. The Optimizer and the "
                          "Evaluator read and run its current and earlier stages, with their own seeds. No code "
                          "copies its constants, schedules or names.",
                          read(name))

    def test_measuring_seats_use_the_named_simulator(self):
        self.assertIn("Compare candidates on full-size ones", read("optimizer.md"))
        self.assertIn("held-out instances from the simulator the task names", read("evaluator.md"))
        self.assertIn("- Simulator: {SIMULATOR}", (FACTORY / "TASK.md").read_text())

    def test_the_simulator_is_not_fitted(self):
        self.assertIn("of other sizes or lengths", read("optimizer.md"))
        self.assertIn("copied from the simulator", read("verifier.md"))
        task = (FACTORY / "TASK.md").read_text()
        self.assertNotIn("not to the evaluation material", task)
        self.assertIn("decides only from what the service has been told", task)

    def test_optimizer_chooses_linked_choices_as_units(self):
        """Run5: sets used only as a fallback cost stage 3 most of its gain, and small instances hid it."""
        text = read("optimizer.md")
        for phrase in ("choose units, not single choices", "Sets are never just a fallback",
                       "they can hide a large gain", "is a candidate, not a bound",
                       "at least two seeds of every variant", "never on one variant",
                       "Rank by mean gain across variants", "worse than the reference on any variant",
                       "ask which choices must be valued together", "bound search by work, never by clock"):
            self.assertIn(phrase, text)

    def test_latency_is_timed_on_the_longest_run(self):
        self.assertIn("the longest run the spec states", read("evaluator.md"))
        self.assertIn("Report the slowest request: one over the limit is a `FAIL`.", read("evaluator.md"))
        self.assertIn("on the longest history the spec allows", read("builder.md"))
        self.assertIn("slowest decision exceeds half the time limit", read("optimizer.md"))

    def test_verifier_leaves_the_objective_to_the_evaluator(self):
        """Run7: the Verifier made 'beat the reference' acceptance item A18 and rejected the reference build."""
        self.assertIn("never make beating the reference an acceptance item", read("verifier.md"))

    def test_time_never_decides_a_pending_verdict(self):
        for name in SEATS:
            self.assertIn("stage 6 h (a sent `FIX` or a build in review still finishes: time never decides a verdict)", read(name))

    def test_handoff_example_has_every_line_the_tool_requires(self):
        from handoff import HANDOFF_LINES
        ex = next(e for v, _t, e, _c in posts(read("optimizer.md"))
                  if v == "BLOCKED" and evidence_prefix(e) == "HANDOFF")
        for key in HANDOFF_LINES:
            self.assertRegex(ex, rf"(?m)^{key} \S")

    def test_optimizer_cannot_hand_off_the_reference_early(self):
        text = read("optimizer.md")
        self.assertNotIn("even if it equals the reference", text)
        self.assertIn("A rejection holds only for its stage.", text)

    def test_evaluator_posts_a_found_fail_before_moving_on(self):
        self.assertIn("first post any `FAIL` you already found on this one", read("evaluator.md"))

    def test_builder_times_the_maximum_volume_before_build(self):
        self.assertIn("time the slowest request there", read("builder.md"))

    def test_kit_placeholder_not_hardcoded(self):
        for name in SEATS:
            text = read(name)
            self.assertIn("<KIT>", text, name)
            self.assertNotIn("/Users/", text, name)


if __name__ == "__main__":
    unittest.main()
