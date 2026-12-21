#!/bin/sh
# Create the five Band agents, install their mandates, and prepare the workspace.
# Usage: setup.sh <WORKSPACE> [<KICKOFF>]
# Each seat runs under the Seatbelt launcher sandbox/seat. <KICKOFF> is the one
# folder outside band-work a seat may read (default <WORKSPACE>/starfield-buildathon-2026).
# Seats get no Docker unless FACTORY5_DOCKER=1 (the harness's isolated mode).
# Use a fresh <WORKSPACE> for every run.
# FACTORY5_NO_SANDBOX=1 runs the seats unconfined (unsafe: they can read your files).
# After a failure: delete the created agents in Band Desktop, remove seats.json, rerun.
set -eu

KIT=$(cd "$(dirname "$0")" && pwd)
PY=${PYTHON:-python3}
SEATS="Conductor Builder Optimizer Verifier Evaluator"
TEAM="Five-seat factory"
EXAMPLE="$KIT/seats.example.json"
SEATS_JSON="$KIT/seats.json"

OPENCODE=${FACTORY5_OPENCODE:-$HOME/.opencode/bin/opencode}

usage() { echo "usage: $0 <WORKSPACE> [<KICKOFF>]" >&2; exit 1; }

[ $# -eq 1 ] || [ $# -eq 2 ] || usage
[ "${1#-}" = "$1" ] || usage
WS=$1
case "$WS" in /*) ;; *) WS="$PWD/$WS" ;; esac
WS=${WS%/}
KICKOFF=${2:-$WS/starfield-buildathon-2026}
case "$KICKOFF" in /*) ;; *) KICKOFF="$PWD/$KICKOFF" ;; esac
RESULT="$WS/band-work/result"
SANDBOX=1
if [ "${FACTORY5_NO_SANDBOX:-}" = 1 ]; then
  SANDBOX=0
  echo "WARNING: FACTORY5_NO_SANDBOX=1: the seats run unconfined and can read your files." >&2
else
  [ -x /usr/bin/sandbox-exec ] || { echo "refusing: /usr/bin/sandbox-exec not found (macOS only)." >&2; exit 1; }
  [ -x "$OPENCODE" ] || { echo "refusing: OpenCode not found at $OPENCODE (set FACTORY5_OPENCODE)." >&2; exit 1; }
fi

# field <Seat> <key> reads seats.example.json
field() {
  "$PY" -c 'import json,sys; print(json.load(open(sys.argv[1]))["seats"][sys.argv[2]][sys.argv[3]])' \
    "$EXAMPLE" "$1" "$2"
}

if [ -e "$SEATS_JSON" ]; then
  echo "refusing: $SEATS_JSON already exists. Delete the agents it lists in Band Desktop, remove it, rerun." >&2
  exit 1
fi

# an earlier run's team makes step 4 fail after the agents exist: refuse before creating anything
if ! teams=$(band team list --json 2>&1); then
  echo "refusing: cannot list Band teams: $teams" >&2
  exit 1
fi
if ! printf '%s' "$teams" | "$PY" -c '
import json, sys
def names(o):
    if isinstance(o, dict):
        if isinstance(o.get("name"), str):
            yield o["name"]
        for v in o.values():
            yield from names(v)
    elif isinstance(o, list):
        for v in o:
            yield from names(v)
raw = sys.stdin.read()
try:
    d = json.loads(raw)
except ValueError:
    sys.exit(0 if sys.argv[1] not in raw else 1)
sys.exit(1 if sys.argv[1] in names(d) else 0)
' "$TEAM"; then
  echo "refusing: a Band team named \"$TEAM\" already exists. Delete it and its agents first:" >&2
  echo "  band team list; band team delete <id>; band rm --as <handle> --agent-id <id> for each seat" >&2
  exit 1
fi

TMP=$(mktemp -d)
: > "$TMP/creds"     # seat state folders that got a copy of the login in this run
: > "$TMP/done"      # steps finished after the first agent create
cleanup() {
  rc=$?
  if [ "$rc" -ne 0 ] && [ -s "$TMP/creds" ]; then
    if [ -e "$TMP/agents" ]; then
      # agents may exist and need their login: keep the copies, say what is missing
      echo "kept the OpenCode login copies (band-work/private/<seat>/.seat): agents may exist." >&2
      missing=""
      for step in seats.json mandates team delegation; do
        grep -qx "$step" "$TMP/done" || missing="$missing $step"
      done
      echo "Setup is incomplete. Steps not done:$missing" >&2
    else
      while IFS= read -r st; do rm -rf "$st"; done < "$TMP/creds"
      echo "removed the OpenCode login copies this run made (band-work/private/<seat>/.seat)" >&2
    fi
  fi
  rm -rf "$TMP"
}
trap cleanup EXIT

# workspace: never follow a link, never reuse a seat's state
for d in conductor builder optimizer verifier evaluator; do
  for p in "$WS/band-work" "$RESULT" "$WS/band-work/private" "$WS/band-work/private/$d" \
      "$WS/band-work/private/$d/.seat"; do
    if [ -L "$p" ]; then
      echo "refusing symlink: $p (use a fresh workspace)" >&2
      exit 1
    fi
  done
  if [ -e "$WS/band-work/private/$d/.seat" ]; then
    echo "refusing: $WS was used by an earlier run ($d has state); use a fresh workspace." >&2
    exit 1
  fi
done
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

# a sandboxed seat cannot read your OpenCode login: copy it into each seat's own
# OpenCode state (piped, never printed)
if [ "$SANDBOX" = 1 ]; then
  for d in conductor builder optimizer verifier evaluator; do
    st="$WS/band-work/private/$d/.seat"
    printf '%s\n' "$st" >> "$TMP/creds"
    if ! "$OPENCODE" auth export 2>/dev/null | \
        XDG_CONFIG_HOME="$st/config" XDG_DATA_HOME="$st/data" XDG_STATE_HOME="$st/state" \
        XDG_CACHE_HOME="$st/cache" "$OPENCODE" auth import --standalone >/dev/null 2>&1; then
      echo "cannot copy the OpenCode login into $st (run '$OPENCODE auth login' first)" >&2
      exit 1
    fi
  done
fi

: > "$TMP/created"   # lines: Seat<TAB>id<TAB>handle
: > "$TMP/partial"   # the agent just created, id/handle by regex

report_created() {
  echo "Agents created so far:" >&2
  cat "$TMP/created" >&2
  echo "Delete these agents in Band Desktop (and the team \"$TEAM\" if it exists), remove $SEATS_JSON" >&2
  echo "and rerun with a fresh workspace." >&2
}

# 1. create the five agents (from here on an agent may exist: keep the login copies)
: > "$TMP/agents"
for s in $SEATS; do
  lower=$(printf '%s' "$s" | tr 'A-Z' 'a-z')
  if [ "$SANDBOX" = 1 ]; then
    # --spawn-arg=--x with an equals sign: band would read a separate --x as its own flag
    set -- --spawn-command "$KIT/sandbox/seat"
    if [ "${FACTORY5_DOCKER:-}" = 1 ]; then set -- "$@" --spawn-arg=--docker
    else set -- "$@" --spawn-arg=--no-docker; fi
    set -- "$@" --spawn-arg "$lower" --spawn-arg "$WS" --spawn-arg "$KICKOFF" --spawn-arg acp
  else
    set --
  fi
  # one session per seat: all five share the same --cwd, and band refuses a second
  # agent in the same per-cwd scope
  if ! out=$(band agent create --transport opencode \
        --runtime-model "$(field "$s" model)" --runtime-effort "$(field "$s" effort)" \
        --name "$s" --cwd "$RESULT" --session "factory5-$(basename "$WS")-$lower" "$@" --json); then
    echo "band agent create failed for $s" >&2
    report_created
    exit 1
  fi
  # record the agent as created now, so a later parse failure still names it
  rid=$(printf '%s' "$out" | grep -o '"agent_id"[[:space:]]*:[[:space:]]*"[0-9a-f-]\{36\}"' | head -1 | grep -o '[0-9a-f-]\{36\}' || true)
  rhandle=$(printf '%s' "$out" | grep -o '"handle"[[:space:]]*:[[:space:]]*"[^"]*"' | head -1 | sed 's/.*:[[:space:]]*"\(.*\)"/\1/' || true)
  printf '%s\t%s\t%s\n' "$s" "${rid:-unknown id}" "${rhandle:-unknown handle}" > "$TMP/partial"
  rc=0
  pair=$(printf '%s' "$out" | "$PY" -c '
import json, sys
raw = sys.stdin.read()
try:
    d = json.loads(raw)
except ValueError:
    d = None
if isinstance(d, dict) and (d.get("ok") is False or d.get("error")):
    e = d.get("error") or "ok is false"
    sys.stderr.write(" ".join(str(e).split())[:300] + "\n")
    sys.exit(2)
def pick(o):
    if not isinstance(o, dict):
        return None
    i = next((o[k] for k in ("agent_id", "id", "uuid") if o.get(k)), None)
    if i and o.get("handle"):
        return i, o["handle"]
    for k in ("created", "peer", "data", "agent"):
        r = pick(o.get(k))
        if r:
            return r
r = pick(d)
if not r:
    keys = sorted(d) if isinstance(d, dict) else "not a JSON object"
    sys.stderr.write("top-level keys: %s; output starts: %s\n" % (keys, " ".join(raw.split())[:300]))
    sys.exit(1)
print("%s\t%s" % r)
' 2> "$TMP/parse.err") || rc=$?
  if [ "$rc" -ne 0 ]; then
    if [ "$rc" -eq 2 ]; then
      echo "band agent create reported an error for $s: $(cat "$TMP/parse.err")" >&2
    else
      echo "cannot read id and handle from band agent create output for $s ($(cat "$TMP/parse.err"))" >&2
    fi
    cat "$TMP/partial" >> "$TMP/created"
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
echo seats.json >> "$TMP/done"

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
  # the mandate is a seat's only standing instruction: no library skills
  if ! band agent skills none --as "$handle" >/dev/null; then
    echo "band agent skills none failed for $seat" >&2
    report_created
    exit 1
  fi
done < "$TMP/created"
echo mandates >> "$TMP/done"

# 4. team
set -- team create "$TEAM"
while IFS='	' read -r seat id handle; do set -- "$@" --agent "$id"; done < "$TMP/created"
if ! err=$(band "$@" 2>&1); then
  echo "band team create failed: $err" >&2
  report_created
  exit 1
fi
echo team >> "$TMP/done"

# 5. let the Conductor start the peers' conversations anew at each stage (handoff.py fresh).
# Not fatal: without it `fresh` reports a failure and the run goes on with one conversation.
conductor_handle=$(awk -F'\t' '$1=="Conductor"{print $3}' "$TMP/created")
for s in Builder Optimizer Verifier Evaluator; do
  lower=$(printf '%s' "$s" | tr 'A-Z' 'a-z')
  if ! err=$(band agent delegation grant --as "$conductor_handle" "factory5-$(basename "$WS")-$lower" 2>&1); then
    echo "WARNING: band agent delegation grant for $s failed: $err" >&2
    echo "  The Conductor may not be able to restart $s's conversation between stages." >&2
  fi
done

cat <<MSG

Setup done. Post-setup checklist (manual, in Band Desktop; nothing was sent):
  1. For each seat ($SEATS): grant room-text-history read and peer messaging.
     Do not grant files outside the workspace; grant it only if a seat reports a permission prompt.
  2. Set no Git author: the launcher sets one for each seat.
  3. Create the room, then run:
       band team add --room <ROOM> "$TEAM"
  4. Write the room id into $SEATS_JSON ("room" field).
MSG
