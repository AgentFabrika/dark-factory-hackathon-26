# MLProof Stage 1 independent acceptance report

Revision: `a8227c88a328b355551c1c7641db60ae8dddca66` (clean tree; fresh clone at `clone/`)
`stage-1/planning.py` blob `9d523aaeb1b458eb46311605a43e63463e445437` (matches MLTune `7a5416a`).

## Prescribed harness

Command (from `/home/lab/work/starfield-buildathon-2026`):

    .venv/bin/python -m harness run --track exposure --repo /home/lab/work/band-work/checks/live/mlproof-stage1/run-a8227c8/clone --stage 1 --mode isolated --out /home/lab/work/band-work/checks/live/mlproof-stage1/run-a8227c8/harness-stage1

Result: stage 1 pass 8/8; highest contiguous stage 1; claimed stage 1; stage 2 probe fail expected.
Report: `harness-stage1/report.json`, logs `harness-stage1/stage-1.log`, `harness-stage1/stage-2.log`.

## Independent HTTP probes

`probe_api.py --base-url http://127.0.0.1:18200` -> 496 checks, 0 failed, 0 warned (`probe_api.json`).
Covers auth/roles/error envelope/check order, reset, validation boundaries, tokens/rotation,
deployments/scans/changes, exposures/pagination, plans/rules, idempotency (incl. caller reuse
across token rotation), export/import + tamper/foreign rejection, concurrency (50 reads,
racing idempotency keys/plans/scans/token issuance).

First attempt (`probe_api.first-attempt.json`) had one probe-script issue: the "overwrite state"
reset reused the same string for team id and team token (`zz`); product rejected it 422
(`ids and tokens must be unique`). Probe changed to distinct token (`zztok`) and rerun 496/496.
This cross-namespace uniqueness check is noted as an interpretation risk, not a clear defect.

## SIGKILL / restart probe

Docker image built from fresh clone; container `mlproof-s1-a8227c8` ran with `-e PORT=18201 -p 18201:18201`.
`probe_restart.py` -> 31 checks, 0 failed (`probe_restart.json`): two SIGKILL/start cycles,
health 0.14 s after first kill, state/day/advisories/tokens/idempotency replays/plan uniqueness
preserved. First attempt (`probe_restart.first-attempt.json`) had 3 probe-script errors
(stale request used rotated old token; missing Idempotency-Key on plan-dup check); fixed and rerun.

## Independent quarter-loss validation (world_1, published API)

Fresh seeds 9001-9003 not used by authors; candidate vs MLProof's independent starting-policy
reference on identical quarters (`world_9001_9003.json` vs `../world_ref_9001_9003.json`):

- 9001: 87,364,751 -> 42,210,412 (-51.68%)
- 9002: 76,655,719 -> 34,710,669 (-54.72%)
- 9003: 53,170,083 -> 25,855,428 (-51.37%)
- Total: 217,190,553 -> 102,776,509 (-114,414,044; -52.68%)
All audits clean. Slowest candidate request 0.119 s.

Largest-volume quarter: `probe_world.py --seeds 9004 --largest` -> ok, 180 days, 10,613 calls,
loss 105,089,000, audit clean, slowest request 0.0582 s, elapsed 24.75 s (`world_largest_9004.json`).

## State transfer at largest volume

After largest quarter: export 14,008,971 bytes, 0.625 s (three samples 0.623-0.627 s).
Import into a fresh service/fresh DATA_DIR: 204, 0.982 s. Re-export 0.593 s, byte-identical
(sha256 `6e71418c24bd1af2b5e2f49bb3a10a4697500a23463b4526c98250da2b70721b`).
Tampered payload and foreign/garbage documents -> 422 validation_failed, state unchanged
(`export_largest.json`, `export_after_import.json`).

## Author tests

Fresh clone: `tests/test_api.py` 6/6 OK; `tests/test_planning.py` 11/11 OK; working tree clean.

## Decision and remaining risks

Accept Stage 1 at `a8227c88a328b355551c1c7641db60ae8dddca66`; no product defects found.
Remaining risks/coverage gaps: held-out quarters/unseen distributions; reset cross-namespace
id/token uniqueness ambiguity; SQLite `synchronous=NORMAL` does not protect host power loss;
export ~0.62 s is within the 1 s budget but has limited headroom on slower hardware; concurrency
covered up to 50 reads/10-20 racing writes/50 mixed, not 50 simultaneous heavy plans.
