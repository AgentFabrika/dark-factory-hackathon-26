#!/bin/sh
# Operator check before a dispatch: every seat's own OpenCode login answers one model call.
# Usage: sh tools/preflight_models.sh <WORKSPACE> [model]
# Each seat runs with its private XDG folders under <WORKSPACE>/band-work/private/<seat>/.seat,
# exactly as Band starts it. Prints one line per seat and exits 1 if any seat fails.
set -u
WS=${1:?usage: preflight_models.sh <WORKSPACE> [model]}
MODEL=${2:-opencode-go/deepseek-v4.1-flash}
OPENCODE=${OPENCODE:-$HOME/.opencode/bin/opencode}
fail=0
for seat in conductor builder optimizer verifier evaluator; do
  st="$WS/band-work/private/$seat/.seat"
  if [ ! -d "$st" ]; then
    echo "$seat: FAIL (no $st)"; fail=1; continue
  fi
  start=$(date +%s)
  out=$(cd "$WS/band-work/private/$seat" && XDG_CONFIG_HOME="$st/config" XDG_DATA_HOME="$st/data" \
    XDG_STATE_HOME="$st/state" XDG_CACHE_HOME="$st/cache" \
    "$OPENCODE" run --standalone --archived -m "$MODEL" "Reply with the single word: ok" 2>&1)
  secs=$(( $(date +%s) - start ))
  if printf '%s' "$out" | tail -3 | grep -qi '^ok'; then
    echo "$seat: ok (${secs}s)"
  else
    echo "$seat: FAIL (${secs}s): $(printf '%s' "$out" | tail -2 | tr '\n' ' ' | cut -c1-200)"; fail=1
  fi
done
exit $fail
