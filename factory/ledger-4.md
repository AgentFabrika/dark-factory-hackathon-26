# Stage ledger

## Stage
4

## Stage started: 2026-12-21T05:31:39Z

## Objective: yes

## Requirements
- [x] R1: POST /advisories/{id}/amendments and /withdrawal (feed, idempotent); latest ranges/severity/withdrawn from day; withdrawn exposes nothing; amend/withdraw/flag withdrawn is 409 withdrawn; record carries amended_day, withdrawn_day (§Amendments and withdrawals) — Builder — Verifier ACCEPT 3c8e37e: D1..D14 pass; shipped checks 32/32
- [x] R2: POST /advisories/{id}/exploited optional `since` (0..day, earlier than published_day 409 before_publication; exploited_day=since else day) (§Exploits found late) — Builder — Verifier ACCEPT 3c8e37e: D1..D14 pass
- [x] R3: exposures by moment (day then acceptance order): runs at moment, advisory ranges/severity at moment, opened/fix_by rules; open = holds now; as_of shows each day as known now (§Exposures over time) — Builder — Verifier ACCEPT 3c8e37e: D1..D14 pass
- [x] R4: late scans up to 14 days behind highest accepted day, lower 409 stale_time; lower-day scan acts only until later scan; last_scan_day highest scan day (§Late scans) — Builder — Verifier ACCEPT 3c8e37e: D1..D14 pass
- [x] R5: `known` with `as_of` on GET /exposures and GET /summary: day from as_of to highest accepted day, else 422 after as_of; state as known at end of day known (§Reading what was known) — Builder — Verifier ACCEPT 3c8e37e: D1..D14 pass
- [x] R6: POST /acceptances team/ops, until>=day, 404 unknown/other-team deployment, 409 not_exposed, idempotent; accepted exposures carry accepted_until, not overdue, weight 0, rule 4 skips accepted on plan day (§Accepted risk) — Builder/Optimizer — Verifier ACCEPT 3c8e37e: D1..D14 pass
- [x] R7: upgrades that fail: deployment keeps what it ran; scanner reports a change only when there is one (§Upgrades that fail) — Builder — Verifier ACCEPT 3c8e37e: D1..D14 pass
- [x] R8: POST /_test/import accepts stage-3 export (no amendments/withdrawals/acceptances, prior responses repeated); after import scan before highest day 409 stale_time and `known` below highest day 422 (§Upgrades) — Builder — Verifier ACCEPT 3c8e37e: check_stage4.py --stage3-export 7/7; import 0.41s
- [x] R9: stage-1, stage-2 and stage-3 requirements continue to apply (§ stage-4 header) — Builder — Verifier ACCEPT 3c8e37e: shipped checks 32/32 (stage 1 8/8, stage 2 12/12, stage 3 6/6, stage 4 6/6); restart and dashboard checks passed
- [x] R10: policy beats the stage-4 starting policy on held quarters with its own fresh seeds — Optimizer — Evaluator PASS 3c8e37e: standard +59.709%, shared +65.4798%, staggered +70.6431%, interrupted +66.3515%, standard_max +55.8826% mean change, 0 worse on all; audit clean
- [x] R11: Verifier ACCEPT on a BUILD sha — Verifier — ACCEPT 3c8e37e at 06:37:55Z, `Not run: none`
- [x] R12: Evaluator PASS on objective, latency and consistency gates — Evaluator — PASS 3c8e37e at 07:07:51Z: latency p50 0.73 ms / p99 22.41 ms / max 443.38 ms (budget 1000 ms), audit clean (17 quarters), differential match

## Decisions
- Opened stage 4 (last stage): copied `stage-3/` to `stage-4/` (commit b21acee) and posted ASSIGN parts 1/4..4/4 (rendered TASK.md + stage-4 spec) to Builder, Optimizer, Verifier, Evaluator with `Objective: yes`.
- `fresh` failed for all four seats: `Builder: failed: band sessions: error: Band access on this computer does not allow this command. The agent's owner can change it on the agent's Permissions page.` (same for Optimizer, Verifier, Evaluator) — logged per mandate; not a blocker, seats keep their conversation and resume from ledger and notes.
- Received CONTRACTs: Builder 05:32:13Z, Optimizer 05:33:02Z, Evaluator 05:34:46Z, Verifier 05:38:06Z (all UTC). Optimization box from Optimizer's CONTRACT: 75 min ends 06:48:02Z, +10 min handoff grace 06:58:02Z. — `next` = WAIT_BUILD waiting for the first BUILD.
- Optimizer HANDOFF at 05:48:07Z (module stage-4/policy.py, 526d76a) with a Builder note that stage-4 `build_snapshot` `_exposure_summary` reads missing `svc.exposures_all`; no BUILD on stage 4 yet. — `next` = WAIT_BUILD waiting for the first BUILD.
- NUDGED Builder at 06:05Z: `Awaited: BUILD on stage 4` — `next` = NUDGE:Builder, no record from Builder for over 15 min (Builder's latest commit 202ab300 at 06:04:04Z, not yet posted as BUILD).
- Builder BUILD 261871d44e22e28b680ed5320302a2fd9817de74 at 06:07:37Z (POLICY_SWITCH=reference; tree includes 202ab300); Verifier ACCEPT 261871d4 at 06:12:25Z (`Not run: none`, D1..D14 pass). Builder moved HEAD to b44eede (06:10:46Z, snapshot summary fix and field alignment) and is editing config/state toward the optimized switch. — waiting Evaluator verdict on 261871d4 and Builder's optimized BUILD.
- Evaluator FAIL on 261871d4 at 06:26:56Z: `Failed: latency` — over 1 s at max volume (POST /plans 1063.26 ms, GET /exposures 1047.83-1300.56 ms; p99 23.49 ms, max 1300.56 ms, budget 1000 ms). `next` = FIX:261871d4 rejected or failed; fix round 1; optimization box open. `FIX sent for 261871d44e22e28b680ed5320302a2fd9817de74` to Builder (owner: Builder, service latency gate, not objective-only). — fix round 1 opened.
- Builder BUILD 3c8e37e8a14e53281e24ef2a189d2d416feaa66c at 06:34:49Z (and reposted 06:38:39Z with fix note: FIX latency on 261871d, measured 0.608s max constrained at max volume): POLICY_SWITCH=optimized, module 526d76af unchanged, incremental exposure replay/cutoff cache; Verifier ACCEPT 3c8e37e at 06:37:55Z (`Not run: none`, D1..D14 pass). — waiting Evaluator verdict on 3c8e37e.
- NUDGED Evaluator at 06:55Z: `Awaited: PASS or FAIL on 3c8e37e8a14e53281e24ef2a189d2d416feaa66c` — `next` = NUDGE:Evaluator, no record from Evaluator for over 15 min.
- Evaluator PASS on 3c8e37e at 07:07:51Z. `next` = CLOSE:3c8e37e ACCEPT and PASS on the latest BUILD. Tree clean; `git diff --quiet cf1e5c0 HEAD -- stage-1/` exit 0; `git diff --quiet 6f5f50bb HEAD -- stage-2/` exit 0; `git diff --quiet bbf571d1 HEAD -- stage-3/` exit 0; `git diff --quiet 3c8e37e HEAD -- stage-4/` exit 0. — closed stage 4 on 3c8e37e with `Outcome: closed` (Stage 1..4: closed) at 07:09:16Z; `next` = NEXT_STAGE; ledger Outcome set to `all stages closed`.

## Current sha
3c8e37e8a14e53281e24ef2a189d2d416feaa66c

## Expected next record
none (last stage closed)

## Fix rounds used
1

## Outcome
all stages closed
