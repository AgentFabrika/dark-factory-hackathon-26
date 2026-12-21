# Stage ledger

## Stage
1

## Stage started: 2026-12-21T02:05:30Z

## Objective: yes

## Requirements
- [x] R1: deliver HTTP service, Dockerfile, RUN.md; healthy within 60 s; 50 concurrent requests; state survives restart; resource limits (§2) — Builder — Verifier ACCEPT cf1e5c0: shipped checks 8/8, A1..A19 pass, restart check passed
- [x] R2: days, versions, ranges, names; stale_time 409 and check order (§3-§4) — Builder — Verifier ACCEPT cf1e5c0: A1..A19 pass
- [x] R3: bearer auth 401/403, team isolation 404 not_found, POST /tokens rotation (§5) — Builder — Verifier ACCEPT cf1e5c0: A1..A19 pass
- [x] R4: POST /releases, POST /advisories, POST /advisories/{id}/exploited, GET /advisories/{id} (§6-§7) — Builder — Verifier ACCEPT cf1e5c0: A1..A19 pass
- [x] R5: POST /deployments/{id}/scans, GET /deployments/{id}, POST /deployments/{id}/changes (§8) — Builder — Verifier ACCEPT cf1e5c0: A1..A19 pass
- [x] R6: exposures lifecycle, fix_by, overdue, exploited, GET /exposures filters and pagination (§9) — Builder — Verifier ACCEPT cf1e5c0: A1..A19 pass
- [x] R7: plans follow rules 3 and 4, one plan per day, no state mutation (§10, §1) — Builder/Optimizer — Verifier ACCEPT cf1e5c0: A1..A19 pass
- [x] R8: GET /summary weights and risk (§11) — Builder — Verifier ACCEPT cf1e5c0: A1..A19 pass
- [x] R9: Idempotency-Key retries and reuse, refusals replayed, across restart (§12) — Builder — Verifier ACCEPT cf1e5c0: A1..A19 pass; restart check passed
- [x] R10: GET /_test/export and POST /_test/import restore full state (§13) — Builder — Verifier ACCEPT cf1e5c0: A1..A19 pass
- [x] R11: policy beats the starting policy §14 on held quarters — Optimizer — Evaluator PASS cf1e5c0: default mean +52.4453%, largest mean +61.5387%, 0 of 10 worse on both; audit clean
- [x] R12: Verifier ACCEPT on a BUILD sha — Verifier — ACCEPT cf1e5c0 at 03:02:24Z, `Not run: none`
- [x] R13: Evaluator PASS on objective, latency and consistency gates — Evaluator — PASS cf1e5c0 at 03:16:31Z: latency p50 0.63 ms / p99 24.9 ms / max 85.77 ms (budget 1000 ms), differential match, audit clean

## Decisions
- Opened stage 1; posted ASSIGN parts 1/4..4/4 (rendered TASK.md + stage-1 spec) to Builder, Optimizer, Verifier, Evaluator with `Objective: yes` — dispatch arrived, no ledger existed.
- Received CONTRACTs: Evaluator 02:06:40Z, Builder 02:06:56Z, Optimizer 02:08:41Z, Verifier 02:16:01Z (all UTC). Optimization box opens from Optimizer's CONTRACT: 75 min ends 03:23:41Z, +10 min handoff grace 03:33:41Z. — verdicts awaited on the first BUILD.
- BUILD 3978722ca3963cac13e593f54e5d4c7001074b10 posted by Builder 02:17:48Z; running Verifier and Evaluator verdicts. — `next` = WAIT_VERDICTS.
- Verifier ACCEPT on 3978722c (02:21:27Z, `Not run: none`); Evaluator PASS on 3978722c (02:30:30Z). `next` = WAIT_BUILD waiting for the Optimizer's HANDOFF before closing. Builder moved HEAD to f8c30c4 (interface for Optimizer) ahead of handoff. Optimization box ends 03:23:41Z, grace to 03:33:41Z. — ACCEPT and PASS recorded on latest BUILD; objective stage does not close while optimization pending.
- Optimizer HANDOFF at 02:59:03Z (module stage-1/policy.py, 818d8ef); Builder BUILD cf1e5c01613bdb2399be9b9a2b8d39b5675eac5c at 03:00:47Z takes the module unchanged and switches to the optimized policy; Verifier ACCEPT on cf1e5c0 at 03:02:24Z (`Not run: none`). — waiting for Evaluator verdict on cf1e5c0.
- Evaluator PASS on cf1e5c0 at 03:16:31Z. `next` = CLOSE:cf1e5c0 ACCEPT and PASS on the latest BUILD. Tree clean, `git diff --quiet cf1e5c0 HEAD -- stage-1/` exit 0, no earlier stage folders. — closed stage 1.

## Current sha
cf1e5c01613bdb2399be9b9a2b8d39b5675eac5c

## Expected next record
CONTRACT from all four (stage 2)

## Fix rounds used
0

## Outcome
closed
