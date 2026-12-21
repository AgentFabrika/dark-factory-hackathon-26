# Stage 4 interface (Builder <-> Optimizer)

Policy module: `stage-4/policy.py` (owned by Optimizer).
Interface tests: `stage-4/test_policy_interface.py` (owned by Optimizer).
Everything else under `stage-4/` is owned by Builder.

## Call

```python
# stage-4/policy.py
def plan_upgrades(snapshot: dict) -> list[dict]: ...
# `build_plan(snapshot)` is also accepted.
```

Synchronous, pure, stdlib only, deterministic, no I/O/network/clock. Called at most once per
accepted new `POST /plans` after body/idempotency/stale/state checks. Must return within
`snapshot["budget_ms"]` ms (400; service waits at most 500 ms and falls back to the stage-4
starting policy).

## Input snapshot (fresh JSON-serialisable copy)

All stage-3 snapshot fields remain (`day`, `slots`, `last_day`, `highest_day`, `budget_ms`,
`teams`, `deployments`, `releases`/`releases_by_package` with `requires`,
`yanks`/`yanked_releases`, `advisories`, `open_exposures` with `via`, `freezes`/
`frozen_deployments`, `scan_summary`, `changes`/`change_summary`, `plans`/`plan_summary`,
`exposure_summary`), extended for stage 4:

- Each advisory record carries current `ranges`, `severity`, `published_day`,
  `exploited_day`, plus new stage-4 fields `amended_day` (int|null), `withdrawn_day`
  (int|null). Withdrawn advisories have `withdrawn_day` <= plan day and expose nothing now.
- Each open exposure carries `ecosystem`, `package`, `version`, `via`, `opened_day`,
  `fix_by` (computed with the advisory severity in force on the plan day/read day),
  `exploited`, `overdue`, plus stage-4 `accepted_until` (int|null; set when an acceptance
  covers the plan day). Exposures accepted on the plan day are not required by rule 4 and
  the starting policy skips them.
- `fix_by` in `open_exposures` uses the advisory's current severity for the plan day.

The service may add further derived fields the Optimizer asks for in CONTRACT.

## Returns

JSON list of upgrades, each exactly
`{"deployment_id": str, "ecosystem": str, "package": str, "version": str}` (released,
non-yanked spelling). The service validates stage-3 rule 3 (windows/non-frozen, installed
package, released non-yanked strictly newer, one per deployment+ecosystem+package, shared
slot cost <= slots, dependency requirements after the deployment's upgrades together),
rules out exposures accepted on the plan day from rule 4, and enforces stage-3 rule 4 over
unaccepted open exposures.

## Fallback

Stage-4 starting policy: stage-3 starting policy with every open exposure accepted on the
plan day left off the list. Implemented in `stage-4/app/policy_runner.py`. Used when switch
is `reference`, or module raises/times out/returns a malformed or illegal plan.

## Switch

`POLICY_SWITCH` in `stage-4/app/config.py`; values `"reference"` or `"optimized"`.

## Files

- Builder: `stage-4/Dockerfile`, `stage-4/RUN.md`, `stage-4/serve.py`, `stage-4/app/**`,
  `stage-4/selftest.py`
- Optimizer: `stage-4/policy.py`, `stage-4/test_policy_interface.py`
