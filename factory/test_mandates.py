"""Offline checks for the four role documents. The receipt tool owns the verbs."""
from pathlib import Path
import re
import unittest

import advance


ROOT = Path(__file__).parent / "mandates"
SECTIONS = (
    "Ground rules", "What you own", "How you take work", "How you hand work off",
    "What makes you reject or escalate", "How you report evidence", "Before you end your turn",
)
TOOL = "python3 ../../factory/advance.py ../../factory/room.json"


def sections(doc):
    parts = re.split(r"^## (.+)$", doc, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


class Mandates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = {p.stem: p.read_text() for p in ROOT.glob("*.md")}

    def test_roles_runtime_and_order(self):
        self.assertEqual(set(self.docs), {r.lower() for r in advance.ROLES})
        for role in advance.ROLES:
            with self.subTest(role=role):
                doc = self.docs[role.lower()]
                self.assertEqual(doc.splitlines()[:4], [
                    "Harness: OpenCode", "Model: opencode-go/deepseek-v4.1-flash",
                    "Provider: OpenCode Go", "Effort: default",
                ])
                self.assertEqual(re.findall(r"^#{1,2} (.+)$", doc, re.M), [role, *SECTIONS])
                self.assertLessEqual(len(doc.split()), 1800)
                for label in ("Write", "Read", "Never"):
                    self.assertIn("- " + label + ":", sections(doc)["What you own"])
                checks = sections(doc)["Before you end your turn"]
                self.assertIn(len(re.findall(r"^\d+\. ", checks, re.M)), range(3, 6))

    def test_shared_rules(self):
        blocks = {sections(doc).get("Ground rules", "") for doc in self.docs.values()}
        self.assertEqual(len(blocks), 1)
        numbers = re.findall(r"^(\d+)\. ", blocks.pop(), re.M)
        self.assertIn(len(numbers), range(1, 13))
        self.assertEqual(list(map(int, numbers)), list(range(1, len(numbers) + 1)))

    def test_decision_tables(self):
        for role in advance.ROLES:
            with self.subTest(role=role):
                table = sections(self.docs[role.lower()]).get("How you take work", "")
                rows = re.findall(r"^\| ([^|]+) \| ([^|]+) \| ([^|]+) \|$", table, re.M)
                self.assertTrue(rows, "missing decision table")
                self.assertEqual(rows[0], ("You see", "You do", "You post"))
                events = [r[0] for r in rows[1:]]
                self.assertEqual(len(events), len(set(events)))
                # Every role receives every other role's typed handoff.
                required = {k for k, owner in advance.AUTHORS.items() if owner != role}
                required |= {"Blocked", "Nothing new", "Stale revision"}
                if role == "MLFlow":
                    required |= {"Dispatch", "REPAIR", "WAIT_AUTHORS", "WAIT_REVIEW",
                                 "UNCERTAIN", "MOVED", "DONE"}
                else:
                    required |= {"Receipt check", "UNCERTAIN", "MOVED"}
                self.assertFalse(required - set(events), required - set(events))

    def test_receipt_commands_and_examples(self):
        for role in advance.ROLES:
            with self.subTest(role=role):
                doc = self.docs[role.lower()]
                handoff = sections(doc).get("How you hand work off", "")
                verbs = {v for v, seat in advance.AUTHORS.items() if seat == role}
                examples = re.findall(r"^Example ([A-Z]+) evidence$", handoff, re.M)
                self.assertCountEqual(examples, verbs)
                self.assertNotRegex(doc, r"(?m)^V3 ")
                sent = re.findall(r"--post (\S+)", doc)
                if role == "MLFlow":
                    self.assertFalse(sent)
                    self.assertIn(TOOL + " --deliver --watch 900", handoff)
                    self.assertIn(TOOL + " --deliver\n", handoff)
                else:
                    self.assertCountEqual(sent, verbs)
                    self.assertIn(TOOL + " --verify-parts N", doc)
                    self.assertNotIn("--deliver", doc)
                    for verb in verbs:
                        self.assertIn(f"{TOOL} --post {verb} N SHA < ", handoff)
