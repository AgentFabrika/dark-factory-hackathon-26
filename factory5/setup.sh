#!/bin/sh
# Create the five Band agents, install their mandates, and prepare the workspace.
# Usage: setup.sh <WORKSPACE>
# After a failure: delete the created agents in Band Desktop, remove seats.json, rerun.
set -eu

KIT=$(cd "$(dirname "$0")" && pwd)
PY=${PYTHON:-python3}
SEATS="Conductor Builder Optimizer Verifier Evaluator"
TEAM="Five-seat factory"
EXAMPLE="$KIT/seats.example.json"
SEATS_JSON="$KIT/seats.json"

usage() { echo "usage: $0 <WORKSPACE>" >&2; exit 1; }

[ $# -eq 1 ] && [ "${1#-}" = "$1" ] || usage
WS=$1
case "$WS" in /*) ;; *) WS="$PWD/$WS" ;; esac
WS=${WS%/}
RESULT="$WS/band-work/result"

# field <Seat> <key> reads seats.example.json
field() {
  "$PY" -c 'import json,sys; print(json.load(open(sys.argv[1]))["seats"][sys.argv[2]][sys.argv[3]])' \
    "$EXAMPLE" "$1" "$2"
}

if [ -e "$SEATS_JSON" ]; then
  echo "refusing: $SEATS_JSON already exists. Delete the agents it lists in Band Desktop, remove it, rerun." >&2
  exit 1
fi

# workspace
mkdir -p "$RESULT"
if [ ! -d "$RESULT/.git" ]; then
  git -C "$RESULT" init -q
  : > "$RESULT/.gitkeep"
  git -C "$RESULT" add .gitkeep
  git -C "$RESULT" \
    -c user.name="${FACTORY5_GIT_NAME:-factory5}" \
    -c user.email="${FACTORY5_GIT_EMAIL:-factory5@localhost}" \
    -c commit.gpgsign=false \
    commit -q -m "chore: initial commit"
fi
for d in conductor builder optimizer verifier evaluator; do
  mkdir -p "$WS/band-work/private/$d"
  chmod 700 "$WS/band-work/private/$d"
done

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
: > "$TMP/created"   # lines: Seat<TAB>id<TAB>handle

report_created() {
  echo "Agents created so far:" >&2
  cat "$TMP/created" >&2
  echo "Delete these agents in Band Desktop, remove $SEATS_JSON and rerun." >&2
}

# 1. create the five agents
for s in $SEATS; do
  if ! out=$(band agent create --transport opencode \
        --runtime-model "$(field "$s" model)" --runtime-effort "$(field "$s" effort)" \
        --name "$s" --cwd "$RESULT" --json); then
    echo "band agent create failed for $s" >&2
    report_created
    exit 1
  fi
  if ! pair=$(printf '%s' "$out" | "$PY" -c '
import json, sys
d = json.load(sys.stdin)
def pick(o):
    if not isinstance(o, dict):
        return None
    i = next((o[k] for k in ("id", "agent_id", "uuid") if o.get(k)), None)
    if i and o.get("handle"):
        return i, o["handle"]
    for k in ("data", "agent"):
        r = pick(o.get(k))
        if r:
            return r
r = pick(d)
if not r:
    sys.exit(1)
print("%s\t%s" % r)
'); then
    echo "cannot read id and handle from band agent create output for $s: $out" >&2
    report_created
    exit 1
  fi
  printf '%s\t%s\n' "$s" "$pair" >> "$TMP/created"
done

# 2. record seats.json (only after all five creates succeeded)
"$PY" -c '
import json, sys
ex = json.load(open(sys.argv[1]))["seats"]
seats = {}
for line in open(sys.argv[2]):
    seat, i, h = line.rstrip("\n").split("\t")
    seats[seat] = {"handle": h, "id": i, "model": ex[seat]["model"], "effort": ex[seat]["effort"]}
with open(sys.argv[3], "w") as f:
    json.dump({"room": None, "seats": seats}, f, indent=2)
    f.write("\n")
' "$EXAMPLE" "$TMP/created" "$SEATS_JSON"
echo "wrote $SEATS_JSON"

# 3. install a copy of each mandate (stdin, not live-linked)
while IFS='	' read -r seat id handle; do
  lower=$(printf '%s' "$seat" | tr 'A-Z' 'a-z')
  if ! "$PY" -c '
import sys
t = open(sys.argv[1]).read()
t = t.replace("<RESULT>", sys.argv[3] + "/band-work/result")
t = t.replace("<KIT>", sys.argv[2]).replace("<WORKSPACE>", sys.argv[3])
sys.stdout.write(t)
' "$KIT/mandates/$lower.md" "$KIT" "$WS" > "$TMP/$lower.md" || [ ! -s "$TMP/$lower.md" ]; then
    echo "cannot render mandate for $seat from $KIT/mandates/$lower.md (missing or empty)" >&2
    report_created
    exit 1
  fi
  if ! band agent instructions set --as "$handle" --instructions-stdin < "$TMP/$lower.md"; then
    echo "band agent instructions set failed for $seat" >&2
    report_created
    exit 1
  fi
done < "$TMP/created"

# 4. team
set -- team create "$TEAM"
while IFS='	' read -r seat id handle; do set -- "$@" --agent "$id"; done < "$TMP/created"
if ! err=$(band "$@" 2>&1); then
  echo "band team create failed: $err" >&2
  report_created
  exit 1
fi

cat <<MSG

Setup done. Post-setup checklist (manual, in Band Desktop; nothing was sent):
  1. For each seat ($SEATS): grant room-text-history read, peer messaging and files outside the workspace.
  2. Set a separate Git author identity for each seat.
  3. Create the room, then run:
       band team add --room <ROOM> "$TEAM"
  4. Write the room id into $SEATS_JSON ("room" field).
MSG
