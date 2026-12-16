"""Operator checks against synthetic room channels. No access to live peers."""

import json
from unittest import TestCase
from unittest.mock import patch

from audit import audit


class Contact(TestCase):
    cfg = dict(room="room", owner="person", ids=dict(A="1", B="2", C="3", D="4"))
    dispatch = dict(
        chat_id="room",
        id="1",
        message_type="text",
        sender_type="User",
        sender_id="person",
        inserted_at="01",
        content="private",
    )
    agent = dict(dispatch, sender_id="1", sender_type="Agent", id="2", inserted_at="02")
    question = dict(
        agent,
        id="3",
        inserted_at="03",
        message_type="attention",
        metadata={"question": {"recipient_id": "person", "prompt": "private"}},
    )

    def inspect(self, texts, alerts):
        def read(*args):
            self.assertEqual(args[:4], ("band", "room", "messages", "room"))
            channel = args[5]
            self.assertIn(channel, ("text", "attention"))
            pages = texts if channel == "text" else alerts
            i = int(args[-1]) if "--cursor" in args else 0
            return json.dumps(
                dict(messages=pages[i], has_more=i + 1 < len(pages), next_cursor=str(i + 1))
            )

        with patch("advance.command", read):
            return audit(self.cfg)

    def test_empty_attention(self):
        self.assertFalse(self.inspect([[self.dispatch, self.agent]], [[]])["review_required"])

    def test_one_dispatch_still_exposes_question_across_pages(self):
        r = self.inspect([[self.dispatch]], [[], [self.question], [self.question]])
        self.assertEqual(r["flags"], [dict(issue="owner_question", role="A", time="03")])
        self.assertTrue(r["review_required"])
        for word in ("private", "person", "prompt"):
            self.assertNotIn(word, json.dumps(r))

    def test_attention_cannot_be_counted_as_owner_answer(self):
        r = self.inspect([[self.dispatch]], [[dict(self.question, metadata=None)]])
        self.assertEqual(r["owner_texts"], 1)
        self.assertEqual(r["flags"][0]["issue"], "other_attention")

    def test_mention_is_not_a_question(self):
        r = self.inspect([[self.dispatch, dict(self.agent, mention_names={"person": "x"})]], [[]])
        self.assertEqual(r["flags"][0]["issue"], "owner_mention")
        self.assertTrue(r["review_required"])

    def test_owner_count(self):
        for rows in ([], [self.dispatch, dict(self.dispatch, id="x")]):
            self.assertTrue(self.inspect([rows], [[]])["review_required"])

    def test_fail_closed(self):
        for row in (
            dict(self.question, chat_id="other"),
            dict(self.question, sender_id="other"),
            dict(self.question, metadata={}),
        ):
            with self.assertRaises(ValueError):
                self.inspect([[self.dispatch]], [[self.question, row]])
