# Stage 1 interface (Builder <-> Optimizer)

Policy module: `stage-1/policy.py` (owned by Optimizer).
Interface test: `stage-1/test_policy_interface.py` (owned by Optimizer).
Everything else under `stage-1/` is owned by Builder.

## Call

```python
# stage-1/policy.py
def plan_upgrades(snapshot: dict) -> list[dict]: ...
# `build_plan(snapshot)` is also accepted.
```

Synchronous, pure, no I/O, no network, no access to service internals. Called at most once
per `POST /plans`. Must return within `snapshot["budget_ms"]` milliseconds (soft budget; the
service stops waiting at 500 ms and uses the fallback).

## Input snapshot (fresh copy, JSON-serialisable)

```json
{
  "day": 7,
  "slots": 12,
  "last_day": 7,
  "highest_day": 7,
  "budget_ms": 400,
  "teams": ["t1"],
  "deployments": [
    {"deployment_id": "d1", "team_id": "t1", "criticality": 3,
     "windows": [0, 3],
     "packages": [{"package": "libz", "version": "1.0.0"}],
     "last_scan_day": 4}
  ],
  "releases": [{"package": "libz", "version": "1.0.0", "day": 0}],
  "releases_by_package": {"libz": [{"version": "1.0.0", "day": 0}]},
  "advisories": [
    {"advisory_id": "A1", "package": "libz",
     "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
     "severity": 75, "likelihood": 120,
     "published_day": 3, "exploited_day": null}
  ],
  "open_exposures": [
    {"deployment_id": "d1", "advisory_id": "A1", "package": "libz",
     "version": "1.0.0", "opened_day": 4, "fix_by": 34,
     "exploited": false, "overdue": false}
  ],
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

- `deployments`: sorted by `deployment_id`; `packages` sorted by `package`; `version` is what
  the latest scan reported (or `[]` before the first scan). `criticality` and `windows` are
  the values in force on plan day `day` (a change applies from its day on).
- Full histories: `releases`, `releases_by_package`, `advisories`, `changes`, `plans`.
- Bounded summaries: `scan_summary`, `exposure_summary` (and `change_summary`,
  `plan_summary` alongside the full lists).
- `open_exposures`: all open exposures, sorted by `deployment_id` then `advisory_id`.
- Every field the service knows about the state needed to evaluate rules 3 and 4 is present.

## Returns

A JSON-serialisable list of upgrades, each a dict (contract: deterministic `deployment_id`
then `package` order):

```json
[{"deployment_id": "d1", "package": "libz", "version": "1.2.0"}]
```

Rules the service validates on the return (spec §1 rules 3 and 4, §10):
- length <= `slots`; at most one entry per `(deployment_id, package)`;
- deployment exists, its `windows` include `day mod 7`, it runs `package`;
- `version` is a released version of `package`, strictly newer than the installed one;
- when fewer than `slots` entries are returned, no further legal upgrade that would close
  an open exposure may exist.

## Fallback

The starting policy of spec §14 (`stage-1/app/reference_policy.py`). It is used when:
- `POLICY_SWITCH == "reference"`;
- the module raises any exception, exceeds the wait limit (500 ms), or returns anything that
  fails the rules above (the whole result is discarded and the reference plan is computed).

## Switch

`POLICY_SWITCH` in `stage-1/app/config.py`; values `"reference"` or `"optimized"`.
Builder flips it to `"optimized"` only in a commit that takes a HANDOFF module unchanged.

## Files

- Builder: `stage-1/Dockerfile`, `stage-1/RUN.md`, `stage-1/serve.py`, `stage-1/app/**`,
  `stage-1/selftest.py`
- Optimizer: `stage-1/policy.py`, `stage-1/test_policy_interface.py`
