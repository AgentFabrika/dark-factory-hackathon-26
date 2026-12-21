# Stage ledger

## Stage
1

## Stage started: 2026-12-21T02:05:30Z

## Objective: yes

## Requirements
- [ ] R1: deliver HTTP service, Dockerfile, RUN.md; healthy within 60 s; 50 concurrent requests; state survives restart; resource limits (§2) — Builder — pending
- [ ] R2: days, versions, ranges, names; stale_time 409 and check order (§3-§4) — Builder — pending
- [ ] R3: bearer auth 401/403, team isolation 404 not_found, POST /tokens rotation (§5) — Builder — pending
- [ ] R4: POST /releases, POST /advisories, POST /advisories/{id}/exploited, GET /advisories/{id} (§6-§7) — Builder — pending
- [ ] R5: POST /deployments/{id}/scans, GET /deployments/{id}, POST /deployments/{id}/changes (§8) — Builder — pending
- [ ] R6: exposures lifecycle, fix_by, overdue, exploited, GET /exposures filters and pagination (§9) — Builder — pending
- [ ] R7: plans follow rules 3 and 4, one plan per day, no state mutation (§10, §1) — Builder/Optimizer — pending
- [ ] R8: GET /summary weights and risk (§11) — Builder — pending
- [ ] R9: Idempotency-Key retries and reuse, refusals replayed, across restart (§12) — Builder — pending
- [ ] R10: GET /_test/export and POST /_test/import restore full state (§13) — Builder — pending
- [ ] R11: policy beats the starting policy §14 on held quarters — Optimizer — pending
- [ ] R12: Verifier ACCEPT on a BUILD sha — Verifier — pending
- [ ] R13: Evaluator PASS on objective, latency and consistency gates — Evaluator — pending

## Decisions
- Opened stage 1; posted ASSIGN parts 1/4..4/4 (rendered TASK.md + stage-1 spec) to Builder, Optimizer, Verifier, Evaluator with `Objective: yes` — dispatch arrived, no ledger existed.

## Current sha
none

## Expected next record
CONTRACT from all four

## Fix rounds used
0

## Outcome
open
