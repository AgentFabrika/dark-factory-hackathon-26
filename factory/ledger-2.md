# Stage ledger

## Stage
2

## Stage started: 2026-12-21T03:18:40Z

## Objective: yes

## Requirements
- [ ] R1: ecosystems `plain|wren|heron|crane` on releases, advisories, scans; default plain; invalid 422; ecosystem carried on every package record and exposure; packages ordered by ecosystem then package (§Ecosystems) — Builder — pending
- [ ] R2: per-ecosystem version syntax and order (plain, wren, heron, crane); same version by order; text kept as written; invalid or >64 chars 422 (§Versions) — Builder — pending
- [ ] R3: GET /exposures `ecosystem` filter, invalid 422 (§Ecosystems) — Builder — pending
- [ ] R4: plan slots: one slot per non-plain package+version across deployments, per-upgrade for plain; rules 3 and 4 count slots (§Plans) — Builder/Optimizer — pending
- [ ] R5: POST /yanks feed, idempotent, unknown_release 409, already_yanked 409; yanked releases not upgradable, still scannable (§Yanked releases) — Builder — pending
- [ ] R6: POST /freezes team/ops, 404 unknown/other team, from>=day, until>=from, idempotent; frozen days excluded from plans (§Freezes) — Builder — pending
- [ ] R7: POST /_test/import accepts stage-1 export, plain packages, prior responses repeated (§Upgrades) — Builder — pending
- [ ] R8: GET /dashboard page, no token, no external loads, all required data-testid elements and behaviors (§Dashboard) — Builder — pending
- [ ] R9: stage-1 requirements continue to apply (§ stage-2 header) — Builder — pending
- [ ] R10: policy beats the stage-2 starting policy on held quarters with its own fresh seeds — Optimizer — pending
- [ ] R11: Verifier ACCEPT on a BUILD sha — Verifier — pending
- [ ] R12: Evaluator PASS on objective, latency and consistency gates — Evaluator — pending

## Decisions
- Opened stage 2: copied `stage-1/` to `stage-2/` (commit 3fff21e) and posted ASSIGN parts 1/4..4/4 (rendered TASK.md + stage-2 spec) to Builder, Optimizer, Verifier, Evaluator with `Objective: yes`.
- `fresh` failed for all four seats: `Builder: failed: band sessions: error: Band access on this computer does not allow this command. The agent's owner can change it on the agent's Permissions page.` (same for Optimizer, Verifier, Evaluator) — logged per mandate; not a blocker, seats keep their conversation and resume from ledger and notes.

## Current sha
none

## Expected next record
CONTRACT from all four

## Fix rounds used
0

## Outcome
open
