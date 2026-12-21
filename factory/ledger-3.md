# Stage ledger

## Stage
3

## Stage started: 2026-12-21T04:15:50Z

## Objective: yes

## Requirements
- [x] R1: release `requires` (up to 10, other package same ecosystem, range); release record always shows `requires`, `[]` when none; validation (§Requirements) — Builder — Verifier ACCEPT bbf571d1: C1..C12 pass; shipped checks 26/26
- [x] R2: requires/holds, top-level packages, exposure `via` list in package order without repeats, empty when none (§Top-level packages) — Builder — Verifier ACCEPT bbf571d1: C1..C12 pass
- [x] R3: plans: rule 3 extended so requirements of and on upgraded packages hold after a deployment's upgrades together; rule 4 replaced by same-deployment closing sets (§Plans) — Builder/Optimizer — Verifier ACCEPT bbf571d1: C1..C12 pass; volume plan0 0.074s, plan180 0.068s
- [x] R4: `as_of` on GET /exposures and GET /summary: end-of-day state (version/via then, exploited/overdue as of day, summary day=as_of, weights on that day); validation 0..highest day after limit/after (§Reading the past) — Builder — Verifier ACCEPT bbf571d1: C1..C12 pass; as_of queries 0.001-0.002s
- [x] R5: `as_of` on GET /deployments/{id}: criticality, windows, latest scan up to day, last_scan_day (§Reading the past) — Builder — Verifier ACCEPT bbf571d1: C1..C12 pass
- [x] R6: POST /_test/import accepts stage-2 export (requires nothing, ecosystems kept, prior responses repeated); as_of >= highest recorded day else 422 (§Upgrades) — Builder — Verifier ACCEPT bbf571d1: check_stage3.py --stage2-export 7/7; import 0.31s
- [x] R7: stage-1 and stage-2 requirements continue to apply (§ stage-3 header) — Builder — Verifier ACCEPT bbf571d1: shipped checks 26/26 (stage 1 8/8, stage 2 12/12, stage 3 6/6); restart check passed; dashboard check passed
- [x] R8: policy beats the stage-3 starting policy on held quarters with its own fresh seeds — Optimizer — Evaluator PASS bbf571d1: standard +57.3609%, shared +68.343%, staggered +72.1723%, standard_max +57.9435% mean change, 0 worse on all; audit clean
- [x] R9: Verifier ACCEPT on a BUILD sha — Verifier — ACCEPT bbf571d1 at 05:00:29Z, `Not run: none`
- [x] R10: Evaluator PASS on objective, latency and consistency gates — Evaluator — PASS bbf571d1 at 05:30:29Z: latency p50 0.99 ms / p99 7.69 ms / max 206.28 ms (budget 1000 ms), audit clean (28 quarters), differential match

## Decisions
- Opened stage 3: copied `stage-2/` to `stage-3/` (commit d9af9f1) and posted ASSIGN parts 1/4..4/4 (rendered TASK.md + stage-3 spec) to Builder, Optimizer, Verifier, Evaluator with `Objective: yes`.
- `fresh` failed for all four seats: `Builder: failed: band sessions: error: Band access on this computer does not allow this command. The agent's owner can change it on the agent's Permissions page.` (same for Optimizer, Verifier, Evaluator) — logged per mandate; not a blocker, seats keep their conversation and resume from ledger and notes.
- Received CONTRACTs: Optimizer 04:16:49Z, Evaluator 04:17:48Z, Builder 04:18:43Z, Verifier 04:21:04Z (all UTC). Optimization box from Optimizer's CONTRACT: 75 min ends 05:31:49Z, +10 min handoff grace 05:41:49Z. Builder's interface contract commit 4619e5f. — `next` = WAIT_BUILD waiting for the first BUILD.
- BUILD b09fb485c3e08608578086895e4884037a899cb2 posted by Builder 04:34:05Z (POLICY_SWITCH=reference); Verifier ACCEPT b09fb48 at 04:37:26Z (`Not run: none`, C1..C12 pass). — waiting for Evaluator verdict and Optimizer HANDOFF.
- NUDGED Evaluator at 04:54Z: `Awaited: PASS or FAIL on b09fb485c3e08608578086895e4884037a899cb2` — `next` = NUDGE:Evaluator, no record from Evaluator for over 15 min.
- Optimizer HANDOFF at 04:56:03Z (module stage-3/policy.py, 13f5453); Builder BUILD bbf571d130ddbd5f7e25041961cf921fa7a905dd at 04:58:27Z takes the module unchanged, POLICY_SWITCH=optimized (claimed +57.123% standard); Evaluator PASS on b09fb48 at 05:00:08Z; Verifier ACCEPT on bbf571d1 at 05:00:29Z (`Not run: none`, C1..C12 pass; shipped checks 26/26). — waiting for Evaluator verdict on bbf571d1.
- NUDGED Evaluator at 05:16Z: `Awaited: PASS or FAIL on bbf571d130ddbd5f7e25041961cf921fa7a905dd` — `next` = NUDGE:Evaluator, no record from Evaluator for over 15 min.
- Evaluator PASS on bbf571d1 at 05:30:29Z. `next` = CLOSE:bbf571d1 ACCEPT and PASS on the latest BUILD. Tree clean; `git diff --quiet cf1e5c0 HEAD -- stage-1/` exit 0; `git diff --quiet 6f5f50bb HEAD -- stage-2/` exit 0; `git diff --quiet bbf571d1 HEAD -- stage-3/` exit 0. — closed stage 3.

## Current sha
bbf571d130ddbd5f7e25041961cf921fa7a905dd

## Expected next record
CONTRACT from all four (stage 4)

## Fix rounds used
0

## Outcome
closed
