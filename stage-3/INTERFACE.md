# Stage 3 interface (Builder <-> Optimizer)

Policy module: `stage-3/policy.py` (owned by Optimizer).
Interface tests: `stage-3/test_policy_interface.py` (owned by Optimizer).
Everything else under `stage-3/` is owned by Builder.

## Call

```python
# stage-3/policy.py
def plan_upgrades(snapshot: dict) -> list[dict]: ...
# `build_plan(snapshot)` is also accepted.
```

Synchronous, pure, stdlib only, deterministic, no I/O/network/clock. Called at most once per
accepted new `POST /plans` after body/idempotency/stale/state checks. Must return within
`snapshot["budget_ms"]` ms (400; service stops waiting at 500 ms and uses the fallback).

## Input snapshot (fresh JSON-serialisable copy)

Stage-2 snapshot fields remain (`day`, `slots`, `last_day`, `highest_day`, `budget_ms`,
`teams`, `deployments`, `releases`, `releases_by_package`, `yanks`, `yanked_releases`,
`advisories`, `open_exposures`, `freezes`, `frozen_deployments`, `scan_summary`, `changes`,
`change_summary`, `plans`, `plan_summary`, `exposure_summary`) with the stage-3 additions:

- Every release entry in `releases` and `releases_by_package` carries
  `"requires": [{"package": str, "range": {"introduced": str|null, "fixed": str|null}}, ...]`
  (`[]` when none). Requirements are in the release's ecosystem. In
  `releases_by_package["<ecosystem>/<package>"]`, `requires` is present on each row.
- Every `open_exposures` entry carries `"via": [str, ...]` (top-level package names in
  package order, no repeats, possibly empty).
- `deployments[].packages` carry `ecosystem`, `package`, `version` sorted ecosystem then
  package; `frozen`/`frozen_deployments` describe freezes on plan day; yanked status is on
  releases/yanks.

The service may add further derived fields the Optimizer asks for in CONTRACT.

## Returns

JSON list of upgrades, each exactly
`{"deployment_id": str, "ecosystem": str, "package": str, "version": str}`.
Version text is the released spelling (never yanked); deterministic order by
`deployment_id`, then `ecosystem`, then `package` (contract; service echoes returned order).

Service validates stage-3 rule 3 and rule 4:
- Deployment not frozen on plan day, windows include day mod 7, package installed, target
  released and not yanked, strictly newer in ecosystem order, at most one upgrade per
  `(deployment_id, ecosystem, package)`, slot cost <= `slots` (shared non-plain
  `(ecosystem, package, target version)` group = one slot; each plain upgrade = one slot).
- Requirements: for each deployment, apply all its plan upgrades together; every
  requirement listed by an upgraded package's new release and every requirement on an
  upgraded package (from any run package's final release) must hold (required package run
  at final version inside the range).
- Rule 4: if slot cost < `slots`, no set of upgrades of one deployment which rule 3 allows
  to be added to the plan together (slot budget, at most one per package, non-frozen
  windowed release targets, requirement consistency) would close an open exposure of that
  deployment.

## Fallback

The stage-3 starting policy: stage-2 starting policy walk, but an upgrade is added only when
rule 3 allows it in the plan; target is the oldest closing non-yanked release rule 3 allows;
walk restarts after each added upgrade. When a walk adds nothing, take the first ranked
exposure whose deployment can be closed by a set of upgrades rule 3 allows together, add a
set with the fewest upgrades, and walk again; stop when none. Implemented in
`stage-3/app/policy_runner.py`. Used when switch is `reference`, or module raises, times
out, or returns a malformed/illegal plan.

## Switch

`POLICY_SWITCH` in `stage-3/app/config.py`; values `"reference"` or `"optimized"`.

## Files

- Builder: `stage-3/Dockerfile`, `stage-3/RUN.md`, `stage-3/serve.py`, `stage-3/app/**`,
  `stage-3/selftest.py`
- Optimizer: `stage-3/policy.py`, `stage-3/test_policy_interface.py`
