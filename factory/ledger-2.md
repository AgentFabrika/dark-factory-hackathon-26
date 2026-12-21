# Stage ledger

## Stage
2

## Stage started: 2026-12-21T03:18:40Z

## Objective: yes

## Requirements
- [x] R1: ecosystems `plain|wren|heron|crane` on releases, advisories, scans; default plain; invalid 422; ecosystem carried on every package record and exposure; packages ordered by ecosystem then package (§Ecosystems) — Builder — Verifier ACCEPT 6f5f50bb: B1..B9,B11-B15,B20 pass; shipped checks 20/20
- [x] R2: per-ecosystem version syntax and order (plain, wren, heron, crane); same version by order; text kept as written; invalid or >64 chars 422 (§Versions) — Builder — Verifier ACCEPT 6f5f50bb: B1..B20 pass
- [x] R3: GET /exposures `ecosystem` filter, invalid 422 (§Ecosystems) — Builder — Verifier ACCEPT 6f5f50bb: B1..B20 pass
- [x] R4: plan slots: one slot per non-plain package+version across deployments, per-upgrade for plain; rules 3 and 4 count slots (§Plans) — Builder/Optimizer — Verifier ACCEPT 6f5f50bb: B1..B20 pass; volume plan0 0.102s
- [x] R5: POST /yanks feed, idempotent, unknown_release 409, already_yanked 409; yanked releases not upgradable, still scannable (§Yanked releases) — Builder — Verifier ACCEPT 6f5f50bb: B1..B20 pass
- [x] R6: POST /freezes team/ops, 404 unknown/other team, from>=day, until>=from, idempotent; frozen days excluded from plans (§Freezes) — Builder — Verifier ACCEPT 6f5f50bb: B1..B20 pass
- [x] R7: POST /_test/import accepts stage-1 export, plain packages, prior responses repeated (§Upgrades) — Builder — Verifier ACCEPT 6f5f50bb: check_stage2.py --stage1-export 14/14
- [x] R8: GET /dashboard page, no token, no external loads, all required data-testid elements and behaviors (§Dashboard) — Builder — Verifier ACCEPT 6f5f50bb: check_dashboard.py PASSED at 360/1280 px, 18 screenshots
- [x] R9: stage-1 requirements continue to apply (§ stage-2 header) — Builder — Verifier ACCEPT 6f5f50bb: shipped checks 20/20 (stage 1 8/8, stage 2 12/12); restart check passed
- [x] R10: policy beats the stage-2 starting policy on held quarters with its own fresh seeds — Optimizer — Evaluator PASS 6f5f50bb: default mean +61.8275% (worst +52.1033%), largest mean +68.2359% (worst +62.0013%), 0 of 10 worse on both
- [x] R11: Verifier ACCEPT on a BUILD sha — Verifier — ACCEPT 6f5f50bb at 03:55:34Z, `Not run: none`
- [x] R12: Evaluator PASS on objective, latency and consistency gates — Evaluator — PASS 6f5f50bb at 04:14:31Z: latency p50 0.69 ms / p99 20.93 ms / max 92.07 ms (budget 1000 ms), audit clean, differential match

## Decisions
- Opened stage 2: copied `stage-1/` to `stage-2/` (commit 3fff21e) and posted ASSIGN parts 1/4..4/4 (rendered TASK.md + stage-2 spec) to Builder, Optimizer, Verifier, Evaluator with `Objective: yes`.
- `fresh` failed for all four seats: `Builder: failed: band sessions: error: Band access on this computer does not allow this command. The agent's owner can change it on the agent's Permissions page.` (same for Optimizer, Verifier, Evaluator) — logged per mandate; not a blocker, seats keep their conversation and resume from ledger and notes.
- Received CONTRACTs: Builder 03:19:22Z, Evaluator 03:20:07Z, Optimizer 03:20:13Z, Verifier 03:25:15Z (all UTC). Optimization box from Optimizer's CONTRACT: 75 min ends 04:35:13Z, +10 min handoff grace 04:45:13Z. — verdicts awaited on the first BUILD.
- BUILD 93e98d4bdedf1bee4c4467637d6e3ecdc0469c5c posted by Builder 03:31:30Z (reference policy); Builder moved HEAD to d5d67f7 for Optimizer CONTRACT snapshot fields. — `next` = WAIT_VERDICTS.
- Verifier ACCEPT on 93e98d4b at 03:39:50Z (`Not run: none`). Evaluator PASS on 93e98d4b at 03:54:01Z. — reference build measured.
- Optimizer HANDOFF at 03:50:58Z (module stage-2/policy.py, ccbe139); Builder BUILD 6f5f50bbf7e5124b8db1254fd5597e33456d8df4 at 03:52:40Z takes the module unchanged, POLICY_SWITCH=optimized (claimed +65.474% default); Verifier ACCEPT on 6f5f50bb at 03:55:34Z (`Not run: none`). — waiting for Evaluator verdict on 6f5f50bb.
- NUDGED Evaluator at 04:12Z: `Awaited: PASS or FAIL on 6f5f50bbf7e5124b8db1254fd5597e33456d8df4` — `next` = NUDGE:Evaluator, no record from Evaluator for over 15 min.
- Evaluator PASS on 6f5f50bb at 04:14:31Z. `next` = CLOSE:6f5f50bb ACCEPT and PASS on the latest BUILD. Tree clean; `git diff --quiet cf1e5c0 HEAD -- stage-1/` exit 0; `git diff --quiet 6f5f50bb HEAD -- stage-2/` exit 0. — closed stage 2.

## Current sha
6f5f50bbf7e5124b8db1254fd5597e33456d8df4

## Expected next record
CONTRACT from all four (stage 3)

## Fix rounds used
0

## Outcome
closed
