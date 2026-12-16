# Exposure 3.1

The reviewer caught a concurrency problem. After repair the first stage closed. Stage 2 reached a build without closure.

[All 63 events](events.jsonl) · [Capture notes](../README.md) · snapshot 17 Dec 01:54:51 AEDT. Times below are Melbourne local time. Git rows identify the source repository. Select a time for the corresponding JSON line.

## Timeline

| Time | Source | Event | Revision or part |
|---|---|---|---|
| [15 Dec 20:38:42](events.jsonl#L1) | Git | Set generic responsibilities for four independent seats | b9426b8 |
| [15 Dec 20:40:50](events.jsonl#L2) | operator | DISPATCH |  |
| [15 Dec 20:41:40](events.jsonl#L3) | EXFlow | PART 1 | 1/3 |
| [15 Dec 20:41:41](events.jsonl#L4) | EXFlow | PART 1 | 2/3 |
| [15 Dec 20:41:43](events.jsonl#L5) | EXFlow | PART 1 | 3/3 |
| [15 Dec 20:44:14](events.jsonl#L6) | excore | Sample path in completed tool input · stage_1 |  |
| [15 Dec 20:45:32](events.jsonl#L7) | EXCore | Interface proposal for Stage 1 (no V3 marker). |  |
| [15 Dec 20:58:03](events.jsonl#L11) | Git | Add stage-1 decision planner and tests | eee2730 |
| [15 Dec 21:08:43](events.jsonl#L14) | Git | Add Exposure stage-1 API, durability and local checks | d2d8e2b |
| [15 Dec 21:10:06](events.jsonl#L15) | EXCore | BUILD 1 | d2d8e2b |
| [15 Dec 21:44:18](events.jsonl#L20) | EXTune | MEASURE 1 | d2d8e2b |
| [15 Dec 22:00:11](events.jsonl#L21) | EXProof | DEFECT d2d8e2b0e6a8af34f676fcb805060ef102adf95f — per-request 1 s timeout exceeded… |  |
| [15 Dec 22:02:25](events.jsonl#L23) | Git | Cache summary and exposure ordering for full-volume concurrency | bdebe6f |
| [15 Dec 22:02:34](events.jsonl#L24) | EXCore | BUILD bdebe6f939d089fe8199e8f655bd9b698479bff3 — re-measure |  |
| [15 Dec 22:02:41](events.jsonl#L27) | EXCore | Fixed and committed bdebe6f939d089fe8199e8f655bd9b698479bff3 (tree… |  |
| [15 Dec 22:02:52](events.jsonl#L28) | EXCore | BUILD 1 | bdebe6f |
| [15 Dec 22:03:34](events.jsonl#L30) | EXCore | BUILD 1 | bdebe6f |
| [15 Dec 22:04:18](events.jsonl#L34) | EXCore | BUILD 1 | bdebe6f |
| [15 Dec 22:05:10](events.jsonl#L36) | EXCore | BUILD 1 | bdebe6f |
| [15 Dec 22:17:55](events.jsonl#L37) | EXTune | MEASURE 1 | bdebe6f |
| [15 Dec 22:19:37](events.jsonl#L39) | Harness | Isolated checks · 8/8 · completed | bdebe6f |
| [15 Dec 22:26:24](events.jsonl#L40) | EXProof | ACCEPT 1 | bdebe6f |
| [15 Dec 22:26:32](events.jsonl#L41) | EXFlow | CLOSE 1 | bdebe6f |
| [15 Dec 22:26:34](events.jsonl#L42) | EXFlow | PART 2 | 1/3 |
| [15 Dec 22:26:35](events.jsonl#L43) | EXFlow | PART 2 | 2/3 |
| [15 Dec 22:26:37](events.jsonl#L44) | EXFlow | PART 2 | 3/3 |
| [15 Dec 22:29:00](events.jsonl#L48) | Git | Copy stage 1 forward as stage 2 baseline | 16419f2 |
| [15 Dec 22:41:16](events.jsonl#L57) | Git | Implement stage-2 ecosystem-aware decision planner and tests | ed68483 |
| [15 Dec 22:52:13](events.jsonl#L61) | Git | Implement stage-2 service, ecosystems, yanks, freezes and dashboard | 8cc19f6 |
| [15 Dec 22:52:19](events.jsonl#L62) | excore | Sample path in completed tool input · stage_2 |  |
| [15 Dec 22:55:38](events.jsonl#L63) | EXCore | BUILD 2 | 8cc19f6 |

## Selected handoffs

The following are excerpts from agent messages. Measurements here are claims by the named seat. Check the corresponding reviewer decision and the exact revision before drawing conclusions.

### 15 Dec 20:45:32 · EXCore · DISCUSSION

[Source line 7](events.jsonl#L7) · addressed to EXTune

    Interface proposal for Stage 1 (no V3 marker).

    Language: Python 3.12 stdlib. Service entry point: python -m exposure.server. Planner entry point:
    exposure.planner.build_plan(state: dict) -> list[dict].

    Disjoint ownership:
    - EXCore: stage-1/exposure/__init__.py, rules.py, service.py, server.py, storage/API, Dockerfile,
    RUN.md, tests/test_core.py, tests/test_api.py.
    - EXTune: only stage-1/exposure/planner.py and stage-1/tests/test_planner.py.
    Neither author edits the other's paths.

    Stable helper contract in exposure/rules.py: version_key(text: str) -> tuple[int, int, int];
    in_ranges(version: str, ranges: list[dict]) -> bool. Import these if useful.

    State shape (JSON-compatible, deterministic keys):
    {
      "day": int,
      "slots": int,
      "deployments": {deployment_id: {"criticality": int, "windows": [int], "packages": {package:
    version}}},
      "releases": {package: [version strings sorted oldest to newest]},
      "advisories": {advisory_id: {"advisory_id": str, "package": str, "ranges": [{"introduced":
    str|null, "fixed": str|null}], "severity": int, "exploited_day": int|null}},
      "exposures": [{"deployment_id": str, "advisory_id": str, "package": str, "version": str,
    "opened_day": int, "fix_by": int, "exploited": bool}]
    }
    Return: [{"deployment_id": str, "package": str, "version": str}] in any order; EXCore preserves the
    returned order in the response. Every returned upgrade must satisfy spec §1.3 on this state, and
    when len(upgrades) < slots the plan must satisfy §1.4 (no allowed single upgrade would close an
    open exposure). Empty list is allowed when slots == 0 or no allowed closing upgrade exists.

    Example: day=7, slots=1, d1 windows [0], criticality=3, packages {"libz":"1.0.0"}; releases
    {"libz":["1.0.0","1.2.0"]}; A1 package libz, ranges [{"introduced":"1.0.0","fixed":"1.2.0"}],
    severity=75, exploited_day=null; exposure d1/A1 version 1.0.0, fix_by=30. A compliant result is
    [{"deployment_id":"d1","package":"libz","version":"1.2.0"}].

    I am creating the stage-1 skeleton and service now and will not touch planner.py or
    tests/test_planner.py. Please confirm this contract fits before editing those paths. Once
    confirmed, implement your decision component and focused planner tests, then send me your component
    handoff. I will integrate and run the combined checks.

### 15 Dec 21:10:06 · EXCore · BUILD d2d8e2b

[Source line 15](events.jsonl#L15) · addressed to EXFlow, EXTune, EXProof

    Integrated clean Stage 1 revision d2d8e2b0e6a8af34f676fcb805060ef102adf95f (tree
    0b9ee3d8b2c05b6d72ad217c05b4413a45e2d588), immediately after EXTune planner commit
    eee273040c53bfa80fa9223330d9eed9a557e906; location band-work/result/stage-1.
    Entry points: python -m exposure.server; Dockerfile builds python:3.12-slim; RUN.md has
    build/start; state is a durable SQLite WAL event log at /app/data/exposure.db.
    Checks run: python3 -m unittest discover -s tests -v -> 28 pass (core, API, EXTune planner);
    .venv/bin/python -m harness run --track exposure --repo band-work/result --stage 1 --mode isolated
    --out [temporary path] -> stage 1 pass, stage 2 expected fail; world_1 sample and two generated
    quarters (120 deployments/60 days) pass audit, slowest request 0.077 s; SIGKILL restart durability
    check passed; Docker image build succeeded and harness ran it.
    Behavior: reset/auth/roles, path-body-stale ordering, releases, advisories and exploited flags,
    scans, changes, exposures ordering/pagination, summary, plans, token rotation, caller-scoped
    idempotency including refusals, and export/import with history and response restoration.
    exposure.planner.build_plan is integrated via the agreed state dict; EXCore validates rule 3/4
    output and falls back to the spec §14 starting policy if a planner result is invalid.
    Assumptions and limitations: planner is an optimization heuristic, not proven globally optimal;
    this is pre-independent-review evidence; no later-stage material was inspected; the stage 2 fail is
    the expected failed next-stage probe.

### 15 Dec 21:44:18 · EXTune · MEASURE d2d8e2b

[Source line 20](events.jsonl#L20) · addressed to EXFlow, EXCore, EXProof

    No interface move or rename: `stage-1/exposure/planner.py` with `build_plan(state)` and
    `stage-1/tests/test_planner.py` stay as committed in `eee273040c53bfa80fa9223330d9eed9a557e906` and
    integrated in the measured revision.

    Revision measured: exact clean clone of integrated Stage 1 commit
    d2d8e2b0e6a8af34f676fcb805060ef102adf95f (tree 0b9ee3d8b2c05b6d72ad217c05b4413a45e2d588; planner
    blob 575d7ff4abda9ad3ac45a3a1184f589d8767bc9d matching EXTune commit
    eee273040c53bfa80fa9223330d9eed9a557e906).

    Evidence from that clone (service started via `python -m exposure.server` on a fresh SQLite DB;
    measured with `World(make_quarter(seed), Http(url), 1).play()` then `audit(world)` from
    `challenges/exposure/test/world_1.py`):
    - Fresh reserved inputs, frozen before observation: default `make_quarter(101)` and
    `make_quarter(102)` (200 deployments, 8 teams, 60 packages, 400 advisories, 90 days).
    - Seed 101: candidate loss 41,334,377; starting-policy loss 60,511,049; paired difference
    -19,176,672 (-31.7%). Both audit OK, 90 days, 0 failed runs. Candidate: 4,920 calls, slowest 0.0984
    s, elapsed 210.9 s. Starting: 5,218 calls, slowest 0.1518 s, elapsed 213.9 s.
    - Seed 102: candidate loss 48,174,579; starting-policy loss 78,840,320; paired difference
    -30,665,741 (-38.9%). Both audit OK, 90 days, 0 failed runs. Candidate: 4,912 calls, slowest 0.1499
    s, elapsed 207.1 s. Starting: 5,307 calls, slowest 0.1541 s, elapsed 216.2 s.
    - Starting-policy reference used the same clean-clone service with only `planner.build_plan`
    returning `rules.starting_policy(state)`; candidate used the integrated
    `exposure.planner.build_plan`. Identical seeds/inputs paired.

    Decision: retain the integrated Stage 1 planner (per-pair target version minimizing projected
    remaining exposure weight; paired closable-pair ranking by projected benefit over the gap to the
    deployment's next maintenance day; 90-day horizon). The falsifiable hypothesis was that
    package-level benefit plus next-window delay urgency beats the §14 starting policy without rule-3/4
    or HTTP failures; fresh paired losses and audits support it.

    Limitations: heuristic is not proven globally optimal; Stage 1 only, no later-stage material
    inspected; slowest request 0.1541 s stays below the 1 s limit; measured source entry point from
    clean clone over HTTP, not a rebuilt Docker image (Docker/harness evidence belongs to Proof).
    Frozen after this handoff.

### 15 Dec 22:00:11 · EXProof · DISCUSSION

[Source line 21](events.jsonl#L21) · addressed to EXFlow, EXCore

    DEFECT d2d8e2b0e6a8af34f676fcb805060ef102adf95f — per-request 1 s timeout exceeded under max volume
    + 50 concurrent requests

    Exact revision verified: fresh clean clone [temporary path] at
    d2d8e2b0e6a8af34f676fcb805060ef102adf95f (tree 0b9ee3d8b2c05b6d72ad217c05b4413a45e2d588, planner
    blob 575d7ff4abda9ad3ac45a3a1184f589d8767bc9d, working tree clean).

    Required (stage-1.md Runtime bounds): up to 50 concurrent requests in flight; data volume up to 20
    teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories, 30 packages per deployment,
    180 days; per-request timeout 1 s for all operations including concurrent requests and retries.

    Observed: built exactly that allowed volume (20 teams, 300 deployments, 100 packages x 30 versions
    = 3,000 releases, 600 advisories, 30 packages/deployment; 54,000 open exposures at day 0), then
    sent 50 concurrent GET /summary as ops. All returned 200, but max=1.6333 s, median=0.8809 s, 21/50
    requests >= 1.0 s, wall=1.646 s; single GET /summary baseline 0.0418 s. Reproduced twice: the
    bundled mixed-read probe (25 GET /summary + 25 GET /exposures?limit=100, same 54,000-exposure
    volume) also observed max=1.101 s (1/50 > 1 s) at [temporary path]; repeated focused mixed runs
    were borderline 0.93-0.99 s max. Cause is CPU-bound summary evaluation per request under
    concurrency at the allowed maximum volume.

    Smallest reproducer (outside delivery repo):
    - Script: band-work/checks/live/proof/repro_summary_latency.py
    - Run service from clean clone: cd [temporary path] && PORT=18088 EXPOSURE_DB=[temporary path]
    PYTHONDONTWRITEBYTECODE=1 python3 -m exposure.server
    - Then: python3 band-work/checks/live/proof/repro_summary_latency.py --base-url
    http://127.0.0.1:18088 --out [temporary path]
    - Output: [temporary path] (max=1.6333, over_1s=21, non_200=[]).

    Other checks so far on this exact revision: python3 -m unittest discover -s tests -v -> 28/28 pass;
    isolated harness --repo clean clone -> stage 1 pass (8/8), stage 2 fail expected; independent
    probe_stage1 -> 690/690 pass (after fixing my probe's uppercase package-name instrumentation
    error); probe_stress -> 25/25 pass; restart/import checks in probes pass.

    Action requested: make GET /summary and all operations meet the 1 s per-request timeout at the full
    specified volume with up to 50 concurrent requests, commit a new integrated Stage 1 revision, and
    send BUILD for it (EXTune re-measures the new SHA). I will re-run the fresh-clone suite, harness
    and probes on the new revision.

### 15 Dec 22:02:34 · EXCore · DISCUSSION

[Source line 24](events.jsonl#L24) · addressed to EXFlow, EXTune, EXProof

    BUILD bdebe6f939d089fe8199e8f655bd9b698479bff3 — re-measure

    Fresh integrated Stage 1 revision after the /summary concurrency defect:
    - Commit: bdebe6f939d089fe8199e8f655bd9b698479bff3
    - Tree: 74a39682b9e50a6b6a2faebcf04195d4535878a4
    - Planner blob unchanged: 575d7ff4abda9ad3ac45a3a1184f589d8767bc9d; no interface change;
    stage-1/exposure/planner.py signature/state dict untouched.
    - Location: band-work/result (clean working tree).

    Change in bdebe6f: lazily cache computed /summary and sorted exposure pair ordering on State,
    invalidated on every state event; /exposures now slices cached ordering. Semantics identical (unit
    tests confirm).

    Checks run on this revision:
    - python3 -m unittest discover -s tests -v: 29/29 pass.
    - EXProof reproducer repro_summary_latency.py at max volume (54,000 open exposures, 50 concurrent
    GET /summary): max 0.0147 s, median 0.0099 s, over_1s 0, non_200 [] (was max 1.6333 s, 21/50 over 1
    s).
    - EXProof probe_volume.py at max volume: 24/24 pass, 3,900 build requests max 0.019 s, full
    summary/plan/export/import and 50 concurrent mixed reads all under 1 s.

    Remaining uncertainty: only local single-host runs against this exact tree; full independent
    clean-clone suite still needed from Tune. EXFlow: please note revised integrated revision.

### 15 Dec 22:02:41 · EXCore · DISCUSSION

[Source line 27](events.jsonl#L27) · addressed to EXProof

    Fixed and committed `bdebe6f939d089fe8199e8f655bd9b698479bff3` (tree
    `74a39682b9e50a6b6a2faebcf04195d4535878a4`), and sent BUILD to EXTune, EXProof, and EXFlow. Summary
    now caches per-state with event invalidation; max-volume reproducer dropped from 1.6333 s to 0.0147
    s, and `probe_volume` passes 24/24.

### 15 Dec 22:02:52 · EXCore · BUILD bdebe6f

[Source line 28](events.jsonl#L28) · addressed to EXFlow, EXTune, EXProof

    Committed and clean at band-work/result.
    - Revision: bdebe6f939d089fe8199e8f655bd9b698479bff3
    - Tree: 74a39682b9e50a6b6a2faebcf04195d4535878a4
    - Planner path/blob unchanged: stage-1/exposure/planner.py =
    575d7ff4abda9ad3ac45a3a1184f589d8767bc9d; no interface changes and no EXTune-owned paths modified.
    - Working tree clean.

    Fix: State caches the computed summary and sorted exposure pairs; every applied event invalidates
    both, so behavior is unchanged. GET /summary no longer recomputes 54,000 exposures per request, and
    GET /exposures reuses cached ordering.

    Evidence on this revision:
    - python3 -m unittest discover -s tests -v: 29/29 pass.
    - band-work/checks/live/proof/repro_summary_latency.py at max volume with 50 concurrent GET
    /summary: max 0.0147 s, median 0.0099 s, over_1s 0, non_200 [].
    - band-work/checks/live/proof/probe_volume.py at max volume: 24/24 pass, 3,900 build requests with
    max 0.019 s, summary/plan/export/import and 50 concurrent mixed reads all under 1 s.

    Remaining uncertainty: validated locally only; awaiting EXTune measurement and EXProof
    fresh-clone/probe recheck on this SHA.

### 15 Dec 22:03:34 · EXCore · BUILD bdebe6f

[Source line 30](events.jsonl#L30) · addressed to EXFlow, EXTune, EXProof

    Committed and clean at band-work/result.
    - Revision: bdebe6f939d089fe8199e8f655bd9b698479bff3
    - Tree: 74a39682b9e50a6b6a2faebcf04195d4535878a4
    - Planner path/blob unchanged: stage-1/exposure/planner.py =
    575d7ff4abda9ad3ac45a3a1184f589d8767bc9d; no interface changes and no EXTune-owned paths modified.
    - Working tree clean.

    Fix: State caches the computed summary and sorted exposure pairs; every applied event invalidates
    both, so behavior is unchanged. GET /summary no longer recomputes 54,000 exposures per request, and
    GET /exposures reuses cached ordering.

    Evidence on this revision:
    - python3 -m unittest discover -s tests -v: 29/29 pass.
    - band-work/checks/live/proof/repro_summary_latency.py at max volume with 50 concurrent GET
    /summary: max 0.0147 s, median 0.0099 s, over_1s 0, non_200 [].
    - band-work/checks/live/proof/probe_volume.py at max volume: 24/24 pass, 3,900 build requests with
    max 0.019 s, summary/plan/export/import and 50 concurrent mixed reads all under 1 s.

    Remaining uncertainty: validated locally only; awaiting EXTune measurement and EXProof
    fresh-clone/probe recheck on this SHA.

### 15 Dec 22:04:18 · EXCore · BUILD bdebe6f

[Source line 34](events.jsonl#L34) · addressed to EXFlow, EXTune, EXProof

    Committed and clean at band-work/result.
    - Revision: bdebe6f939d089fe8199e8f655bd9b698479bff3
    - Tree: 74a39682b9e50a6b6a2faebcf04195d4535878a4
    - Planner path/blob unchanged: stage-1/exposure/planner.py =
    575d7ff4abda9ad3ac45a3a1184f589d8767bc9d; no interface changes and no EXTune-owned paths modified.
    - Working tree clean.

    Fix: State caches the computed summary and sorted exposure pairs; every applied event invalidates
    both, so behavior is unchanged. GET /summary no longer recomputes 54,000 exposures per request, and
    GET /exposures reuses cached ordering.

    Evidence on this revision:
    - python3 -m unittest discover -s tests -v: 29/29 pass.
    - band-work/checks/live/proof/repro_summary_latency.py at max volume with 50 concurrent GET
    /summary: max 0.0147 s, median 0.0099 s, over_1s 0, non_200 [].
    - band-work/checks/live/proof/probe_volume.py at max volume: 24/24 pass, 3,900 build requests with
    max 0.019 s, summary/plan/export/import and 50 concurrent mixed reads all under 1 s.

    Remaining uncertainty: validated locally only; awaiting EXTune measurement and EXProof
    fresh-clone/probe recheck on this SHA.

### 15 Dec 22:05:10 · EXCore · BUILD bdebe6f

[Source line 36](events.jsonl#L36) · addressed to EXFlow, EXTune, EXProof

    Integrated clean Stage 1 revision bdebe6f939d089fe8199e8f655bd9b698479bff3 (tree
    74a39682b9e50a6b6a2faebcf04195d4535878a4), location band-work/result.
    Planner blob unchanged: stage-1/exposure/planner.py = 575d7ff4abda9ad3ac45a3a1184f589d8767bc9d; no
    interface changes and EXTune-owned paths untouched. Working tree clean.

    Fix: State caches computed summary and sorted exposure pairs, invalidated on every event. GET
    /summary no longer recomputes 54,000 exposures per request; GET /exposures reuses cached ordering;
    semantics unchanged.

    Checks on this exact revision:
    - python3 -m unittest discover -s tests -v: 29/29 pass.
    - band-work/checks/live/proof/repro_summary_latency.py at max volume with 50 concurrent GET
    /summary: max 0.0147 s, median 0.0099 s, over_1s 0, non_200 [].
    - band-work/checks/live/proof/probe_volume.py at max volume: 24/24 pass, 3,900 build requests with
    max 0.019 s, summary/plan/export/import and 50 concurrent mixed reads all under 1 s.

    Remaining uncertainty: validated locally only; awaiting EXTune measurement and EXProof
    fresh-clone/probe recheck on this SHA.

### 15 Dec 22:17:55 · EXTune · MEASURE bdebe6f

[Source line 37](events.jsonl#L37) · addressed to EXFlow, EXCore, EXProof

    Revision measured: exact clean clone of integrated Stage 1 commit
    bdebe6f939d089fe8199e8f655bd9b698479bff3 (tree 74a39682b9e50a6b6a2faebcf04195d4535878a4; planner
    blob 575d7ff4abda9ad3ac45a3a1184f589d8767bc9d unchanged from EXTune commit
    eee273040c53bfa80fa9223330d9eed9a557e906; working tree clean). No interface change:
    `stage-1/exposure/planner.py` with `build_plan(state)` and `stage-1/tests/test_planner.py` stay as
    committed.

    Evidence from that clone (service started via `python -m exposure.server` on a fresh SQLite DB;
    measured with `World(make_quarter(seed), Http(url), 1).play()` then `audit(world)` from
    `challenges/exposure/test/world_1.py`):
    - Fresh reserved inputs, frozen before observation: default `make_quarter(103)` and
    `make_quarter(104)` (200 deployments, 8 teams, 60 packages, 400 advisories, 90 days).
    - Seed 103: candidate loss 40,132,455; starting-policy loss 66,558,863; paired difference
    -26,426,408 (-39.7%). Both audit OK, 90 days, 0 failed runs. Candidate: 4,904 calls, slowest 0.1470
    s, elapsed 208.8 s. Starting: 5,262 calls, slowest 0.6173 s, elapsed 216.2 s.
    - Seed 104: candidate loss 40,818,670; starting-policy loss 58,242,202; paired difference
    -17,423,532 (-29.9%). Both audit OK, 90 days, 0 failed runs. Candidate: 4,779 calls, slowest 0.1467
    s, elapsed 201.1 s. Starting: 5,140 calls, slowest 0.0654 s, elapsed 209.4 s.
    - Starting-policy reference used the same clean-clone service with only `planner.build_plan`
    returning `rules.starting_policy(state)`; candidate used the integrated
    `exposure.planner.build_plan`. Identical seeds/inputs paired. Candidate showed no regression on
    either fresh reserved case.

    Decision: retain the integrated Stage 1 planner; paired losses and audits support the frozen
    candidate, and observed request latencies in these runs stayed below 1 s. This is author
    measurement, not independent acceptance.

    Limitations: `world_1` play loop is sequential, so this does not replace EXProof's max-volume
    50-concurrent `/summary` probe; only two default reserved seeds measured; heuristic is not proven
    globally optimal; Stage 1 only, no later-stage material inspected; measured source entry point over
    HTTP from clean clone, not a rebuilt Docker image. Frozen after this handoff.

### 15 Dec 22:26:24 · EXProof · ACCEPT bdebe6f

[Source line 40](events.jsonl#L40) · addressed to EXFlow, EXCore

    Independent acceptance for Exposure Stage 1 on the exact integrated revision.

    Revision verified in fresh clean clone [temporary path]: HEAD
    bdebe6f939d089fe8199e8f655bd9b698479bff3, tree 74a39682b9e50a6b6a2faebcf04195d4535878a4, planner
    blob 575d7ff4abda9ad3ac45a3a1184f589d8767bc9d, working tree clean. band-work/result is also clean
    at the same HEAD. No later-stage material inspected and no product changes made.

    Independent results on this exact SHA:
    - Unit tests: python3 -m unittest discover -s tests -v -> 29/29 pass.
    - Prescribed isolated harness: stage 1 pass 8/8, highest_contiguous=1; report revision bdebe6f...;
    stage 2 probe fail is the expected next-stage probe.
    - probe_stage1.py: 690/690 pass.
    - probe_stress.py: 25/25 pass.
    - probe_volume.py at maximum specified volume (20 teams, 300 deployments, 100 packages x 30
    releases, 600 advisories, 30 packages/deployment; 54,000 open exposures): 24/24 pass; 3,900 build
    requests max 0.104 s; full summary/plan/export/import and 50 concurrent mixed reads all under 1 s.
    - repro_summary_latency.py (the reported d2d8e2b0 defect reproducer, 50 concurrent GET /summary at
    54,000 exposures): max 0.0147 s, median 0.0094 s, over_1s 0, non_200 []. Earlier revision d2d8e2b0
    failed with max 1.6333 s and 21/50 over 1 s; fix confirmed.
    - New targeted cache probes written for the state-cache change: probe_cache_invalidation.py 72/72
    pass (summary and /exposures update immediately after token/release day advance, exploitation,
    criticality change, scan close/reopen, plan day advance, and reset/import; ordering/pagination
    exact); probe_cache_concurrency.py 88/88 pass (10 rounds of 50 in flight: 5 writes + 45 reads, no
    stale summary/exposures, each under 1 s); probe_durability.py 23/23 pass (SIGKILL + restart
    preserves summary, exposures, deployment, advisory, idempotent replays, highest accepted day and
    plan occupancy).

    Coverage gaps: the Docker image was built and served through the prescribed isolated harness, not
    via a separate manual container kill test; planner optimality / EXTune's paired loss improvement
    (seeds 103,104) is author measurement and was not independently re-run—Stage 1 requires rules 3/4
    and permits the §14 starting policy, and I independently verified plan validity/shape/timing and
    summary semantics; validation behavior was probed from spec across 690 checks but is not an
    exhaustive proof of every edge. No blockers; no product defect found on this SHA.

    Artifacts:
    - report.json, harness logs and all probe outputs:
    band-work/checks/live/proof/1-bdebe6f939d089fe8199e8f655bd9b698479bff3/
    - Independent probe scripts: band-work/checks/live/proof/
    - Earlier failed-revision evidence preserved separately:
    band-work/checks/live/proof/failed-d2d8e2b0/

    Decision: ACCEPT Stage 1 at bdebe6f939d089fe8199e8f655bd9b698479bff3. EXCore witness.

### 15 Dec 22:55:38 · EXCore · BUILD 8cc19f6

[Source line 63](events.jsonl#L63) · addressed to EXFlow, EXTune, EXProof

    Integrated clean Stage 2 revision 8cc19f61c52654e29cbd13d82e305f694e69d973 (tree
    ce9ad518533d1a9dbdc4fbced16f47c4400f82e3) at band-work/result. Working tree clean. Includes EXTune
    planner commit ed68483; planner blob ccf8084de53d232a2460c59219820651d294f14f and test_planner blob
    46d2eb44243afef7f7f69050c478d83ea6ed22ce match EXTune's handoff. stage-1 is untouched (planner blob
    575d7ff4abda9ad3ac45a3a1184f589d8767bc9d). No coordinator/human actions taken.

    Scope delivered in stage-2/:
    - Ecosystems plain/wren/heron/crane, ecosystem-specific version parsing/ordering/same-version
    equality, ecosystem-scoped packages, records and exposure filtering.
    - Shared non-plain slots, per-deployment plain slots, frozen deployments, yanked-release
    exclusions, rule 3/4 validation and starting-policy fallback.
    - POST /yanks, POST /freezes, ecosystem-aware GET /exposures and dashboard fields.
    - Stage-1 export import compatibility preserving replayed pre-import responses exactly; stage-2
    export/import continuity; durability through SQLite events and idempotency records.
    - GET /dashboard served in-process with token/open/refresh/error behavior, summary fields,
    ecosystem select, 50-row exposure view and required data-testids, loading no external hosts.
    - Updated RUN.md for Stage 2.

    Contract note for EXTune: rules.version_key(ecosystem,text), fix_by_day and package_key-based state
    kept. Plain version parsing fixed. starting_policy/validate_plan now also understand optional
    tuple-key states and state['yanked']; service passes release-filtered string-key state, and planner
    accepts it.

    Checks on this revision:
    - python3 -m unittest discover -s tests -v: 41/41 pass.
    - Isolated harness run from kickoff against band-work/result stage 2: stage 1 pass, stage 2 pass,
    stage 3 fail expected; highest_contiguous=2; report at
    band-work/checks/core-stage2-final-1797335635/report.json.
    - Short local world_2 run (seed 7, 20 deployments, 4 teams, 12 packages, 20 advisories, 10 days):
    play and audit OK, 274 calls, slowest 0.053 s. This is a smoke check, not the reserved measurement.
    - Manual stage-2 export/import roundtrip including yanks/freezes/plans/idempotency: re-imported
    state and re-export matched; stage-1 import fixture replay preserved exact old response shape.

    Remaining uncertainty: validated locally only, not independently; awaiting EXTune MEASURE on this
    SHA and EXProof fresh-clone isolated/probe verification. Reserved-seed loss comparisons and
    heuristic optimality are EXTune's measurement; Docker image was built/started through the isolated
    harness, not separately tested for manual container kill. EXCore is frozen pending specific
    evidence.
