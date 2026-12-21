#!/bin/sh
# Show new room records as they arrive. Read-only: it only runs `band room messages`.
# Usage: sh factory5/watch.sh <ROOM> [seconds between reads, default 20]
# Stop with Ctrl-C. Seat names come from factory5/seats.json when it exists.
set -eu
ROOM=${1:?usage: watch.sh <ROOM> [seconds]}
EVERY=${2:-20}
KIT=$(cd "$(dirname "$0")" && pwd)
SEEN=$(mktemp)
trap 'rm -f "$SEEN"' EXIT

while :; do
  band room messages "$ROOM" --type text --json 2>&1 | python3 -c '
import json, sys
from datetime import datetime
seats_file, seen_file = sys.argv[1], sys.argv[2]
names = {}
try:
    for name, s in json.load(open(seats_file))["seats"].items():
        names[s["id"]] = name
except Exception:
    pass
raw = sys.stdin.read()
try:
    data = json.loads(raw)
except ValueError:
    print("(could not read the room: %s)" % " ".join(raw.split())[:200]); sys.exit(0)

def find_list(o):
    if isinstance(o, list) and (not o or isinstance(o[0], dict)):
        return o
    if isinstance(o, dict):
        for k in ("messages", "data", "items"):
            if k in o:
                r = find_list(o[k])
                if r is not None:
                    return r
    return None

msgs = find_list(data)
if msgs is None:
    print("(unexpected room output, keys: %s)" % (sorted(data) if isinstance(data, dict) else type(data).__name__)); sys.exit(0)
seen = set(open(seen_file).read().split("\n"))
new = []
for m in sorted(msgs, key=lambda m: str(m.get("inserted_at", ""))):
    key = str(m.get("id") or (m.get("sender_id"), m.get("inserted_at"), str(m.get("content", ""))[:60]))
    if key in seen:
        continue
    new.append(key)
    sender = m.get("sender_id")
    who = names.get(sender, "you/other" if sender else "?")
    lines = [l for l in str(m.get("content", "")).splitlines() if l.strip()]
    head = lines[0] if lines else ""
    ev = next((l for l in lines[1:] if not l.lstrip().startswith("@[[")), "")
    t = str(m.get("inserted_at", ""))[11:19]
    print("%s  %-9s %s%s" % (t, who, head[:90], ("  | " + ev[:90]) if ev else ""))
with open(seen_file, "a") as f:
    for k in new:
        f.write(k + "\n")
' "$KIT/seats.json" "$SEEN" || echo "(watch: read failed)"
  sleep "$EVERY"
done
