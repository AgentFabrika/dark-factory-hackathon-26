"""Read-only owner contact check. Never export message bodies or recipient IDs."""

import argparse
import json
from pathlib import Path

from advance import history, need


def audit(cfg):
    room, owner = cfg["room"], cfg["owner"]
    seats = {v: k for k, v in cfg["ids"].items()}
    need(len(seats) == 4 and owner and owner not in seats, "invalid room binding")
    seen = {}
    dispatches = 0
    flags = []
    for channel in ("text", "attention"):
        for m in history(room, channel):
            need(m["chat_id"] == room, "foreign room")
            kind = m["message_type"]
            if kind == "system":
                continue
            need(kind == channel, "unexpected message type")
            if m["id"] in seen:
                need(seen[m["id"]] == m, "conflicting copies of a message")
                continue
            seen[m["id"]] = m
            sender = m["sender_id"]
            role = seats.get(sender)
            if sender == owner and m["sender_type"] == "User":
                role = "owner"
                if kind == "text":
                    dispatches += 1
                    continue
            need(role and (sender == owner or m["sender_type"] == "Agent"), "unknown sender")
            if kind == "attention":
                question = (m.get("metadata") or {}).get("question")
                issue = (
                    "owner_question"
                    if (isinstance(question, dict) and question.get("recipient_id") == owner)
                    else "other_attention"
                )
            elif owner in (m.get("mention_names") or {}):
                issue = "owner_mention"
            else:
                continue
            flags.append(dict(time=m["inserted_at"], role=role, issue=issue))
    flags.sort(key=lambda x: x["time"])
    return dict(owner_texts=dispatches, flags=flags, review_required=dispatches != 1 or bool(flags))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    result = audit(json.loads(parser.parse_args().config.read_text()))
    print(json.dumps(result, indent=2))
    raise SystemExit(1 if result["review_required"] else 0)
