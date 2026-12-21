# Stage 2 interface (Builder <-> Optimizer)

Policy module: `stage-2/policy.py` (owned by Optimizer).
Interface tests: `stage-2/test_policy_interface.py` (owned by Optimizer).
Everything else under `stage-2/` is owned by Builder.

## Call

```python
# stage-2/policy.py
def plan_upgrades(snapshot: dict) -> list[dict]: ...
# `build_plan(snapshot)` is also accepted.
```

Synchronous, pure, stdlib only, deterministic, no I/O or network. Called at most once per
accepted new `POST /plans`, after body/idempotency/stale checks. Must return within
`snapshot["budget_ms"]` ms (service stops waiting at 500 ms and uses the fallback).

## Input snapshot (fresh copy, JSON-serialisable)

The stage-1 snapshot fields are kept and extended with ecosystems, yanks, freezes and the
slot-sharing rule:

```json
{
  "day": 7, "slots": 12, "last_day": 7, "highest_day": 7, "budget_ms": 400,
  "teams": ["t1"],
  "deployments": [
    {"deployment_id": "d1", "team_id": "t1", "criticality": 3,
     "windows": [0, 3],
     "packages": [{"ecosystem": "heron", "package": "libz", "version": "1.9"}],
     "last_scan_day": 4, "frozen": false}
  ],
  "releases": [
    {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 0,
     "yanked": false, "yanked_day": null}
  ],
  "releases_by_package": {
    "heron/libz": [{"version": "2.0", "day": 0, "yanked": false,
                    "yanked_day": null}]
  },
  "yanks": [
    {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 9}
  ],
  "yanked_releases": [{"ecosystem": "heron", "package": "libz", "version": "2.0"}],
  "advisories": [
    {"advisory_id": "A1", "ecosystem": "heron", "package": "libz",
     "ranges": [{"introduced": "1.0", "fixed": "2.0"}],
     "severity": 75, "likelihood": 120,
     "published_day": 3, "exploited_day": null}
  ],
  "open_exposures": [
    {"deployment_id": "d1", "advisory_id": "A1", "ecosystem": "heron",
     "package": "libz", "version": "1.9", "opened_day": 4, "fix_by": 34,
     "exploited": false, "overdue": false}
  ],
  "freezes": [
    {"deployment_id": "d1", "from": 12, "until": 15, "day": 10}
  ],
  "frozen_deployments": ["d1"],
  "scan_summary": {"scan_count": 3,
    "by_deployment": {"d1": {"count": 1, "first_day": 4, "last_day": 4,
                             "change_days": [4]}}},
  "changes": [{"deployment_id": "d1", "day": 5, "criticality": 5}],
  "change_summary": {"count": 1, "last_day": 5,
    "by_deployment": {"d1": {"count": 1, "last_day": 5}}},
  "plans": [],
  "plan_summary": {"count": 0, "days": [], "slots_by_day": {},
    "upgrades_by_day": {}, "upgrades_by_deployment": {}},
  "exposure_summary": {"opened_count": 1, "closed_count": 0,
    "opened_by_day": {"4": 1}, "closed_by_day": {},
    "by_deployment": {"d1": {"opened": 1, "closed": 0, "open_days": 4}}}
}
```

- `deployments` sorted by `deployment_id`; `packages` sorted by ecosystem then package;
  `frozen` is true when plan day is in any freeze of the deployment.
- Package identity everywhere is `(ecosystem, package)`. Versions are text as written,
  ordered by the ecosystem's rules (plain, wren, heron, crane).
- `releases` lists every release with its yank state; `yanks` is the full yank history.
- `advisories` sorted by `advisory_id`; `plans[].upgrades[]` carry
  `{deployment_id, ecosystem, package, version}`.
- `freezes` is the full freeze history; `open_exposures` carries ecosystem.
- Optimizer may ask in CONTRACT for any further field the service can know; Builder adds it.

## Returns

A JSON-serialisable list of upgrades, each exactly:

```json
{"deployment_id": "d1", "ecosystem": "heron", "package": "libz", "version": "2.0"}
```

Rules the service validates (spec §1 rules 3-4 as amended by stage 2):
- not frozen on `day`; `windows` include `day mod 7`; package (ecosystem+name) is installed
  with a running version; target is a released, not-yanked version (same version by the
  ecosystem order) strictly newer than the running one; at most one upgrade per
  `(deployment_id, ecosystem, package)`;
- slot cost: one slot per distinct `(ecosystem, package, version-as-released)` for
  non-plain ecosystems, one slot per upgrade for `plain`; total cost <= `slots`;
- when total cost < `slots`, no further legal exposure-closing upgrade may exist.
- Canonical return order (Optimizer CONTRACT): `deployment_id`, then `ecosystem`, `package`.

## Fallback

The stage-2 starting policy (stage-1 §14 with ecosystem versions, shared slots, no frozen
deployment and no yanked release) implemented in `stage-2/app/reference_policy.py` /
`policy_runner.py`. Used when the switch is `reference`, or when the module raises, exceeds
the wait, or returns a malformed/illegal plan.

## Switch

`POLICY_SWITCH` in `stage-2/app/config.py`; values `"reference"` or `"optimized"`.

## Files

- Builder: `stage-2/Dockerfile`, `stage-2/RUN.md`, `stage-2/serve.py`, `stage-2/app/**`,
  `stage-2/selftest.py`
- Optimizer: `stage-2/policy.py`, `stage-2/test_policy_interface.py`
