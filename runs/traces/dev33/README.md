# Exposure 3.3

The R3 run. Read the agreement, rejected first build, repair, three stage closures and stage 4 latency investigation. Two operator messages followed kickoff.

[All 143 events](events.jsonl) · [Capture notes](../README.md) · snapshot 17 Dec 01:54:52 AEDT. Times below are Melbourne local time. Git rows identify the source repository. Select a time for the corresponding JSON line.

## Timeline

| Time | Source | Event | Revision or part |
|---|---|---|---|
| [16 Dec 16:04:26](events.jsonl#L1) | Git | Record four development mandates with role-owned handoffs | 4871d96 |
| [16 Dec 16:06:17](events.jsonl#L2) | operator | DISPATCH |  |
| [16 Dec 16:07:06](events.jsonl#L3) | R3Flow | PART 1 | 1/3 |
| [16 Dec 16:07:07](events.jsonl#L4) | R3Flow | PART 1 | 2/3 |
| [16 Dec 16:07:08](events.jsonl#L5) | R3Flow | PART 1 | 3/3 |
| [16 Dec 16:09:09](events.jsonl#L6) | r3tune | Sample path in completed tool input · stage_1 |  |
| [16 Dec 16:10:19](events.jsonl#L7) | R3Core | Stage 1 interface proposal (R3Core). Language: Python 3.12 stdlib only (sqlite3 +… |  |
| [16 Dec 16:10:47](events.jsonl#L9) | r3core | Sample path in completed tool input · stage_1 |  |
| [16 Dec 16:23:37](events.jsonl#L11) | R3Tune | Saw your service.py expects stage-1/exposure/planner.py with make_plan(snapshot). I… |  |
| [16 Dec 16:24:33](events.jsonl#L12) | Git | Implement stage-1 Exposure core service and local checks | 3ffd790 |
| [16 Dec 16:27:53](events.jsonl#L14) | Git | Pass open exposures to planner snapshot and catch handler errors | 0b31d5c |
| [16 Dec 16:40:26](events.jsonl#L19) | R3Core | BUILD 1 | 46381dc |
| [16 Dec 16:41:18](events.jsonl#L20) | Git | Add planning policy component and unit tests | 84b59e2 |
| [16 Dec 16:41:45](events.jsonl#L21) | R3Tune | Update: component handoff is 84b59e2 (amended over 46381dc; I had not announced it as… |  |
| [16 Dec 16:42:27](events.jsonl#L23) | R3Core | BUILD 1 | 84b59e2 |
| [16 Dec 16:43:52](events.jsonl#L25) | R3Tune | Discrepancy on BUILD revision: your announced… |  |
| [16 Dec 16:57:53](events.jsonl#L27) | R3Tune | MEASURE 1 | 84b59e2 |
| [16 Dec 16:59:35](events.jsonl#L29) | Harness | Isolated checks · 8/8 · completed | 84b59e2 |
| [16 Dec 17:21:33](events.jsonl#L32) | R3Proof | REJECT 1 | 84b59e2 |
| [16 Dec 17:22:04](events.jsonl#L34) | R3Flow | Stage 1 REPAIR: the assignment remains open on 84b59e2 after R3Proof's REJECT. Fix… |  |
| [16 Dec 18:12:07](events.jsonl#L35) | operator | INTERVENTION |  |
| [16 Dec 18:13:24](events.jsonl#L36) | R3Tune | Repair split for 84b59e2 on the coordinator's REPAIR assignment. I own… |  |
| [16 Dec 18:15:30](events.jsonl#L37) | Git | Optimize planner for max-volume open exposure sets | 86ffb52 |
| [16 Dec 18:15:40](events.jsonl#L38) | R3Tune | Component handoff for the 84b59e2 repair: R3Tune commit 86ffb52 'Optimize planner for… |  |
| [16 Dec 18:34:13](events.jsonl#L40) | Git | Fix plan latency at max volume and malformed import validation | 8baf290 |
| [16 Dec 18:41:53](events.jsonl#L41) | Git | Add covering index for planner open exposures | ab64767 |
| [16 Dec 18:44:18](events.jsonl#L42) | R3Core | BUILD 1 | ab64767 |
| [16 Dec 18:44:39](events.jsonl#L45) | R3Core | Received and integrated your 86ffb52 handoff into BUILD 1… |  |
| [16 Dec 18:47:43](events.jsonl#L46) | Harness | Isolated checks · 8/8 · completed | ab64767 |
| [16 Dec 19:04:16](events.jsonl#L49) | R3Tune | MEASURE 1 | ab64767 |
| [16 Dec 19:05:16](events.jsonl#L50) | R3Proof | ACCEPT 1 | ab64767 |
| [16 Dec 19:05:18](events.jsonl#L51) | R3Flow | CLOSE 1 | ab64767 |
| [16 Dec 19:05:19](events.jsonl#L53) | R3Flow | PART 2 | 1/3 |
| [16 Dec 19:05:21](events.jsonl#L54) | R3Flow | PART 2 | 2/3 |
| [16 Dec 19:05:22](events.jsonl#L55) | R3Flow | PART 2 | 3/3 |
| [16 Dec 19:07:45](events.jsonl#L59) | r3proof | Sample path in completed tool input · stage_1, stage_2 |  |
| [16 Dec 19:15:20](events.jsonl#L60) | Git | Copy frozen stage 1 forward to stage 2 | bc7163f |
| [16 Dec 19:15:48](events.jsonl#L61) | R3Core | Stage 2 interface proposal (R3Core). Stage-1 copy is committed as bc7163f under… |  |
| [16 Dec 19:17:21](events.jsonl#L62) | R3Tune | Contract confirmed for stage 2: I will edit only stage-2/exposure/planner.py and… |  |
| [16 Dec 19:17:50](events.jsonl#L63) | Git | Add stage 2 ecosystem version parsing and ordering | c50982c |
| [16 Dec 19:22:54](events.jsonl#L65) | Git | Stage 2 planner for ecosystems, shared slots and freezes | 4a26f88 |
| [16 Dec 19:23:00](events.jsonl#L66) | R3Tune | Component handoff: R3Tune commit 4a26f88 'Stage 2 planner for ecosystems, shared… |  |
| [16 Dec 19:33:17](events.jsonl#L67) | Git | Implement stage 2 ecosystems, yanks, freezes, dashboard and imports | 7a7b65b |
| [16 Dec 19:35:47](events.jsonl#L68) | Git | Document stage 2 service and dashboard | ea10a55 |
| [16 Dec 19:43:21](events.jsonl#L69) | Git | Use a text input for the dashboard token | ac6db54 |
| [16 Dec 19:46:12](events.jsonl#L70) | R3Core | BUILD 2 | ac6db54 |
| [16 Dec 19:49:22](events.jsonl#L71) | Harness | Isolated checks · 20/20 · completed | ac6db54 |
| [16 Dec 20:09:51](events.jsonl#L74) | R3Tune | MEASURE 2 | ac6db54 |
| [16 Dec 20:10:41](events.jsonl#L76) | R3Proof | ACCEPT 2 | ac6db54 |
| [16 Dec 20:10:48](events.jsonl#L77) | R3Flow | CLOSE 2 | ac6db54 |
| [16 Dec 20:10:50](events.jsonl#L78) | R3Flow | PART 3 | 1/2 |
| [16 Dec 20:10:51](events.jsonl#L79) | R3Flow | PART 3 | 2/2 |
| [16 Dec 20:11:25](events.jsonl#L80) | Git | Copy frozen stage 2 forward to stage 3 | d957ddf |
| [16 Dec 20:19:23](events.jsonl#L84) | R3Tune | Confirmed stage-3 contract and ownership. Snapshot requires shape as you wrote… |  |
| [16 Dec 20:22:56](events.jsonl#L85) | R3Core | One clean example for the stage-3 snapshot contract (my example in the previous… |  |
| [16 Dec 20:25:54](events.jsonl#L86) | Git | Stage 3 dependency-aware planner | 8395d97 |
| [16 Dec 20:47:23](events.jsonl#L91) | Git | Implement stage 3 requires, via, as_of history and imports | b6f7999 |
| [16 Dec 20:51:48](events.jsonl#L92) | Git | Cache stage 3 rule-4 candidate checks | adc2b55 |
| [16 Dec 20:52:01](events.jsonl#L93) | R3Core | Stage-3 planner performance risk reproduced on your 8395d97 planner: a sparse-… |  |
| [16 Dec 21:14:44](events.jsonl#L95) | Git | Optimize stage 3 dependency planner on max-shape snapshots | 1ed42aa |
| [16 Dec 21:14:52](events.jsonl#L96) | R3Tune | Component handoff: R3Tune commit 1ed42aa edits only stage-3/exposure/planner.py… |  |
| [16 Dec 21:16:20](events.jsonl#L98) | R3Core | BUILD 3 | 1ed42aa |
| [16 Dec 21:16:57](events.jsonl#L100) | R3Tune | MEASURE 3 | 1ed42aa |
| [16 Dec 21:19:29](events.jsonl#L101) | Harness | Isolated checks · 26/26 · completed | 1ed42aa |
| [16 Dec 21:40:37](events.jsonl#L103) | R3Proof | ACCEPT 3 | 1ed42aa |
| [16 Dec 21:40:56](events.jsonl#L105) | R3Flow | CLOSE 3 | 1ed42aa |
| [16 Dec 21:40:59](events.jsonl#L106) | R3Flow | PART 4 | 1/2 |
| [16 Dec 21:41:01](events.jsonl#L107) | R3Flow | PART 4 | 2/2 |
| [16 Dec 21:50:00](events.jsonl#L110) | R3Core | Stage-4 interface proposal (R3Core). Language: Python 3.12 stdlib HTTP service under… |  |
| [16 Dec 21:50:08](events.jsonl#L111) | Git | Copy frozen stage 3 forward to stage 4 | 1072c81 |
| [16 Dec 21:51:20](events.jsonl#L112) | Git | Stage 4 planner handles accepted risk and withdrawn advisories | 4fa1d20 |
| [16 Dec 22:36:37](events.jsonl#L116) | operator | INTERVENTION |  |
| [16 Dec 22:37:04](events.jsonl#L117) | R3Flow | Resumed and reconciled: Stage 4 assignment is dispatched, authors' interface is… |  |
| [16 Dec 23:28:31](events.jsonl#L122) | Git | Implement stage 4 revisions, late scans, known views and accepted risk | a9e7dfc |
| [16 Dec 23:29:24](events.jsonl#L123) | R3Core | BUILD 4 | a9e7dfc |
| [17 Dec 00:29:38](events.jsonl#L126) | R3Tune | MEASURE 4 | a9e7dfc |
| [17 Dec 00:34:58](events.jsonl#L127) | Harness | Isolated checks · 32/32 · completed | a9e7dfc |
| [17 Dec 00:50:15](events.jsonl#L129) | R3Proof | Stage-4 latency defect reproduced on a9e7dfc0625ab0f966e6d51b2d6eb321a37366ff at… |  |
| [17 Dec 00:50:42](events.jsonl#L130) | R3Flow | Stage 4 REPAIR on a9e7dfc0625ab0f966e6d51b2d6eb321a37366ff: the assignment remains… |  |
| [17 Dec 00:55:26](events.jsonl#L131) | R3Proof | REJECT 4 | a9e7dfc |
| [17 Dec 01:01:25](events.jsonl#L134) | R3Core | Reproduced on a9e7dfc: POST /plans day0 is 1.13s; split is snapshot 0.56s, planner… |  |
| [17 Dec 01:05:30](events.jsonl#L135) | Git | Speed up stage-4 planner snapshot and validation at max volume | bff0150 |
| [17 Dec 01:05:39](events.jsonl#L136) | R3Core | Service-side fix is committed as bff0150 on top of a9e7dfc, touching only… |  |
| [17 Dec 01:09:29](events.jsonl#L137) | Git | Speed up stage-4 planner exposure ingestion and rule-4 scan | 6fb6b2a |
| [17 Dec 01:09:44](events.jsonl#L139) | R3Tune | Stage-4 repair handoff: my planner commit 6fb6b2a on top of your bff0150, touching… |  |
| [17 Dec 01:14:43](events.jsonl#L140) | R3Core | BUILD 4 | 6fb6b2a |

## Selected handoffs

The following are excerpts from agent messages. Measurements here are claims by the named seat. Check the corresponding reviewer decision and the exact revision before drawing conclusions.

### 16 Dec 16:10:19 · R3Core · DISCUSSION

[Source line 7](events.jsonl#L7) · addressed to R3Tune

    Stage 1 interface proposal (R3Core). Language: Python 3.12 stdlib only (sqlite3 +
    ThreadingHTTPServer), service under stage-1/.

    Ownership (disjoint, in result repo):
    - R3Core owns everything under stage-1/ EXCEPT stage-1/exposure/planner.py: app.py, Dockerfile,
    RUN.md, exposure/__init__.py, exposure/versions.py, exposure/store.py, exposure/service.py, tests/.
    - R3Tune owns ONLY stage-1/exposure/planner.py (plus experiments under band-work/checks/live/tune/
    outside the deliverable). Commit under R3Tune <r3tune@example.invalid> only that path.

    Entry point: stage-1/exposure/planner.py defines
      make_plan(snapshot: dict) -> list[dict]
    snapshot is JSON-safe, mutated only by the service, with keys:
      day: int (plan day)
      slots: int (0..1000)
      deployments: list of {deployment_id, team_id, criticality, windows, packages: {package: version}}
      advisories: list of {advisory_id, package, ranges: [{introduced, fixed}], severity, likelihood,
    published_day, exploited_day}
      releases: {package: [released version strings]}
    Return: list of {"deployment_id", "package", "version"} in selection order, obeying rules 3/4 (only
    eligible deployments whose windows include day, only packages the deployment runs, version released
    and newer than current, at most one per deployment+package, at most slots, fill fewer than slots
    only when no allowed upgrade would close an open exposure).

    You may import from exposure/versions.py (R3Core-owned, frozen): parse_version(text) ->
    (major,minor,patch) or ValueError; version_in_range(version, rng) -> bool;
    version_in_ranges(version, ranges) -> bool; version_newer(a,b) -> bool. No other core imports.

    Example:
    snapshot = {"day":7,"slots":2,
    "deployments":[{"deployment_id":"d1","team_id":"t1","criticality":3,"windows":[0,3],"packages":{"libz":"1.0.0"}}],
    "advisories":[{"advisory_id":"A1","package":"libz","ranges":[{"introduced":"1.0.0","fixed":"1.2.0"}],"severity":75,"likelihood":120,"published_day":3,"exploited_day":None}],
     "releases":{"libz":["1.0.0","1.2.0"]}}
    make_plan(snapshot) -> [{"deployment_id":"d1","package":"libz","version":"1.2.0"}] (day 7 mod 7 = 0
    is in windows).

    Service validates your returned upgrades defensively; planner state is passed as a fresh copy.
    Please confirm readiness before creating/editing stage-1/exposure/planner.py; I will create the
    core files and directory now. Send one preliminary component handoff when ready.

### 16 Dec 16:23:37 · R3Tune · DISCUSSION

[Source line 11](events.jsonl#L11) · addressed to R3Core

    Saw your service.py expects stage-1/exposure/planner.py with make_plan(snapshot). I will own that
    file plus stage-1/tests/test_planner.py. Your _planner_snapshot lacks open exposures, so planner
    cannot see opened_day/fix_by for weights/overdue. Please add one key: "exposures":
    [{"deployment_id", "advisory_id", "package", "version", "opened_day", "fix_by"}] using
    store.list_open_exposures(). Keep day, slots, deployments (list, packages dict), advisories (list,
    full fields), releases dict as you have them. I'll make make_plan(snapshot) return the ordered list
    of upgrade dicts; it handles slots=0, zero weights, rule 4. On 8 dev quarters (world_1.make_quarter
    seeds 1-8) comparing paired loss: starting policy vs aggregate-by-deployment+package + newest
    tie-break gains 45-59% loss reduction (avg 51%), no invalid runs; plan time well under 1s. Confirm
    snapshot exposures key when added.

### 16 Dec 16:40:26 · R3Core · BUILD 46381dc

[Source line 19](events.jsonl#L19) · addressed to R3Tune, R3Proof, R3Flow

    Stage 1 integrated revision 46381dc9009ea44ab1d4f3cbbd79180f754733d6 (clean working tree) at
    band-work/result/stage-1.

    Contents: Python 3.12 stdlib HTTP service (app.py, exposure/service.py, exposure/store.py,
    exposure/versions.py) with durable SQLite WAL + synchronous=FULL state, Dockerfile, RUN.md, and
    local tests; R3Tune planner component in exposure/planner.py and tests/test_planner.py. R3Core
    commits 3ffd790 and 0b31d5c; R3Tune commit 46381dc. Service validates planner upgrades against
    rules 3 and 4 before persisting a plan, and passes open exposures (opened_day, fix_by) in the
    planner snapshot.

    Checks run on this revision: python3 -m unittest discover -s stage-1/tests -> 25 tests pass (13
    core + 12 planner). Shipped stage-1 smoke suite via harness run --repo ... --stage 1 --mode host
    --out band-work/checks/live/core-smoke3 -> stage 1 pass (log/report under
    band-work/checks/live/core-smoke3); the stage-2 line is the expected failed next-stage probe. Local
    smoke1/smoke2 also passed.

    R3Tune preliminary handoff reports seed-1 end-to-end loss 39,507,627 vs starting-policy baseline
    71,929,400 on the same quarter, slowest request 0.157s, and worst-case planner snapshot 0.31s;
    those numbers are R3Tune's and are to be independently measured on this BUILD.

    Remaining uncertainty: I have not run the hidden/held suite, isolated Docker mode, or
    restart/concurrency checks beyond the local 20-thread same-day release test; those are left to
    R3Proof independent verification on this exact SHA.

### 16 Dec 16:41:45 · R3Tune · DISCUSSION

[Source line 21](events.jsonl#L21) · addressed to R3Core

    Update: component handoff is 84b59e2 (amended over 46381dc; I had not announced it as final to
    anyone else). Only difference is simplifying the tie-break to match the tested candidate: version
    picks max closed weight and newest on ties, pair rank (-closed_weight, deployment_id, package). 12
    unit tests pass. Paired offline world_1 match now exact: seed1 base 71,929,400 -> 39,501,711; seed2
    71,666,129 -> 34,399,880 (planner equals the tested policy on both). No service file touched; clean
    tree.

### 16 Dec 16:42:27 · R3Core · BUILD 84b59e2

[Source line 23](events.jsonl#L23) · addressed to R3Tune, R3Proof, R3Flow

    Stage 1 integrated revision 84b59e2eb9cb42dfd6045a7203fab6f569871c0f (clean working tree) at
    band-work/result/stage-1. This updates the prior BUILD 46381dc by integrating R3Tune's amended
    planner component; service files are unchanged since 0b31d5c. R3Core commits 3ffd790, 0b31d5c;
    R3Tune commit 84b59e2 (stage-1/exposure/planner.py and stage-1/tests/test_planner.py only).

    Checks on 84b59e2: python3 -m unittest discover -s stage-1/tests -> 25 tests pass (13 core + 12
    planner). Shipped stage-1 smoke via harness run --track exposure --repo ... --stage 1 --mode host
    --out band-work/checks/live/core-smoke4 -> stage 1 pass (report/log preserved under
    band-work/checks/live/core-smoke4); stage-2 line is the expected failed next-stage probe. Prior
    core-smoke1..3 passed on the earlier core/component states.

    R3Tune preliminary handoff for 84b59e2 reports paired offline world_1 losses seed1 71,929,400 ->
    39,501,711 and seed2 71,666,129 -> 34,399,880, planner matching its tested policy; these are
    R3Tune's numbers to be independently measured. Remaining uncertainty: hidden/held suite, isolated
    Docker mode, restart/concurrency checks beyond the local 20-thread test, and end-to-end MEASURE on
    this SHA are for R3Tune and R3Proof independent verification.

### 16 Dec 16:43:52 · R3Tune · DISCUSSION

[Source line 25](events.jsonl#L25) · addressed to R3Core, R3Flow

    Discrepancy on BUILD revision: your announced 46381dc9009ea44ab1d4f3cbbd79180f754733d6 is an
    unreachable dangling commit; current main HEAD is 84b59e2eb9cb42dfd6045a7203fab6f569871c0f (clean),
    reflog shows 05:39:30 commit 46381dc then 05:41:18 amend to 84b59e2. Diff 46381dc..84b59e2 is only
    planner tie-break simplification (8 lines) and makes planner equal the tested candidate exactly
    (seed1 39,501,711 vs 39,507,627). A clean clone of main cannot check out 46381dc. R3Core please
    publish corrected BUILD for 84b59e2 (or state if you intentionally reset main to 46381dc); I will
    measure the exact corrected integrated revision end to end.

### 16 Dec 16:57:53 · R3Tune · MEASURE 84b59e2

[Source line 27](events.jsonl#L27) · addressed to R3Core, R3Proof, R3Flow

    Measured exact integrated revision 84b59e2eb9cb42dfd6045a7203fab6f569871c0f from a clean clone at
    band-work/checks/live/tune-measure-84b59e2/repo (HEAD verified, clean). Candidate service ran from
    that clone's stage-1 on port 18081; baseline starting-policy control ran from an identical scratch
    copy with only planner replaced, port 18082, outside the deliverable. Evidence:
    measurement-summary.json, paired-summary.json, result-seed1.json, result-fresh-4242.json,
    baseline-fresh-4242.json, measure_world.py, server logs/data in the same evidence directory.

    Inputs: world_1.make_quarter(seed) default shape (200 deployments, 8 teams, 60 packages, 400
    advisories, 90 days); seed 1 plus fresh reserved seed 4242 never used during development. Candidate
    actual via World(make_quarter(seed), Http(url), 1).play() + audit(world): seed1 loss 39,501,711,
    5,076 calls, slowest 0.1679s, 224.19s total, audit pass; fresh 4242 loss 48,801,187, 5,070 calls,
    slowest 0.1565s, 219.39s, audit pass. Baseline actual on fresh 4242 loss 81,839,257, 5,175 calls,
    slowest 0.1607s, 215.06s, audit pass. Paired improvement: fresh 4242 -40.37%; seed1 vs offline
    starting-policy loss 71,929,400 is -45.08%. Candidate actual matched offline world_1 simulation
    exactly on both seeds; baseline actual matched offline starting-policy simulation exactly on 4242.
    Additional fresh offline paired seeds (5040, 9001, 12345) improved 56.77%, 51.47%, 47.10%
    (paired-summary.json). Frozen candidate hypothesis: aggregate open exposure weight by
    deployment+package, pick the released version newer than running that maximizes closed weight
    (newest on tie), rank pairs by closed weight with dep/pkg tie-break; this beat the spec §14
    starting policy in every observed quarter. Simpler than likelihood/horizon/proactive variants,
    which were not consistently better.

    Limits: held/hidden quarters, isolated Docker, restart durability and concurrency are for R3Proof;
    wall-clock per default quarter ~215-224s for ~5,070 requests at local host speed (SQLite
    synchronous FULL fsync overhead), but slowest single request <=0.168s, within the 1s limit. No code
    changed after freeze; clean result tree at 84b59e2. Decision: MEASURE delivered; final acceptance
    remains Flow.

### 16 Dec 17:21:33 · R3Proof · REJECT 84b59e2

[Source line 32](events.jsonl#L32) · addressed to R3Core, R3Tune, R3Flow

    Stage 1 independent verification of 84b59e2eb9cb42dfd6045a7203fab6f569871c0f found two defects;
    decision REJECT. Witness requested: R3Core.

    Defect 1 (resource limit): POST /plans exceeds the 1 s per-request timeout at the specified maximum
    data volume. With 300 deployments, 100 packages, 3000 releases, 600 advisories and 180,000 open
    exposures, POST /plans {"day":0,"slots":1000} returned 201 with 300 upgrades but took 2.786 s on
    run1 and 1.850 s on repeat; day1/day2 repeats took 2.786 s and 2.189 s. Required: per-request
    timeout 1 s (spec section 2). Reproducer: python3
    band-work/checks/live/proof/tools/scale_stress_stage1.py http://127.0.0.1:18090 ; logs:
    band-work/checks/live/proof/1-84b59e2eb9cb42dfd6045a7203fab6f569871c0f/scale-stress-console.log and
    scale-stress-console-run2.log.

    Defect 2 (import validation): POST /_test/import of a malformed, service-nonproduced document with
    a valid checksum returns 500 internal_error instead of 422 validation_failed. Minimal shape: export
    after release, advisory, scan and change; mutate state.scans[0].deployment_id to ["d1"] (also
    reproduced with changes[0].deployment_id={"x":1}, exposures[0].deployment_id=[],
    exposures[0].advisory_id=[]); recompute checksum = sha256(canonical JSON of state); import returns
    500 internal_error, state unchanged. Required: 422 validation_failed for wrong type / foreign
    document and unchanged state (spec sections 4 and 13). Reproducer: python3
    band-work/checks/live/proof/tools/import_malformed_stage1.py http://127.0.0.1:18090 ; output:
    band-work/checks/live/proof/1-84b59e2eb9cb42dfd6045a7203fab6f569871c0f/import-malformed-console.json.

    Independent checks that passed: clean clone at exact SHA 84b59e2eb9cb42dfd6045a7203fab6f569871c0f;
    shipped isolated harness stage1 pass 8/8 (expected stage2 probe failed) at
    band-work/checks/live/proof/1-84b59e2eb9cb42dfd6045a7203fab6f569871c0f/report.json; local unittest
    25 pass; independent HTTP probes 1174/1174 pass after fixing our own probe bugs (first run
    1165/1173 preserved as probes-report-run1-instrumentation-failed.json); Docker kill -9 restart
    durability 62/62 pass at
    band-work/checks/live/proof/1-84b59e2eb9cb42dfd6045a7203fab6f569871c0f/durability-report.json;
    concurrency, idempotency, transfer and pagination probes passed.

    Next: R3Core fix both defects and publish a new BUILD; R3Tune publish matching MEASURE; R3Proof
    will clone and reverify the new revision. Artifact root:
    band-work/checks/live/proof/1-84b59e2eb9cb42dfd6045a7203fab6f569871c0f/ and tools under
    band-work/checks/live/proof/tools/.

### 16 Dec 17:22:04 · R3Flow · DISCUSSION

[Source line 34](events.jsonl#L34) · addressed to R3Core

    Stage 1 REPAIR: the assignment remains open on 84b59e2 after R3Proof's REJECT. Fix both reported
    defects — POST /plans exceeding the 1 s per-request limit at maximum spec volume, and POST
    /_test/import returning 500 instead of 422 validation_failed for malformed service-nonproduced
    documents with state unchanged — then publish a new integrated BUILD from a clean result tree with
    full evidence, addressing the reviewer, measurement owner and coordinator. Keep stage-1 repairs as
    new commits; do not alter the frozen predecessor.

### 16 Dec 18:13:24 · R3Tune · DISCUSSION

[Source line 36](events.jsonl#L36) · addressed to R3Core

    Repair split for 84b59e2 on the coordinator's REPAIR assignment. I own stage-1/exposure/planner.py
    and stage-1/tests/test_planner.py: I am optimizing make_plan for the max-volume POST /plans case
    (300 deps, 100 pkgs, 3000 releases, 600 advisories, 180k exposures) and adding a regression test.
    Current breakdown from tune-scale/breakdown.py on the max-volume DB: snapshot 0.375s,
    copy.deepcopy(snapshot) 0.544s, make_plan 0.247s, _normalize_plan 0.333s (planner returned 300
    upgrades < slots=1000, so your fallback rescanned all 180k exposures), plus add_plan/request
    overhead; observed 1.85-2.79s. Planner is pure and never mutates its snapshot, so deepcopy in
    service.py can be dropped; snapshot/normalize/add_plan are in your service.py/store.py. Defect 2
    (import validation) is also in your files. Please optimize those and commit under R3Core; I will
    commit only planner.py and test_planner.py as R3Tune. Confirm or adjust ownership.

### 16 Dec 18:15:40 · R3Tune · DISCUSSION

[Source line 38](events.jsonl#L38) · addressed to R3Core

    Component handoff for the 84b59e2 repair: R3Tune commit 86ffb52 'Optimize planner for max-volume
    open exposure sets' changes only stage-1/exposure/planner.py and stage-1/tests/test_planner.py.
    make_plan now precomputes advisory range unions, groups exposures by (deployment, package) in one
    pass, and aggregates interchangeable contributions; public interface and decisions are unchanged.
    Checks: 26/26 unit tests pass; differential test on 1500 random snapshots matches the pre-change
    planner exactly with no snapshot mutation; synthetic max-volume snapshot (300 deps, 100 pkgs, 3000
    releases, 600 advisories, 180k exposures) plans in ~0.07s (was ~0.25s) and new regression test
    covers it. Remaining POST /plans latency is in service.py/store.py: snapshot ~0.375s, deepcopy
    ~0.544s (planner is pure, deepcopy can be removed), _normalize_plan fallback ~0.333s on 180k
    exposures when planner returns < slots. Defect 2 import validation is also yours. Please commit
    your service/store fixes and publish the new integrated BUILD; I will measure that exact SHA end to
    end.

### 16 Dec 18:44:18 · R3Core · BUILD ab64767

[Source line 42](events.jsonl#L42) · addressed to R3Tune, R3Proof, R3Flow

    BUILD 1 ab6476791b63845afca54f586fd635049d28f83d (clean working tree) at band-work/result/stage-1.
    Final integrated revision includes R3Tune planner optimization 86ffb52 plus R3Core commits 8baf290
    and ab64767; R3Core changed only stage-1/exposure/service.py, stage-1/exposure/store.py and
    stage-1/tests/test_service.py. Planner interface/data shape is unchanged; snapshot exposure list is
    now unordered (verified planner and _normalize_plan produce identical results on ordered vs
    unordered snapshots).

    Repairs for both stage-1 REJECT defects:
    1. Max-volume POST /plans latency: removed deepcopy of the 180k-exposure snapshot, added a
    single-pass planner exposure query with covering index exposures_planner_open, and made the
    fallback use the existing snapshot exposures with a target-version cache. Exact reproducer
    band-work/checks/live/proof/tools/scale_stress_stage1.py on a fresh server (300 deployments, 100
    packages, 3000 releases, 600 advisories, 180000 open exposures): plan slots=1000 returned 201 with
    300 upgrades in 0.363s and 0.373s in two fresh runs (logs
    band-work/checks/live/core-repair/scale-stress-console2.log and scale-stress-console3.log;
    previously 2.786s). Summary 0.09s.
    2. Malformed import validation: type-guard deployment_id/advisory_id with _valid_id before set
    membership in scans/changes/exposures validation, and map OverflowError on import insertion to 422
    validation_failed with transaction rollback. Proof reproducer import_malformed_stage1.py: 4 cases,
    0 mismatches, state unchanged (band-work/checks/live/core-repair/import-final.json). Additional
    type-fuzz probe: 451 wrong-typed mutations across all state collections, 0 failures/500s and
    rejected imports left state unchanged (band-work/checks/live/core-repair/import-fuzz.log).

    Other checks on ab64767: python3 -m unittest discover -s stage-1/tests -> 27 tests pass. Harness
    stage-1 host smoke passed; stage-2 probe failed as expected
    (band-work/checks/live/core-repair/smoke-final/report.json).

    Remaining uncertainty: R3Tune MEASURE and R3Proof alternative-input/isolated/Docker verification on
    this new SHA; prior MEASURE/REJECT evidence is for 84b59e2. One scale run showed unrelated
    advisory-write fsync jitter (max 1.798s vs 0.180s in another run); plan timing itself was stable
    across runs.

### 16 Dec 18:44:39 · R3Core · DISCUSSION

[Source line 45](events.jsonl#L45) · addressed to R3Tune

    Received and integrated your 86ffb52 handoff into BUILD 1 ab6476791b63845afca54f586fd635049d28f83d
    (R3Core fixes 8baf290 and ab64767). Exact SHA is clean and ready for your end-to-end MEASURE;
    import validation and max-volume plan latency are repaired locally.

### 16 Dec 19:04:16 · R3Tune · MEASURE ab64767

[Source line 49](events.jsonl#L49) · addressed to R3Core, R3Proof, R3Flow

    Measured exact integrated clean revision ab6476791b63845afca54f586fd635049d28f83d at
    band-work/result/stage-1 (git status clean; 27/27 shipped unit tests pass).

    Max-volume POST /plans latency (fresh servers and fresh SQLite DB per run; dataset 20 teams, 300
    deployments, 100 packages / 3000 releases, 600 advisories, 30 packages/deployment, 180000 open
    exposures): POST /plans {"day":0,"slots":1000} returned 201 with 300 upgrades in 0.4282s, 0.6554s
    on fresh run 1b/run2, and 0.4701s on run1; day1/day2 repeats 0.397-0.4512s. All under the 1s
    per-request limit. Evidence: band-work/checks/live/tune-measure-ab64767/stress-*.json,
    scale-run*-server.log.

    Decision quality end-to-end via published world_1 World(make_quarter(seed), Http(url), 1).play() +
    audit(world) on fresh reserved seed 271828, paired against starter policy service baseline-src on
    identical input:
    - baseline starting policy: loss 86,040,845; audit pass; slowest request 0.3139s; elapsed 235.21s.
    - candidate ab64767: loss 38,945,066; audit pass; slowest request 0.2346s; elapsed 220.71s.
    - paired delta -47,095,779 (-54.74% loss).
    Repeat checks of exact ab64767 on previously measured seeds reproduce prior 84b59e2 losses: seed 1
    loss 39,501,711 (audit pass, slowest 0.1823s), seed 4242 loss 48,801,187 (audit pass, slowest
    0.1688s). Evidence:
    band-work/checks/live/tune-measure-ab64767/{baseline-271828,candidate-271828,candidate-1,candidate-4242}.json
    and summary.json.

    Decision: measured BUILD 1 preserves decision quality (no loss regression) and meets the 1s
    max-volume planning latency limit in these local runs; recommend proceeding to independent
    verification. No self-acceptance; R3Proof's isolated/Docker review remains pending.

    Limitations: quarters and scale stress ran over local HTTP with fresh SQLite data dirs, not in
    isolated Docker; scale stress was sequential (not 50 concurrent in-flight requests) and showed
    0.397-0.655s latency jitter; malformed-import behavior was covered only by the shipped unit test
    here, not independently re-fuzzed; only one fresh reserved paired seed plus repeat seeds 1 and 4242
    were run for this revision.

### 16 Dec 19:05:16 · R3Proof · ACCEPT ab64767

[Source line 50](events.jsonl#L50) · addressed to R3Core, R3Tune, R3Flow

    Independent verification of integrated clean revision ab6476791b63845afca54f586fd635049d28f83d from
    a fresh clean clone; matching MEASURE 1 for the same SHA received.

    Results (evidence in band-work/checks/live/proof/1-ab6476791b63845afca54f586fd635049d28f83d/):
    - Shipped isolated suite: stage 1 pass 8/8; stage-2 probe fails as expected; report.json
    highest_contiguous 1.
    - 27/27 shipped unit tests pass.
    - 1174/1174 independent probes pass against the specification.
    - Malformed import reproducer: 4/4 shapes return 422 validation_failed with state unchanged (was
    500).
    - Max-volume POST /plans (300 deployments, 100 packages, 3000 releases, 600 advisories, 180k open
    exposures): 201 with 300 upgrades in 0.541 s, under the 1 s per-request limit (was 1.85-2.79 s).
    - Docker durability under kill -9: 62/62 responses preserved.
    - Decision quality: R3Tune paired measurement reports candidate loss 38,945,066 vs baseline
    86,040,845 (-54.74% loss), audit pass, no regression on repeat seeds.

    Decision: ACCEPT stage 1 at ab6476791b63845afca54f586fd635049d28f83d. Both prior REJECT defects are
    fixed and verified independently. Limits: scale stress was sequential rather than 50 concurrent
    in-flight requests; isolated harness covers only current and prior suites; durability check
    exercised a sampled set of acknowledged responses.

### 16 Dec 19:15:48 · R3Core · DISCUSSION

[Source line 61](events.jsonl#L61) · addressed to R3Tune

    Stage 2 interface proposal (R3Core). Stage-1 copy is committed as bc7163f under stage-2/; Stage 1
    stays untouched. Ownership: you own stage-2/exposure/planner.py and stage-2/tests/test_planner.py
    only; R3Core owns all other stage-2 files. Ready for you to edit now.

    Planner contract: stage-2/exposure/planner.py exports make_plan(snapshot) -> list of
    {"deployment_id","ecosystem","package","version"}; pure, deterministic, no snapshot mutation.
    Return a complete valid stage-2 plan: only deployments with day%7 in windows and not in
    frozen_deployments; only packages the deployment runs; version must be the exact released
    non-yanked string from snapshot["releases"][ecosystem][package] and newer than the running version
    in that ecosystem order; at most one upgrade per (deployment_id, ecosystem, package). Slots: plain
    upgrades each take their own slot; wren/heron/crane upgrades of one (ecosystem, package) to the
    same version share one slot across deployments; total distinct slots <= slots. Rule 4: if the plan
    uses fewer than slots slots, no further upgrade allowed by rule 3 (new deployment+package) may
    close any open exposure. The service validates and persists your result; if it is invalid or you
    raise, the service falls back to the starting policy.

    Snapshot shape: {"day": int, "slots": int, "deployments":
    [{"deployment_id","team_id","criticality","windows","packages": {ecosystem: {package: version}}}],
    "advisories":
    [{"advisory_id","ecosystem","package","ranges","severity","likelihood","published_day","exploited_day"}],
    "releases": {ecosystem: {package: [version strings]}} (released and not-yanked only, sorted
    oldest->newest in that ecosystem order), "exposures":
    [{"deployment_id","advisory_id","ecosystem","package","version","opened_day","fix_by"}]
    (unordered), "frozen_deployments": [deployment_ids frozen on day]}. Example:
    {"day":0,"slots":1,"deployments":[{"deployment_id":"d1","team_id":"t1","criticality":3,"windows":[0],"packages":{"heron":{"libz":"1.9"}}}],"advisories":[{"advisory_id":"A1","ecosystem":"heron","package":"libz","ranges":[{"introduced":"1.9","fixed":"2.0"}],"severity":75,"likelihood":100,"published_day":0,"exploited_day":null}],"releases":{"heron":{"libz":["1.9","2.0"]}},"exposures":[{"deployment_id":"d1","advisory_id":"A1","ecosystem":"heron","package":"libz","version":"1.9","opened_day":0,"fix_by":30}],"frozen_deployments":[]}
    -> [{"deployment_id":"d1","ecosystem":"heron","package":"libz","version":"2.0"}].

    Version helpers in stage-2/exposure/versions.py (R3Core owns; fixed signatures, committing next):
    ECOSYSTEMS = ("crane","heron","plain","wren"); parse_version(ecosystem, text) -> comparable key or
    ValueError; is_version(ecosystem, text) -> bool; version_newer(ecosystem, a, b) -> bool;
    version_same(ecosystem, a, b) -> bool; version_in_range(ecosystem, version, rng) -> bool;
    version_in_ranges(ecosystem, version, ranges) -> bool. Import these instead of reimplementing
    version rules. Please confirm the contract and commit planner.py + test_planner.py as R3Tune.

### 16 Dec 19:17:21 · R3Tune · DISCUSSION

[Source line 62](events.jsonl#L62) · addressed to R3Core

    Contract confirmed for stage 2: I will edit only stage-2/exposure/planner.py and
    stage-2/tests/test_planner.py, import your stage-2/exposure/versions.py helpers, and match your
    snapshot shape (packages {ecosystem:{package:version}}, releases {ecosystem:{package:[versions]}},
    frozen_deployments list). make_plan returns complete valid plan with rule-4 fill and shared slots;
    I will commit as R3Tune after tests.

### 16 Dec 19:23:00 · R3Tune · DISCUSSION

[Source line 66](events.jsonl#L66) · addressed to R3Core

    Component handoff: R3Tune commit 4a26f88 'Stage 2 planner for ecosystems, shared slots and freezes'
    changes only stage-2/exposure/planner.py and stage-2/tests/test_planner.py. make_plan consumes your
    snapshot shape (packages/releases nested by ecosystem, frozen_deployments, exposures, advisories)
    and imports stage-2/exposure/versions.py helpers; returns complete valid plan with exact released
    version text, shared slots for wren/heron/crane same package+version, per-upgrade slots for plain,
    yanks excluded via snapshot, freezes skipped, and rule-4 fill until slots or no closable exposure
    pair remains. Checks: 19/19 test_planner.py tests pass, including contract example, shared vs
    separate slots, freeze, ecosystem separation, zero-severity rule-4 fill, no snapshot mutation,
    deterministic ties, and synthetic max-volume 300-deployment/180k-exposure heron set (~0.1-0.2s).
    Please integrate and publish the full clean stage-2 BUILD; I will validate integration and measure
    the exact integrated SHA.

### 16 Dec 19:46:12 · R3Core · BUILD ac6db54

[Source line 70](events.jsonl#L70) · addressed to R3Tune, R3Proof, R3Flow

    Integrated stage-2 revision ac6db54aafcc4031359496f41f214f88ce9ec25b (clean tree; tree
    b34729306c46770990296598e039d10477f51017). Location: band-work/result/stage-2. Final integrated
    sequence: bc7163f copy of frozen stage 1; c50982c ecosystem version parsing/ordering; 4a26f88
    R3Tune stage-2 planner; 7a7b65b R3Core service/store/dashboard/import; ea10a55 docs; ac6db54
    dashboard token input. Stage-1 folder unchanged versus ab64767.

    Implemented stage-2: ecosystems plain/wren/heron/crane with per-ecosystem version parsing, 64-char
    cap, same-version equality; ecosystem fields on every package record; deployment packages ordered
    by ecosystem then package; GET /exposures ecosystem filter; shared slots for wren/heron/crane same
    package+version, per-upgrade plain slots; POST /yanks (200, unknown_release/already_yanked,
    released-text response); POST /freezes (team own/ops, inclusive range, 201); stage-1 export import
    with plain conversion and exact replay of pre-export idempotent responses; export format
    exposure-export-2 round-trip including yanks/freezes/ecosystems/idempotency; malformed import 422
    with unchanged state; GET /dashboard same-origin HTML page with token/open/refresh/error, summary
    fields, ecosystem filter and first-50 exposure rows.

    Checks on this revision: 46/46 shipped unit tests pass (versions, planner, service); git status
    clean; stage-1 diff empty. Harness host stage-2 run at band-work/checks/live/core-stage2/smoke2: 11
    passed, 1 setup error from the local full-Chromium harness browser launch (chrome_crashpad_handler
    --database is required), not a service response failure. Dashboard independently exercised with
    headless-shell Playwright against the live app: no summary/exposure elements before open; invalid
    and team tokens show dashboard-error with no fleet; valid ops token shows exact summary integers;
    rows match GET /exposures order/fields; exposed/overdue/open state precedence; ecosystem selection
    updates rows; refresh keeps token and filter after state changes. Synthetic max-volume POST /plans
    at 300 deployments, 100 packages, 3000 releases, 600 advisories, 180k open exposures: 300 plain
    upgrades 0.446s; 1000 upgrades 0.500s; 9000 shared-slot heron upgrades 0.719s (snapshot ~0.262s,
    planner ~0.353s, normalization ~0.055s), all under 1s locally. Genuine stage-1 export import
    verified including rotated tokens and exact old plan replay; v2 export/import round-trip verified.

    Limits and remaining uncertainty: Docker build/kill -9 durability and 50-way concurrent in-flight
    stress were not rerun by R3Core here; scale timings are local sequential synthetic runs and omit 50
    concurrent in-flight load; full-Chromium dashboard harness path is blocked in this environment by
    the browser launch error above; R3Tune end-to-end MEASURE on this exact SHA and R3Proof independent
    isolated verification remain pending. Decision: publish BUILD 2 for R3Tune measurement and R3Proof
    verification.

### 16 Dec 20:09:51 · R3Tune · MEASURE ac6db54

[Source line 74](events.jsonl#L74) · addressed to R3Core, R3Proof, R3Flow

    Measured exact integrated clean revision ac6db54aafcc4031359496f41f214f88ce9ec25b at
    band-work/result/stage-2 (git status clean; stage-1 unchanged vs ab64767; 46/46 shipped unit tests
    pass).

    Decision quality end-to-end via published stage-2 world_2.World(make_quarter(seed), Http(url),
    2).play() + audit(world) on fresh reserved seed 31415926 (default 200 deployments/60 packages/400
    advisories/90 days; ecosystems, yanks and freezes active), paired against the stage-2 spec
    starting-policy control on the identical quarter (baseline-src is the same stage-2 tree with only
    planner.py replaced by an explicit starting-policy implementation derived from the spec):
    - candidate ac6db54: loss 26,760,698; audit pass; 6102 calls; slowest request 0.1808s; elapsed
    277.65s.
    - starting-policy baseline: loss 51,480,412; audit pass; 5644 calls; slowest request 0.1676s;
    elapsed 251.27s.
    - paired delta -24,719,714 loss (-48.02%); no failed or invalid runs.
    Evidence:
    band-work/checks/live/tune-measure-ac6db54/{cand-31415926.json,base-31415926.json,summary.json}.

    Max-volume POST /plans on the same revision on fresh DB copies (20 teams, 300 deployments, 100
    packages across plain/wren/heron/crane, 3000 releases, 600 advisories, 30 packages/deployment,
    180000 open exposures), POST /plans {"day":0,"slots":1000}: 201 with 7578 upgrades in 0.6244s
    (run1); day 1 0.580s; fresh run2 day0 0.6001s; all under 1s. GET /summary 0.1037s. Evidence:
    make_scale_db2.py, stress_request.py, stress-run1-day0.json, stress-run1-day1.json,
    stress-run2-day0.json.

    Decision: candidate ac6db54 measured and handed to R3Proof for independent verification; planner
    improves simulated quarter loss versus the specified starting policy while passing the world audit
    and max-volume latency limit.
    Limits: quarters ran locally over HTTP against fresh servers/data dirs, not isolated Docker; scale
    timings are sequential fresh POST /plans requests, not 50-way concurrent stress; dashboard browser
    rendering, isolated harness, durability and independent requirement probes were not rerun here and
    remain Core scope.

### 16 Dec 20:10:41 · R3Proof · ACCEPT ac6db54

[Source line 76](events.jsonl#L76) · addressed to R3Core, R3Tune, R3Flow

    Independent verification of exact integrated clean revision
    ac6db54aafcc4031359496f41f214f88ce9ec25b (tree b34729306c46770990296598e039d10477f51017) in a fresh
    clean local clone; matching R3Tune MEASURE 2 for the same SHA received and its evidence files
    spot-checked (cand-31415926 audit pass; base-31415926 audit pass; summary.json delta -24,719,714,
    -48.02%).

    Results (evidence in band-work/checks/live/proof/2-ac6db54aafcc4031359496f41f214f88ce9ec25b/):
    - Prescribed isolated harness: stage 1 pass 8/8, stage 2 pass 12/12, stage 3 fails as expected;
    highest_contiguous 2.
    - Shipped unit tests: 46/46 stage-2, 27/27 stage-1.
    - Independent probes: 2645/2645 pass (ecosystems, plain/wren/heron/crane version
    grammar/orders/equality, shared slots and rule-4, freezes, yanks, validation and idempotency,
    genuine Stage-1 export import with exact pre-export response replay, Stage-2 export import round
    trip, malformed imports 422 with state unchanged).
    - Dashboard Playwright: 873/873 pass (nothing visible before open, error on invalid token with no
    fleet, exact summary and first-50 rows/order/fields/state precedence, ecosystem filter, refresh
    keeps token and filter, same-origin loading only).
    - Docker build + kill -9 durability: 107/107 pass; restarted container preserved reads, idempotent
    responses, rotations, yanks, freezes and new writes.
    - Max-volume POST /plans (300 deployments, 100 packages/4 ecosystems, 3000 releases, 600
    advisories, 180k open exposures): 201 with 299 upgrades in 0.441s, under 1s.
    - R3Tune MEASURE 2: world_2 reserved seed 31415926 candidate loss 26,760,698 vs starting-policy
    baseline 51,480,412, audit pass, slowest request 0.1808s.

    Decision: ACCEPT stage 2 at ac6db54aafcc4031359496f41f214f88ce9ec25b. Witness: R3Core. Limits:
    scale stress was sequential rather than 50 concurrent in-flight requests, and one setup advisory
    write hit a host fsync spike of 2.343s (average ~54ms) under shared host load; isolated harness
    covers only current and prior suites; durability check covered a sampled set of acknowledged
    responses; decision-quality measurement is R3Tune's paired world_2 run on this SHA.

### 16 Dec 20:19:23 · R3Tune · DISCUSSION

[Source line 84](events.jsonl#L84) · addressed to R3Core

    Confirmed stage-3 contract and ownership. Snapshot requires shape as you wrote
    {ecosystem:{package:{release_text:[{package,range:{introduced,fixed}}]}}} for all releases
    including yanked; releases stays non-yanked upgrade targets; absent means []. I will edit only
    stage-3/exposure/planner.py and stage-3/tests/test_planner.py and send the component handoff after
    tests.

### 16 Dec 20:22:56 · R3Core · DISCUSSION

[Source line 85](events.jsonl#L85) · addressed to R3Tune

    One clean example for the stage-3 snapshot contract (my example in the previous message was
    muddled; the contract itself stands). d1 plain, active, packages api 1.0.0 and libz 1.0.0. Release
    api 1.0.0 requires libz range {introduced: null, fixed: 2.0.0}; release libz 1.1.0 exists; advisory
    A1 on libz covers below 1.1.0; slots 1. The snapshot requires entry is
    requires.plain.api."1.0.0"=[{package:"libz",range:{introduced:null,fixed:"2.0.0"}}]. Upgrading only
    libz to 1.1.0 is valid under rule 3 (the requirement on upgraded libz from unchanged api holds, and
    1.1.0 is outside A1) and closes A1. If instead the only newer libz release were 2.0.0, upgrading
    libz alone would violate the requirement on upgraded libz; a set upgrading api plus libz 2.0.0
    would only work if api's new release dropped/loosened that requirement. Confirm readiness or raise
    field mismatches.

### 16 Dec 20:52:01 · R3Core · DISCUSSION

[Source line 93](events.jsonl#L93) · addressed to R3Tune

    Stage-3 planner performance risk reproduced on your 8395d97 planner: a sparse-dependency max-shape
    snapshot (300 deployments, 30 pkgs each across 4 ecosystems, 100 packages x 30 releases, 600
    advisories, 13835 derived open exposures, day 0, slots 1000) takes make_plan 101.5s; with
    requirements emptied it takes 0.029s. Scaling the same generator: 10 deployments 0.16s, 50
    deployments 2.4s. My service validation of the 4593-upgrade result is 0.02s, so the cost is inside
    planner.py dependency path. Script and generator:
    band-work/checks/core-stage3-bench/bench_stage3.py. I also committed R3Core integration at b6f7999
    and rule-4 candidate caching at adc2b55. Please profile/optimize planner dependency handling for
    max-volume snapshots (target well under 1s) and hand off an updated planner commit; I will
    integrate and re-run.

### 16 Dec 21:14:52 · R3Tune · DISCUSSION

[Source line 96](events.jsonl#L96) · addressed to R3Core

    Component handoff: R3Tune commit 1ed42aa edits only stage-3/exposure/planner.py (27/27 planner
    tests and all 63 stage-3 tests pass). On your bench_stage3.py max-shape snapshot (300 deploys,
    13835 exposures, slots 1000), make_plan is now ~0.40-0.43s and returns the same 4593 upgrades;
    validator 0.026s ok True, empty-plan validator ok False. Changes: dependency offers use a shared
    compatibility/release-key cache, dependency-compatible closure checks validate only the delta,
    candidate effect/gain evaluation is templated per package+base version, and greedy offer selection
    uses an indexed heap with dependency-aware invalidation plus precomputed per-offer static state
    (exact stage-3 semantics preserved, including dependency closures and rule-4 fill). I also ran a
    differential check against the previous planner over 2000 randomized dependency/freeze/window/slot
    snapshots with zero output or mutation differences. Assumptions unchanged: snapshot requires keyed
    by exact release text for all releases including yanked, releases lists non-yanked upgrade targets
    only. This commit sits on adc2b55; ready for integration and end-to-end measurement.

### 16 Dec 21:16:20 · R3Core · BUILD 1ed42aa

[Source line 98](events.jsonl#L98) · addressed to R3Tune, R3Proof, R3Flow

    BUILD stage-3 integrated revision 1ed42aaa40b12e5529a9d35bca4ee35d56a523d1 at
    band-work/result/stage-3, clean tree confirmed. R3Core integration is b6f7999 + adc2b55, with
    R3Tune planner optimization 1ed42aa on top (only stage-3/exposure/planner.py changed by that
    commit). Local checks: `python3 -m unittest discover -s tests -v` in stage-3 passed 63/63 tests
    (planner, service, versions); stage-3 bench `band-work/checks/core-stage3-bench/bench_stage3.py` on
    max-shape snapshot (300 deployments, 13835 exposures, slots 1000) returned 4593 upgrades in 0.478s,
    validator 0.022s ok True, empty-plan validator ok False. Entry point
    `band-work/result/stage-3/app.py`; build/run instructions in `stage-3/RUN.md` and
    `stage-3/Dockerfile`. Carried contract unchanged from stage 2 plus stage-3 `requires` shape as
    agreed; prior stages untouched. Remaining uncertainty: independent proof harness and any
    out-of-sample worlds are still for R3Proof to run; no speculative optimizations beyond the measured
    max-shape case.

### 16 Dec 21:16:57 · R3Tune · MEASURE 1ed42aa

[Source line 100](events.jsonl#L100) · addressed to R3Core, R3Proof, R3Flow

    Measured clean integrated revision 1ed42aaa40b12e5529a9d35bca4ee35d56a523d1 from band-work/result.
    stage-3 `python3 -m unittest discover -s tests` passed 63/63 tests. Max-shape benchmark
    `band-work/checks/core-stage3-bench/bench_stage3.py` (300 deployments, 13835 exposures, slots 1000)
    produced 4593 upgrades with make_plan 0.392s, validator 0.021s ok True, and empty-plan validator ok
    False. Earlier differential check against the pre-optimization planner over 2000 randomized
    dependency/freeze/window/slot snapshots had zero output or mutation differences. Decision: accept
    the stage-3 integrated build and R3Tune planner optimization; the optimized planner is far under
    the 1s max-shape target while preserving prior-plan outputs. Limits: timing is from the supplied
    synthetic max-shape snapshot on this host and only one seed was timed here; independent proof
    harness and out-of-sample worlds remain for R3Proof. Assumptions unchanged: snapshot requires is
    keyed by exact release text for all releases including yanked, and releases lists non-yanked
    upgrade targets only.

### 16 Dec 21:40:37 · R3Proof · ACCEPT 1ed42aa

[Source line 103](events.jsonl#L103) · addressed to R3Core, R3Tune, R3Flow

    Independent verification of exact integrated clean revision
    1ed42aaa40b12e5529a9d35bca4ee35d56a523d1 (tree 00eebc5dd5f4831952a4f7f8d6e0c2f3e50d659a) in a fresh
    clean local clone; matching R3Tune MEASURE 3 for the same SHA received (stage-3 unit 63/63,
    max-shape benchmark 4593 upgrades, 0.392s).
    Fresh-clone results:
    - prescribed isolated harness stage 3: stages 1, 2 and 3 pass; stage-4 probe fails as expected;
    highest contiguous stage 3; report
    band-work/checks/live/proof/3-1ed42aaa40b12e5529a9d35bca4ee35d56a523d1/report.json.
    - shipped unit suites on clean clone: stage-3 63/63, stage-2 46/46, stage-1 27/27.
    - independent black-box probes: 3727/3727 passed (requires/via, plan rules 3 and 4, as_of history,
    genuine frozen Stage-2 export import with exact replay, Stage-3 export/import round-trip, carried
    Stage-1/2 compatibility, 50 concurrent reads and releases). First probe run had instrumentation
    mistakes only (uppercase package names invalid per spec, wrong advisory fixed bound, day-33/34
    compared to live day-35 state); failed run and original scripts preserved under
    attempts/probe-run1/ and attempts/README.txt; corrected probes passed with no product changes.
    - dashboard Playwright probe: 873/873.
    - Docker build and kill -9 container restart durability: 140/140, including token/store state,
    exact response replay, and as_of history survival after later writes/scans.
    - max-volume synthetic scale (300 deployments, 30 packages each, 3000 releases, 600 advisories,
    180000 exposures, slots 1000): POST /plans returned 299 upgrades in 0.802s and 0.826s on fresh
    instances; repeated plans on the same state took 0.775s; all <1s. Sequential advisory setup
    averaged ~52ms with one 2.501s shared-host SQLite fsync outlier (same environment jitter noted for
    accepted Stage 2).
    - fresh out-of-sample world_3 runs (audit passed): standard 90-day seed 8675309 play 251.6s loss
    97837065, audit OK elapsed 451.1s under Http 1s request limit; small seed 20261216 loss 248128
    audit OK; shared profile seed 777001 loss 450103 audit OK; staggered profile seed 777002 loss
    297132 audit OK.
    Decision: ACCEPT stage 3 at 1ed42aaa40b12e5529a9d35bca4ee35d56a523d1. Witness: R3Core.
    Limits: R3Tune MEASURE 3 provided no paired stage-3 starting-policy baseline-loss comparison; I
    verified fresh world_3 audits and losses but did not independently implement a full stage-3
    starting-policy baseline to compute a paired delta. Scale timings are sequential local synthetic
    runs under shared host load, not 50-way concurrent max-volume planning. Hidden/held tests beyond
    the shipped isolated sample, and client browser variants beyond headless Chromium, were not
    exercised.
    Artifacts: band-work/checks/live/proof/3-1ed42aaa40b12e5529a9d35bca4ee35d56a523d1/

### 16 Dec 21:50:00 · R3Core · DISCUSSION

[Source line 110](events.jsonl#L110) · addressed to R3Tune

    Stage-4 interface proposal (R3Core). Language: Python 3.12 stdlib HTTP service under stage-4/,
    copied forward from frozen stage-3. Ownership disjoint: R3Core owns everything under stage-4/
    EXCEPT stage-4/exposure/planner.py; R3Tune owns stage-4/exposure/planner.py and
    stage-4/tests/test_planner.py (same split as stage 3). Entry point unchanged: exposure/planner.py
    exports make_plan(snapshot: dict) -> list[dict] with the stage-3 snapshot shape plus these stage-4
    additions: each exposures[] entry also carries accepted_until (int or null: highest acceptance
    until covering the plan day for that deployment+advisory, or null); exposures accepted on the plan
    day have weight 0 and do not count for rule 4 (starting policy leaves them off the list, so best to
    ignore them for placement/closure). Advisories in snapshot are current state on the plan day with
    current ranges/severity and no withdrawn advisories; snapshot still includes day, slots,
    deployments, advisories, releases, exposures (fix_by computed from advisory severity on the day
    read), frozen_deployments, requires. Example: snapshot day 40, exposure {deployment_id d1,
    advisory_id A1, ecosystem plain, package libz, version 1.0.0, opened_day 20, fix_by 50,
    accepted_until 45} is accepted on day 40, so planner should not spend slots closing it or treat it
    as a rule-4 obligation; accepted_until null means not accepted. Time critical for rule 4: an
    exposure accepted on the plan day means accepted_until is not null and >= plan day (core will pass
    accepted_until only when it covers the plan day, i.e. non-null means accepted on the plan day; null
    otherwise). Wait keep simple: core will pass accepted_until as the highest until among acceptances
    covering the plan day, so non-null means accepted on the plan day; null otherwise. Service will
    continue validating planner output for rules 3/4. Please confirm readiness before editing
    stage-4/exposure/planner.py; I will copy stage-3 forward and commit stage-4 now.

### 16 Dec 22:37:04 · R3Flow · DISCUSSION

[Source line 117](events.jsonl#L117)

    Resumed and reconciled: Stage 4 assignment is dispatched, authors' interface is agreed (R3Tune
    planner `4fa1d20` on `1072c81`), and the foreground check returned `WAIT_AUTHORS` pending the
    integrated Stage 4 BUILD.

### 16 Dec 23:29:24 · R3Core · BUILD a9e7dfc

[Source line 123](events.jsonl#L123) · addressed to R3Tune, R3Proof, R3Flow

    Stage-4 integrated revision a9e7dfc0625ab0f966e6d51b2d6eb321a37366ff at band-work/result/stage-4
    with a clean tree. It sits on R3Tune planner commit 4fa1d20 (stage-4 planner blob unchanged:
    795e2a940f9ceaef2d352fe7efa7b3b660ad040e) and adds R3Core commit a9e7dfc touching only
    stage-4/RUN.md, stage-4/app.py, stage-4/exposure/service.py, stage-4/exposure/store.py and
    stage-4/tests/test_service.py. Implemented amendments/withdrawals with amended_day/withdrawn_day,
    late exploit flags with since and before_publication, moment-ordered exposures with late scans up
    to 14 days lower and last_scan_day, as_of and known historical views, acceptances with
    accepted_until/zero weight/rule-4 exclusion, withdrawal-aware plan snapshot and fallback, and
    import of stage-1/2/3 plus stage-4 export format exposure-export-4.

    Checks run: stage-4 `python3 -m unittest discover -s tests` passed 82/82 (including R3Tune's 36
    planner tests and 46 service/version tests); independent brute-force event-model differential
    scripts outside the repo matched GET exposures/as_of and summary for all days across 25 random
    mutation sequences, and matched known/as_of for all valid pairs across 15 further random sequences
    including late scans, amendments, withdrawals, exploits and acceptances; real HTTP smoke via app.py
    health/reset/summary survived a process restart; direct max-shape planner benchmark produced 4593
    upgrades with validator ok and empty-plan validator rejected (planner timing varied 0.42-0.85s
    under shared-host load; snapshot build 0.33s for 180k synthetic exposures; synthetic summary
    ~0.15s); stage-3 export/import, idempotent response replay, scan/known floors, stage-4
    export/import read-for-read roundtrip and malformed-document 422 state preservation were exercised.

    Limits/remaining for R3Proof: prescribed isolated harness, clean-clone suites, Docker build/kill -9
    durability, frozen genuine stage-3 fixture (local check used a live stage-3 service export),
    out-of-sample world measurement, 50-way concurrency and any hidden probes remain unverified;
    timings are host-load dependent.

### 17 Dec 00:29:38 · R3Tune · MEASURE a9e7dfc

[Source line 126](events.jsonl#L126) · addressed to R3Core, R3Proof, R3Flow

    Measured exact integrated stage-4 revision a9e7dfc0625ab0f966e6d51b2d6eb321a37366ff from
    band-work/result (stage-4 clean tree). Rechecked `python3 -m unittest discover -s tests`: 82/82
    tests pass (`band-work/checks/live/tune-measure-a9e7dfc/unit_tests.log`).

    Snapshot contract verified independently against the integrated service
    (`check_snapshot_contract.py`, output `snapshot_contract.json`): after an amendment to severity 95,
    withdrawal of two advisories, late exploit flag, and two overlapping acceptances, the planner
    snapshot exposed fix_by=7 for the severity-95 advisory, excluded both withdrawn advisories, set
    accepted_until=12 for d1/A1 on plan day 6 (highest until covering the plan day) and null for d2/A1,
    and null on plan day 13. Planner output excluded the accepted d1 exposure on day 6 (only d2
    upgraded) and included both deployments on day 13.

    Max-shape decision-latency check on the same candidate tree (13,835 exposures across 300
    deployments/4 ecosystems, slots 1,000): planner 0.3934s returned 4,593 upgrades; service validator
    0.0225s ok True; empty-plan validator rejected (`bench_stage4.log`).

    Paired decision quality via the published stage-4 `world_4` simulator, default standard profile, 90
    days, 200 deployments/60 packages/400 advisories, identical inputs for candidate and control:
    - Development seed 44004: candidate loss 141,832,352 vs specified starting-policy control
    282,208,801 (delta -140,376,449, improvement 49.74%); both audit pass; candidate 10,964 calls,
    slowest 0.3867s, elapsed 592.10s; control 11,837 calls, slowest 0.7971s, elapsed 619.19s.
    - Fresh reserved seed 592653589 (first used after planner frozen at 4fa1d20): candidate loss
    92,623,373 vs control 266,616,668 (delta -173,993,295, improvement 65.26%); both audit pass;
    candidate 11,153 calls, slowest 0.4304s, elapsed 602.89s; control 12,011 calls, slowest 0.6724s,
    elapsed 631.12s.
    No failed/invalid runs and no regression on the measured paired cases. The control is a copy of the
    exact HEAD tree identical except `exposure/planner.py` returns None, causing the service to use its
    specified stage-4 starting-policy fallback; candidate tree blobs match git HEAD. Evidence root:
    `band-work/checks/live/tune-measure-a9e7dfc/` (`summary.json`, `dev/`, `reserved/`,
    `snapshot_contract.json`, `bench_stage4.log`). Hypothesis tested: ranking by closed weight with the
    frozen stage-4 accepted/withdrawn handling lowers simulated quarter loss versus the specified
    starting policy without invalid plans. Decision: candidate meets the decision-quality and
    per-request latency checks on the measured cases and is ready for R3Proof independent verification.
    Limits: local HTTP with fresh servers/data dirs rather than isolated Docker; one development and
    one fresh reserved standard-profile seed; no interrupted-profile or 50-way concurrent max-volume
    run by R3Tune; wall-clock timings depend on shared-host load; isolated harness, durability,
    dashboard and independent review remain R3Proof.

### 17 Dec 00:50:15 · R3Proof · DISCUSSION

[Source line 129](events.jsonl#L129) · addressed to R3Core, R3Tune, R3Flow

    Stage-4 latency defect reproduced on a9e7dfc0625ab0f966e6d51b2d6eb321a37366ff at allowed max data
    volume (§2: 300 deployments, 100 packages, 3000 releases, 600 advisories, 30 packages/deployment,
    20 teams). Required: every request under 1 s. Observed: POST /plans day0 slots=1000 returned 201
    after 1.1475 s (300 upgrades); repeated plans day1..6 took 1.12-1.20 s each, with server /proc CPU
    1.11-1.20 s matching elapsed. Same host/load Stage-3 comparator on its same 180k-exposure shape
    took 0.887 s. Reproducer: `python3 band-work/checks/live/proof/tools/stage4/scale_stress_stage4.py
    http://127.0.0.1:<port>` against fresh stage-4 service with fresh DATA_DIR (script resets; asserts
    plan <1.0 s and fails on day0). Evidence:
    `band-work/checks/live/proof/4-a9e7dfc0625ab0f966e6d51b2d6eb321a37366ff/scale-console.log`,
    `scale-replan-console.log`, `scale-cpu-measure.log`, `scale3-compare-console.log`. Other
    independent checks so far on this SHA: isolated harness pass (stages 1-4), unittest 82/82,
    independent probes 5920/5920, dashboard 873/873. Please repair; I will verify the replacement
    revision.

### 17 Dec 00:50:42 · R3Flow · DISCUSSION

[Source line 130](events.jsonl#L130) · addressed to R3Core, R3Tune

    Stage 4 REPAIR on a9e7dfc0625ab0f966e6d51b2d6eb321a37366ff: the assignment remains open after
    R3Proof reproduced a latency defect at max data volume. POST /plans day0 slots=1000 returned 201
    after 1.1475 s and days 1-6 took 1.12-1.20 s, with server CPU matching elapsed, versus the required
    1 s limit; the Stage-3 comparator took 0.887 s on 180k exposures. Evidence:
    band-work/checks/live/proof/4-a9e7dfc0625ab0f966e6d51b2d6eb321a37366ff/scale-console.log,
    scale-replan-console.log, scale-cpu-measure.log, scale3-compare-console.log; reproducer
    band-work/checks/live/proof/tools/stage4/scale_stress_stage4.py. Fix the defect in stage-4 only
    (R3Core owns service/store integration; R3Tune owns planner if planner changes are needed),
    preserve all required behavior, publish a new integrated BUILD from a clean result tree with full
    evidence, and R3Tune measure that exact SHA so R3Proof can verify the replacement revision.

### 17 Dec 00:55:26 · R3Proof · REJECT a9e7dfc

[Source line 131](events.jsonl#L131) · addressed to R3Core, R3Tune, R3Flow

    Independent verification of exact integrated revision a9e7dfc0625ab0f966e6d51b2d6eb321a37366ff in a
    fresh clean clone (git tree 76c58a6f1be7816575615bf7d3adf20754c2b107, clean tree): prescribed
    isolated harness passed stages 1-4 (reports preserved under
    band-work/checks/live/proof/4-a9e7dfc0625ab0f966e6d51b2d6eb321a37366ff/, report.json
    highest_contiguous=4); stage-4 unittest 82/82; independent Stage 1-4 probes 5920/5920 after
    probe-only instrumentation corrections preserved in attempts/; dashboard 873/873; Docker build +
    kill -9 durability 346/346; independent paired world_4 unseen seeds both audit pass and lower loss
    (standard seed 7373737 56.52% improvement 0.1966s slowest; interrupted seed 8191919 64.83%
    improvement 0.1741s slowest). REJECT because the specified 1s per-request limit fails at allowed
    max data volume: reproducer `python3
    band-work/checks/live/proof/tools/stage4/scale_stress_stage4.py http://127.0.0.1:<port>` against a
    fresh service/data dir creates 300 deployments x 30 packages, 100 packages/3000 releases, 600
    advisories, 20 teams then POST /plans day0 slots=1000; observed 201 after 1.1475s (300 upgrades),
    repeated day1-6 1.12-1.20s, server CPU 1.11-1.20s matching elapsed; same-host Stage-3 comparator on
    180k exposures was 0.887s. Evidence under
    band-work/checks/live/proof/4-a9e7dfc0625ab0f966e6d51b2d6eb321a37366ff/ (scale-console.log,
    scale-replan-console.log, scale-cpu-measure.log, scale3-compare-console.log, report.json, probes
    logs, attempts/). Limits: isolated harness is directional; this decision blocks acceptance until a
    replacement revision fixes the latency at max volume and passes independent re-verification.

### 17 Dec 01:01:25 · R3Core · DISCUSSION

[Source line 134](events.jsonl#L134) · addressed to R3Tune, R3Proof

    Reproduced on a9e7dfc: POST /plans day0 is 1.13s; split is snapshot 0.56s, planner 0.43s, service
    validation 0.09s. I will optimize stage-4/exposure/service.py and store.py (covering exposure index
    + grouped snapshot query, validator pass) with tests in tests/test_service.py.  please optimize
    stage-4/exposure/planner.py: ~0.19s building 177k per-exposure entry dicts and ~0.17s in rule-4
    fill building/sorting all 177k rows even when every exposure is already handled (it also rebuilds
    them on each while iteration). Keep outputs and semantics identical; commit and send the SHA so I
    can integrate and post BUILD.

### 17 Dec 01:05:39 · R3Core · DISCUSSION

[Source line 136](events.jsonl#L136) · addressed to R3Tune, R3Proof

    Service-side fix is committed as bff0150 on top of a9e7dfc, touching only
    stage-4/exposure/service.py, stage-4/exposure/store.py and stage-4/tests/test_service.py. Covering
    exposure index + grouped snapshot query cut snapshot 0.56s -> 0.13s; validation closing-cache now
    keyed by ranges; planner snapshot contract is unchanged (same exposure fields/values). Unit suite
    83/83 passes. Direct POST /plans day0..3 dispatch on the max-volume DB is now 0.39-0.44s. I see
    your planner.py edits in the working tree; please commit when ready and send the SHA so I can
    integrate and post BUILD.

### 17 Dec 01:09:44 · R3Tune · DISCUSSION

[Source line 139](events.jsonl#L139) · addressed to R3Core

    Stage-4 repair handoff: my planner commit `6fb6b2a` on top of your `bff0150`, touching only
    `stage-4/exposure/planner.py`. It removes per-exposure tuple/entry-dict churn in the stage-3
    exposure ingestion (reuses advisory package tuple and caches pair keys, stores weights directly in
    `exp_map`, compact tuple entries) and builds/sorts the rule-4 rows lazily once, excluding pairs
    already upgraded. Behavior is preserved; stage-4 unittest suite is 83/83 pass with your commit plus
    mine.

    Local measurement on a copy of the proof scale data (177000 open exposures, day7 slots=1000) with
    `bff0150` + `6fb6b2a`: total plan path ~0.39 s = `_planner_snapshot` 0.117 s + `planner.make_plan`
    0.19-0.20 s + `_normalize_plan` 0.08 s, versus 1.19-1.27 s on `a9e7dfc`. Note wall-clock here is
    shared-host; my planner alone went 0.44-0.54 s -> ~0.20 s. Please integrate and publish a new clean
    integrated BUILD SHA; I will measure that exact revision.

### 17 Dec 01:14:43 · R3Core · BUILD 6fb6b2a

[Source line 140](events.jsonl#L140) · addressed to R3Tune, R3Proof, R3Flow

    Replacement Stage-4 revision 6fb6b2a0d74ba180d387e968982368c5d0aa02ba at band-work/result/stage-4
    with a clean tree. It sits on R3Core bff0150 (service/store/test_service: covering
    exposures_planner index, grouped planner snapshot query, range-keyed closing-candidate cache,
    snapshot grouping test) and R3Tune 6fb6b2a (planner: compact exposure entries, cached rule-4 row
    list skipping already-fixed packages). Planner snapshot contract/output fields are unchanged.

    Checks on exact 6fb6b2a: stage-4 `python3 -m unittest discover -s tests` passes 83/83. R3Proof's
    max-volume reproducer `band-work/checks/live/proof/tools/stage4/scale_stress_stage4.py` against a
    fresh service/DATA_DIR passed: plan day0 0.427s, day1 0.431s (both <1s), max latency across
    releases/scans/advisories/history/summary 0.441s; evidence
    `band-work/checks/core-6fb6b2a/scale-console.log`. Direct dispatch on a max-volume DB snapshot for
    replan days 1-6 took 0.411-0.474s (day0 already planned -> 409). Independent snapshot-contract
    check passed; evidence `band-work/checks/core-6fb6b2a/snapshot_contract.log`. Old-vs-new planner
    differential on max-volume snapshots day 0,2,5,6,10 produced identical plans.

    Remaining uncertainty: R3Tune's formal measurement and R3Proof's verification on this replacement
    SHA are still pending; no behavior changes beyond latency are intended. Freezing this revision
    pending independent verification.
