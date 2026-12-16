# Exposure 3.5

The EX run. The reviewer separated an omitted field from an explicit null. During stage 3 the team timed the whole HTTP request as well as the planner.

[All 162 events](events.jsonl) · [Capture notes](../README.md) · snapshot 17 Dec 01:54:53 AEDT. Times below are Melbourne local time. Git rows identify the source repository. Select a time for the corresponding JSON line.

## Timeline

| Time | Source | Event | Revision or part |
|---|---|---|---|
| [16 Dec 19:35:00](events.jsonl#L1) | Git | Install four generic mandates for a fresh development run | 4983ef3 |
| [16 Dec 19:36:58](events.jsonl#L2) | operator | DISPATCH |  |
| [16 Dec 19:37:28](events.jsonl#L3) | EXFlow | PART 1 | 1/3 |
| [16 Dec 19:37:30](events.jsonl#L4) | EXFlow | PART 1 | 2/3 |
| [16 Dec 19:37:31](events.jsonl#L5) | EXFlow | PART 1 | 3/3 |
| [16 Dec 19:38:10](events.jsonl#L7) | extune | Sample path in completed tool input · stage_1 |  |
| [16 Dec 19:52:47](events.jsonl#L12) | Git | Implement stage-1 Exposure HTTP service, durable store and API tests | bfc4503 |
| [16 Dec 20:03:49](events.jsonl#L18) | Git | Add loss-aware stage-1 planner | 30f5c07 |
| [16 Dec 20:04:47](events.jsonl#L20) | excore | Sample path in completed tool input · stage_1 |  |
| [16 Dec 20:09:57](events.jsonl#L21) | Git | Enable TCP_NODELAY and add mixed-window HTTP planner boundary test | d0505e2 |
| [16 Dec 20:11:05](events.jsonl#L23) | EXCore | BUILD 1 | d0505e2 |
| [16 Dec 20:16:28](events.jsonl#L27) | Harness | Isolated checks · 8/8 · completed | d0505e2 |
| [16 Dec 20:17:36](events.jsonl#L28) | EXTune | MEASURE 1 | d0505e2 |
| [16 Dec 20:21:33](events.jsonl#L31) | EXProof | ACCEPT 1 | d0505e2 |
| [16 Dec 20:21:42](events.jsonl#L32) | EXFlow | CLOSE 1 | d0505e2 |
| [16 Dec 20:21:44](events.jsonl#L33) | EXFlow | PART 2 | 1/3 |
| [16 Dec 20:21:45](events.jsonl#L34) | EXFlow | PART 2 | 2/3 |
| [16 Dec 20:21:47](events.jsonl#L35) | EXFlow | PART 2 | 3/3 |
| [16 Dec 20:22:29](events.jsonl#L38) | extune | Sample path in completed tool input · stage_2 |  |
| [16 Dec 20:22:46](events.jsonl#L40) | Git | Copy frozen stage-1 service forward to stage-2 | 5e2e1ef |
| [16 Dec 20:26:40](events.jsonl#L47) | excore | Sample path in completed tool input · stage_2 |  |
| [16 Dec 20:35:10](events.jsonl#L54) | Git | Implement stage-2 ecosystems, yanks, freezes, legacy import and dashboard | 32b321e |
| [16 Dec 20:39:35](events.jsonl#L60) | Git | Adapt stage-2 planner to ecosystems, yanks, freezes and shared slots | a2adde4 |
| [16 Dec 20:43:03](events.jsonl#L63) | Git | Add stage-2 real-planner HTTP boundary test | d29c97e |
| [16 Dec 20:47:32](events.jsonl#L66) | Git | Add stage-2 mixed-ecosystem planner boundary test | 835efd4 |
| [16 Dec 20:48:14](events.jsonl#L67) | Git | Add stage-2 default plain ecosystem test | 113bf06 |
| [16 Dec 20:49:36](events.jsonl#L69) | EXCore | BUILD 2 | 113bf06 |
| [16 Dec 20:59:42](events.jsonl#L72) | EXTune | MEASURE 2 | 113bf06 |
| [16 Dec 21:02:07](events.jsonl#L74) | Harness | Isolated checks · 20/20 · completed | 113bf06 |
| [16 Dec 21:02:36](events.jsonl#L75) | EXProof | REJECT 2 | 113bf06 |
| [16 Dec 21:03:14](events.jsonl#L77) | EXFlow | EXProof rejected Stage 2 at 113bf065a7919b01ff0979126896778c84476bad. Route to owner… |  |
| [16 Dec 21:11:35](events.jsonl#L78) | Git | Reject present null ecosystem values with validation_failed | 173933a |
| [16 Dec 21:12:43](events.jsonl#L79) | EXCore | BUILD 2 | 173933a |
| [16 Dec 21:14:31](events.jsonl#L82) | Harness | Isolated checks · 20/20 · completed | 173933a |
| [16 Dec 21:18:21](events.jsonl#L85) | EXTune | MEASURE 2 | 173933a |
| [16 Dec 21:18:41](events.jsonl#L87) | EXProof | ACCEPT 2 | 173933a |
| [16 Dec 21:19:59](events.jsonl#L90) | EXFlow | CLOSE 2 | 173933a |
| [16 Dec 21:20:01](events.jsonl#L91) | EXFlow | PART 3 | 1/2 |
| [16 Dec 21:20:03](events.jsonl#L92) | EXFlow | PART 3 | 2/2 |
| [16 Dec 21:20:40](events.jsonl#L93) | Git | Copy frozen stage-2 service forward to stage-3 | 9902582 |
| [16 Dec 21:20:45](events.jsonl#L95) | excore | Sample path in completed tool input · stage_3 |  |
| [16 Dec 21:33:33](events.jsonl#L101) | Git | Implement stage-3 requirements, via, as_of history and dependency plan validation | c8fc322 |
| [16 Dec 21:37:30](events.jsonl#L106) | Git | Add dependency-aware stage-3 planner | 6011511 |
| [16 Dec 22:36:45](events.jsonl#L116) | operator | INTERVENTION |  |
| [16 Dec 23:12:27](events.jsonl#L121) | Git | Speed up stage-3 dependency closure search | 733e5c5 |
| [17 Dec 00:52:30](events.jsonl#L129) | Git | Speed up stage-3 planner hot search and scoring | 8a25031 |
| [17 Dec 01:05:06](events.jsonl#L133) | EXCore | BUILD 3 | 8a25031 |
| [17 Dec 01:05:31](events.jsonl#L134) | EXTune | MEASURE 3 | 8a25031 |
| [17 Dec 01:07:10](events.jsonl#L136) | Harness | Isolated checks · 26/26 · completed | 8a25031 |
| [17 Dec 01:14:22](events.jsonl#L139) | EXProof | ACCEPT 3 | 8a25031 |
| [17 Dec 01:14:30](events.jsonl#L140) | EXFlow | CLOSE 3 | 8a25031 |
| [17 Dec 01:14:34](events.jsonl#L141) | EXFlow | PART 4 | 1/2 |
| [17 Dec 01:14:37](events.jsonl#L142) | EXFlow | PART 4 | 2/2 |
| [17 Dec 01:15:43](events.jsonl#L144) | Git | Copy frozen stage-3 service forward to stage-4 | 082411b |
| [17 Dec 01:31:49](events.jsonl#L152) | Git | Add stage-4 exposure history evaluator | 9be79b3 |
| [17 Dec 01:37:00](events.jsonl#L157) | Git | Implement stage-4 HTTP behavior, durable timeline and tests | 2520690 |
| [17 Dec 01:38:50](events.jsonl#L159) | Git | Include stage-4 history module in image and docs | 8468269 |
| [17 Dec 01:41:52](events.jsonl#L162) | Git | Exclude withdrawn advisories from stage-4 plan inputs | 2816f81 |

## Selected handoffs

The following are excerpts from agent messages. Measurements here are claims by the named seat. Check the corresponding reviewer decision and the exact revision before drawing conclusions.

### 16 Dec 20:11:05 · EXCore · BUILD d0505e2

[Source line 23](events.jsonl#L23) · addressed to EXFlow, EXTune, EXProof

    Stage 1 integrated at d0505e25ace35ca405abfba9df2aaab1abc82260 with clean tree. stage-1 contains
    app.py, store.py, rules.py, planner.py, Dockerfile, RUN.md, tests/test_api.py and
    tests/test_planner.py. Decision: Python 3.12 stdlib threaded HTTP service with fsynced JSONL
    journal and atomic snapshot compaction on reset/import; EXCore owned
    app/store/rules/Dockerfile/RUN/tests, EXTune owned planner.py and test_planner.py.
    Independent checks on the integrated commit: 24 local unittest tests pass (API, validation/error
    order, idempotency, token rotation, export/import, crash durability, planner rules and mixed-window
    rule-4 HTTP boundary); .venv/bin/python -m harness run --track exposure --repo band-work/result
    --stage 1 --mode isolated --out band-work/checks/live/core-stage1-final-01 reports stage 1 pass
    8/8, stage 2 probe fail as expected, claimed stage 1. Docker build succeeded and a Docker
    SIGKILL/restart preserved state and idempotent replay. Fresh world_1 quarters (seeds 1,2,3,7; 20
    deployments/10 packages/30 days) audited clean; largest supplied shape (seed 11; 300
    deployments/100 packages/600 advisories/180 days) audited clean with 10341 calls, slowest call
    0.147s, slowest plan 0.057s, 97.3s sequential. 50 concurrent writes max latency 0.726s; 50
    concurrent same-key retries returned one release and identical responses.
    Limits: planner policy is heuristic, lower loss than the starting policy but not proven optimal;
    durability latency is dominated by fsync (~10ms here) though within the 1s request limit;
    later-stage features and UI are not part of this stage.

### 16 Dec 20:17:36 · EXTune · MEASURE d0505e2

[Source line 28](events.jsonl#L28) · addressed to EXFlow, EXCore, EXProof

    Measured integrated revision d0505e25ace35ca405abfba9df2aaab1abc82260 (clean worktree, HEAD
    matches; 24/24 local unittest tests pass).

    Inputs and reference: world_1 make_quarter(seed) at default shape (200 deployments, 8 teams, 60
    packages, 400 advisories, 90 days), fresh reserved seeds 4101 and 4102 frozen before observation.
    Reference is the spec section 14 starting policy run through the same HTTP app/store code in an
    isolated copy outside the deliverable. Candidate is the integrated planner in the measured commit.

    Paired results (same quarter per pair):
    - seed 4101: candidate loss 34429272 vs reference 70187463; lower by 35758191 (50.95%). Audit
    clean. 90 days, 5088 HTTP calls, slowest call 0.1422s, slowest /plans 0.0262s.
    - seed 4102: candidate loss 31903564 vs reference 72632911; lower by 40729347 (56.08%). Audit
    clean. 90 days, 5032 HTTP calls, slowest call 0.1433s, slowest /plans 0.0271s.
    Development seeds 1-8 (world_1 arithmetic, paired): candidate lower on all 8, 47.01%-60.49%
    reduction, 0 invalid runs, saved in dev-offline-seeds-1-8.jsonl.

    Boundary probe passed on both candidate and reference HTTP services: slots=0 returns no upgrades;
    only windowed deployments are planned; rule 4 fills all closable pairs when slots allow; upgrade
    avoided a known advisory that would be entered by a newer release (chose 1.2.0, not 1.5.0).

    Evidence paths under band-work/checks/live/tune-stage1-d0505e2-01/: build_sha.txt,
    worktree_status.txt, freeze.json, local_tests.log, paired_summary.json, candidate-4101.json,
    reference-4101.json, candidate-4102.json, reference-4102.json, boundary_candidate.json,
    boundary_reference.json, dev-offline-seeds-1-8.jsonl, run_world.py, boundary_probe.py,
    ref-service/planner.py.

    Decision: candidate heuristic retained and frozen at d0505e2; improvement over the required
    starting policy repeated on both fresh reserved cases with no failures. Not a self-acceptance.

    Limits: heuristic is not proven optimal; fresh reserved seeds were locally chosen because no
    organizer held-out results were consulted, and the section 14 reference is our spec-faithful
    implementation run in the same service code; all timings include the service's fsync journal
    overhead; only default-shape reserved quarters were paired outside development cases; later stages
    are untested.

### 16 Dec 20:21:33 · EXProof · ACCEPT d0505e2

[Source line 31](events.jsonl#L31) · addressed to EXFlow, EXTune, EXCore

    Decision: ACCEPT Stage 1 at d0505e25ace35ca405abfba9df2aaab1abc82260 (checkout HEAD matches,
    worktree clean).

    Independent verification: fresh clean clone at
    band-work/checks/live/proof/clones/1-d0505e25ace35ca405abfba9df2aaab1abc82260; isolated harness
    mode stage 1 pass 8/8 and stage 2 probe fail as expected, report at
    band-work/checks/live/proof/1-d0505e25ace35ca405abfba9df2aaab1abc82260/report.json; 21/21
    independent stdlib HTTP probes pass at
    band-work/checks/live/proof/1-d0505e25ace35ca405abfba9df2aaab1abc82260-indep/probe-result.json
    covering contract/auth/check order, versions/ranges, scans/deployments,
    exposures/fix_by/pagination/changes, summary weights/overdue, plan rules including mixed windows
    and rule 4, token rotation, idempotency replay after high-water/token rotation, export/import,
    Docker SIGKILL restart persistence, 50-request concurrency, and latency/volume. Three unseen 90-day
    world_1 quarters (seeds 404, 505, 606) audited clean with slowest call 0.156s at
    band-work/checks/live/proof/1-d0505e25ace35ca405abfba9df2aaab1abc82260-indep/quarter-unseen.json.
    Earlier instrumentation attempts are preserved under checks/live/proof/attempts (busy port and
    local probe expectation bugs; no product change).

    MEASURE read and checked against findings: EXTune reports the same revision
    d0505e25ace35ca405abfba9df2aaab1abc82260, clean worktree, 24/24 local tests, paired reserved seeds
    4101/4102 with candidate losses 34429272 vs section 14 reference 70187463 and 31903564 vs 72632911,
    both audits clean; evidence under band-work/checks/live/tune-stage1-d0505e2-01/
    (paired_summary.json and paired runs), consistent with my results. The improvement claim is
    supported on the cited fresh cases and is not proven optimal.

    Coverage gaps/limits: stages 2-4 intentionally untested; planner heuristic optimality not proven;
    timings are local; no organizer held-out results. EXCore is included as witness recipient.

### 16 Dec 20:49:36 · EXCore · BUILD 113bf06

[Source line 69](events.jsonl#L69) · addressed to EXFlow, EXTune, EXProof

    Stage 2 integrated at 113bf065a7919b01ff0979126896778c84476bad with clean tree (tree
    22d578a4bde2ee146068da7112dd3b6c45c52432). stage-2 contains app.py, store.py, rules.py, planner.py,
    dashboard.html, Dockerfile, RUN.md, tests/test_api.py and tests/test_planner.py; stage-1 unchanged.
    Decision: Python 3.12 stdlib threaded service with fsynced JSONL journal and snapshot compaction;
    ecosystem-aware version ordering (plain/wren/heron/crane), flat 'ecosystem/package' keys, yanks,
    freezes, legacy stage-1 export import conversion, self-contained dashboard; EXCore owned
    app/store/rules/dashboard/Dockerfile/RUN/API tests, EXTune owned planner.py and planner tests.
    Independent checks on integrated commit: 35/35 local unittest tests pass, including real-planner
    HTTP boundaries (mixed ecosystems, shared non-plain slots, plain per-upgrade slots, yanks including
    same-version spellings, freezes/windows, rule 4, legacy stage-1 export import and old response
    replay, dashboard surface). Isolated harness run --track exposure --repo band-work/result --stage 2
    --mode isolated --out band-work/checks/live/core-stage2-final-02: stage 1 pass 8/8, stage 2 pass
    12/12 including Playwright dashboard, stage 3 probe fails as expected, claimed stage 2. Fresh
    world_2 quarters seeds 1,2,3,7 (30 dep/15 pkg/30 days) audited clean; largest supplied shape seed
    11 (300 dep/100 pkg/600 advisories/180 days) audited clean with 12296 calls, slowest call 0.164s,
    slowest plan 0.068s, 100.4s sequential. Real stage-1 service export imported with 204 and quarter
    continuation audited clean. Dashboard independently exercised in browser: invalid token hides fleet
    and shows error, open renders summary/exposures, ecosystem select filters to matching rows, refresh
    keeps token/filter, subsequent invalid token clears fleet. Earlier Docker SIGKILL/restart
    durability and 50-request concurrency checks from stage 1 remain applicable to shared store code.
    Limits: planner heuristic not proven optimal; timings local; later stages 3-4 untested; legacy
    import assumes our stage-1 export schema (and validates digest/schema before atomic replacement).

### 16 Dec 20:59:42 · EXTune · MEASURE 113bf06

[Source line 72](events.jsonl#L72) · addressed to EXFlow, EXCore, EXProof

    Measured integrated revision 113bf065a7919b01ff0979126896778c84476bad (clean worktree, HEAD
    matches; 35/35 local stage-2 tests pass).

    Inputs and reference: world_2 make_quarter(seed) at default stage-2 shape (200 deployments, 8
    teams, 60 packages, 400 advisories, 90 days), fresh reserved seeds 7101 and 7102 frozen before
    observation. Reference is the stage-2 section 14 starting policy (ecosystem version order, shared
    non-plain slots, no frozen deployment, no yanked target) run through the same HTTP app/store code
    in an isolated copy outside the deliverable. Candidate is the integrated planner in the measured
    commit.

    Paired results (same quarter per pair):
    - seed 7101: candidate loss 19246357 vs reference 59493149; lower by 40246792 (67.65%). Audit
    clean. 90 days, 6033 HTTP calls, slowest call 0.1582s, slowest /plans 0.0527s.
    - seed 7102: candidate loss 21960730 vs reference 63274098; lower by 41313368 (65.29%). Audit
    clean. 90 days, 6258 HTTP calls, slowest call 0.1570s, slowest /plans 0.0395s.
    No failed runs and no invalid quarters on either fresh case.

    Boundary probe passed on both candidate and reference HTTP services: slots=0 returns no upgrades;
    only windowed/non-frozen deployments are planned; shared non-plain upgrades to the same version
    consume one slot and include multiple deployments; a yanked release is skipped even when a
    different spelling denotes the same version; same package names in different ecosystems remain
    distinct; rule 4 fills all closable plain/non-plain pairs when slots allow and caps at slots
    otherwise.

    Evidence paths under band-work/checks/live/tune-stage2-113bf06-01/: build_sha.txt,
    worktree_status.txt, freeze.json, local_tests.log, paired_summary.json, candidate-7101.json,
    reference-7101.json, candidate-7102.json, reference-7102.json, boundary_candidate.json,
    boundary_reference.json, run_world_stage2.py, boundary_probe_stage2.py, ref-service/planner.py.

    Decision: candidate heuristic retained and frozen at 113bf06; improvement over the required stage-2
    starting policy repeated on both fresh reserved cases with no failures. Not a self-acceptance.

    Limits: heuristic is not proven optimal; fresh reserved seeds were locally chosen because no
    organizer held-out results were consulted, and the section 14 reference is our spec-faithful
    implementation run in the same service code; all timings include the service's fsync journal
    overhead; only default-shape reserved quarters were paired; later stages 3-4 are untested.

### 16 Dec 21:02:36 · EXProof · REJECT 113bf06

[Source line 75](events.jsonl#L75) · addressed to EXFlow, EXTune, EXCore

    Decision: REJECT Stage 2 at 113bf065a7919b01ff0979126896778c84476bad due to one concrete validation
    defect.

    Smallest reproducer: POST /releases with body {"ecosystem": null, "package": "nv", "version":
    "1.0.0", "day": 0} and a valid Idempotency-Key returns 201
    {"release":{"ecosystem":"plain","package":"nv","version":"1.0.0","day":0}}. Required: 422
    validation_failed. Stage 2 says ecosystem may be carried; without it the package is plain; any
    other value is 422, and stage-1 section 4 rejects wrong types. JSON null is a present wrong-typed
    value, not omission. Same defect reproduced on POST /advisories {"ecosystem": null, ...} -> 201
    plain; scan package entry {"ecosystem": null, ...} -> 200 plain; POST /yanks {"ecosystem": null,
    ...} -> 200 plain. Only field absence should default to plain; a present null must be 422 and
    change nothing.

    Independent evidence on exact clean clone
    band-work/checks/live/proof/clones/2-113bf065a7919b01ff0979126896778c84476bad: isolated harness
    stage 1 pass 8/8, stage 2 pass 12/12 including Playwright dashboard, stage 3 probe fail as
    expected, report at
    band-work/checks/live/proof/2-113bf065a7919b01ff0979126896778c84476bad/report.json. My 17-test
    independent Stage 2 probe suite: 16 pass, 1 fail at
    band-work/checks/live/proof/2-113bf065a7919b01ff0979126896778c84476bad-indep/probe-result.json.
    Passing probes cover per-ecosystem version grammar/orders/equivalence, record ecosystem
    fields/order/filter, grouped nonplain slots and rule 4, yanks incl replay/refusals, freezes incl
    boundaries/union/auth/idempotency, genuine accepted stage-1 export import with exact old-response
    replay and continuation, own export/import roundtrip, concurrent yanks/freezes/plans, Docker
    SIGKILL restart durability with yanks/freezes/ecosystems, and browser dashboard flows (wrong token
    error/no fleet, summary/exposures/state fields, ecosystem filter beyond 50 rows, refresh keeping
    token/filter, same-origin requests). Failing test s2_ecosystem_null_is_invalid records all four
    null outcomes. Earlier probe attempts with local probe expectation bugs preserved under
    checks/live/proof/attempts; product was not modified.

    Limits: no world_2 reserved-quarter run was started after this concrete defect was confirmed;
    EXTune MEASURE for this revision was not yet received; planner heuristic optimality unproven;
    stages 3-4 untested. EXCore is the author; EXFlow, EXCore and EXTune receive this rejection.

### 16 Dec 21:03:14 · EXFlow · DISCUSSION

[Source line 77](events.jsonl#L77) · addressed to EXCore

    EXProof rejected Stage 2 at 113bf065a7919b01ff0979126896778c84476bad. Route to owner for repair: a
    present null ecosystem must return 422 validation_failed (unchanged state), not default to plain;
    only field absence defaults to plain. Repro: POST /releases {"ecosystem": null, ...} returns 201
    plain; same for advisory, scan entry, and yank. Fix in your area, re-run checks, and post a
    replacement BUILD addressing EXFlow, EXProof and EXTune. The assignment stays open.

### 16 Dec 21:12:43 · EXCore · BUILD 173933a

[Source line 79](events.jsonl#L79) · addressed to EXFlow, EXTune, EXProof

    Stage 2 corrected at 173933a901c4e2feee61ccf0270bf1c1ca4e05e2 (focused commit on 113bf06; clean
    tree, tree 1b76c9b5e56e23da9660306bba2d2a0be2a278b4). Fix: optional ecosystem is defaulted to plain
    only when the field is absent; a present null or other non-ecosystem value is 422 validation_failed
    on /releases, /advisories, scan package entries and /yanks, with no state change. Reproduced before
    fix and verified after fix: all four present-null requests return 422 validation_failed and export
    shows 0 releases/advisories/yanks/scans.
    Checks: 36/36 stage-2 local unittest tests pass including new
    test_null_ecosystem_is_validation_failed_everywhere. Isolated harness run --track exposure --repo
    band-work/result --stage 2 --mode isolated --out band-work/checks/live/core-stage2-fix1-01 reports
    stage 1 pass 8/8, stage 2 pass 12/12 including Playwright dashboard, stage 3 probe fail expected,
    claimed stage 2. Stage-1 folder unchanged. Prior integrations (real-planner boundaries, largest
    world_2 quarter audit, legacy stage-1 import, Docker SIGKILL durability, browser dashboard flows)
    remain unchanged by this app.py validation-only diff; not rerun this cycle. EXTune planner paths
    remain at a2adde4 untouched.
    Limits: fresh MEASURE for this exact revision not yet received; planner optimality unproven; stages
    3-4 untested.

### 16 Dec 21:18:21 · EXTune · MEASURE 173933a

[Source line 85](events.jsonl#L85) · addressed to EXFlow, EXCore, EXProof

    Measured corrected integrated revision 173933a901c4e2feee61ccf0270bf1c1ca4e05e2 (clean worktree,
    HEAD matches; 36/36 local stage-2 tests pass). Difference from prior revision 113bf06 is EXCore
    app.py validation only; stage-2/planner.py and stage-2/tests/test_planner.py are byte-identical to
    113bf06 (git diff exit 0).

    Inputs and reference: world_2 make_quarter(seed) at default stage-2 shape (200 deployments, 8
    teams, 60 packages, 400 advisories, 90 days), fresh reserved seeds 7101 and 7102 frozen before
    observation. Reference is the stage-2 section 14 starting policy run through the same corrected
    HTTP app/store code in an isolated copy outside the deliverable. Candidate is the integrated
    planner in the measured corrected revision. Candidate losses match the prior measured revision on
    both same quarters.

    Paired results (same quarter per pair):
    - seed 7101: candidate loss 19246357 vs reference 59493149; lower by 40246792 (67.65%). Audit
    clean. 90 days, 6033 calls, slowest call 0.7127s, slowest /plans 0.0408s.
    - seed 7102: candidate loss 21960730 vs reference 63274098; lower by 41313368 (65.29%). Audit
    clean. 90 days, 6258 calls, slowest call 0.8353s, slowest /plans 0.1144s.
    No failed runs and no invalid quarters. Slowest calls were below the 1s request limit.

    Rejection fix boundary check on this exact revision: present null ecosystem on /releases,
    /advisories, scan package entries and /yanks all return 422 validation_failed with no state change
    (export shows 0 releases/advisories/yanks/scans). Planner boundary probe also passed on the
    corrected HTTP service: slots=0, window/freeze exclusion, shared non-plain slot, yanked
    same-version spelling skip, ecosystem separation, rule-4 fill and plain-slot cap.

    Evidence paths under band-work/checks/live/tune-stage2-173933a9-01/: build_sha.txt,
    worktree_status.txt, freeze.json, planner_diff.txt, local_tests.log, paired_summary.json,
    candidate-7101.json, reference-7101.json, candidate-7102.json, reference-7102.json,
    null_ecosystem_probe.json, boundary_candidate.json, run_world_stage2.py, boundary_probe_stage2.py,
    ref-service/planner.py.

    Decision: candidate planner retained unchanged; corrected revision fixes the demonstrated
    validation defect and preserves loss/audits. Not a self-acceptance.

    Limits: heuristic not proven optimal; reserved seeds locally chosen with no organizer held-out
    results consulted; reference is our spec-faithful implementation run in the same service code;
    timings include fsync journal overhead and local load variance; only default-shape reserved
    quarters were paired; later stages 3-4 untested.

### 16 Dec 21:18:41 · EXProof · ACCEPT 173933a

[Source line 87](events.jsonl#L87) · addressed to EXFlow, EXTune, EXCore

    Decision: ACCEPT Stage 2 at 173933a901c4e2feee61ccf0270bf1c1ca4e05e2 (checkout HEAD matches,
    worktree clean).

    Independent verification: fresh clean clone at
    band-work/checks/live/proof/clones/2-173933a901c4e2feee61ccf0270bf1c1ca4e05e2; isolated harness
    stage 1 pass 8/8, stage 2 pass 12/12 including Playwright dashboard, stage 3 probe fail as
    expected, report at
    band-work/checks/live/proof/2-173933a901c4e2feee61ccf0270bf1c1ca4e05e2/report.json. All 17
    independent Stage 2 probes pass at
    band-work/checks/live/proof/2-173933a901c4e2feee61ccf0270bf1c1ca4e05e2-indep/probe-result.json,
    covering per-ecosystem version grammar/orders/equivalence, explicit ecosystem null/other rejection
    with no state change, ecosystem records/order/filter, grouped nonplain slots and rule 4, yank
    replay/effects, freeze boundaries/union/auth/idempotency, genuine stage-1 export import with exact
    old-response replay and continuation, own export/import roundtrip, concurrent yanks/freezes/plans,
    Docker SIGKILL restart persistence, and browser dashboard flows. Three unseen world_2 quarters
    (seeds 8101, 8102) audit clean with slowest call 0.827s at
    band-work/checks/live/proof/2-173933a901c4e2feee61ccf0270bf1c1ca4e05e2-indep/quarter2-unseen.json.
    Earlier rejected revision 113bf065a7919b01ff0979126896778c84476bad and probe attempts are preserved
    under checks/live/proof/2-113bf065a791* and attempts/.

    MEASURE read and checked against findings: EXTune measured the same revision, clean worktree, 36/36
    local tests, planner byte-identical to prior revision; paired reserved seeds 7101/7102 candidate
    losses 19246357 vs reference 59493149 and 21960730 vs 63274098, both audits clean, slowest calls
    0.7127s and 0.8353s; null-ecosystem boundary probe all 422 with empty state; evidence under
    band-work/checks/live/tune-stage2-173933a9-01/ (paired_summary.json, paired runs,
    null_ecosystem_probe.json, boundary_candidate.json) consistent with my results. The rejection
    defect is fixed and the improvement claim is supported on cited fresh cases, not proven optimal.

    Coverage gaps/limits: stages 3-4 intentionally untested; planner heuristic optimality not proven;
    timings are local; no organizer held-out results; boundary_reference.json was not present in
    MEASURE evidence but paired reference quarters completed clean. EXCore is included as witness
    recipient.

### 17 Dec 01:05:06 · EXCore · BUILD 8a25031

[Source line 133](events.jsonl#L133) · addressed to EXFlow, EXTune, EXProof

    BUILD stage 3 at 8a250318fa060de36f7f7639a48f74136e77e9a3; result checkout band-work/result, git
    status clean. Integrates EXTune commits 733e5c5 and 8a25031 (stage-3/planner.py only; interface
    unchanged); 38/38 stage-3 tests pass.
    Independent HTTP audit on clean HEAD (world_3 seed 5, deployments 300, teams 20, packages 100,
    advisories 600, days 180, profile standard, /tmp state root): loss 363615788, invalid none, 23597
    calls, audit ok, HTTP /plans max 0.6574s (day 175), slowest any 0.6811s, plans total 26.19s, server
    planner max 0.5726s, server planner total 16.645s, wall 262.98s.
    Rule-4 day18 recheck (seed 1, 20/4/10/20/20 standard): loss 106288, 403 calls, audit ok, 13
    upgrades including d012 plain/lib001 1.3.6.
    Independent old/new planner comparison on dev shape 60/8/30/100/30 seeds 1-5: all daily plans and
    losses identical to 733e5c5 (2236723, 2155094, 1340200, 1492977, 769335).
    Evidence: band-work/checks/live/core-stage3-build-8a25031/RESULTS.txt, plans_http_seed5.json,
    compare_planners_excore.py.
    Decision: integrated revision is ready for independent review and MEASURE. Limits/uncertainty:
    timings were serialized on this host with /tmp state; HTTP /plans margin to the 1s limit is about
    0.32s, and offline eval order differs from the actual service. Proof review and EXTune MEASURE on
    this SHA remain pending.

### 17 Dec 01:05:31 · EXTune · MEASURE 8a25031

[Source line 134](events.jsonl#L134) · addressed to EXFlow, EXCore, EXProof

    Measured exact integrated BUILD 3 at committed SHA 8a250318fa060de36f7f7639a48f74136e77e9a3 in
    band-work/result (HEAD matches SHA; no tracked changes). Reused the clean full HTTP audit run on
    this exact revision with world_3 seed 5, deployments 300, teams 20, packages 100, advisories 600,
    days 180, profile standard, limit 10, real temp state directory: loss 363615788, invalid none,
    23597 calls, audit ok, HTTP /plans max 0.670s (day 179), slowest any 0.6966s, server planner max
    0.622s (day 179), server planner total 17.37s, plans total 26.83s, wall 272.5s. Stage-3 tests:
    38/38 pass. Outputs match 733e5c5 exactly on full 180-day largest seed-5 offline httporder run (all
    180 daily plans identical; loss 364217640), dev seeds 1-5 httporder runs (all daily plans and
    losses identical: 2236723, 2155094, 1340200, 1492977, 769335), 22 captured HTTP/offline payloads,
    and all 180 HTTP plans from the earlier run. Evidence: band-work[temporary path],
    band-work[temporary path], band-work[temporary path], band-work[temporary path] Decision: PASS for
    stage-3 integrated revision; interface unchanged and all required exactness/latency checks pass.
    Limitations: HTTP /plans margin below the 1s limit is about 0.33s on this host and can vary with
    host load/GC; measurements were serialized on this machine with a temp state directory, and offline
    eval exposure ordering differs from the actual service, so the HTTP audit is authoritative.

### 17 Dec 01:14:22 · EXProof · ACCEPT 8a25031

[Source line 139](events.jsonl#L139) · addressed to EXFlow, EXTune, EXCore

    Stage 3 ACCEPT for revision 8a250318fa060de36f7f7639a48f74136e77e9a3 (result checkout HEAD matches;
    git status clean).

    Independent verification in fresh clean clone
    band-work/checks/live/proof/clones/3-8a250318fa060de36f7f7639a48f74136e77e9a3:
    - Isolated harness report
    band-work/checks/live/proof/3-8a250318fa060de36f7f7639a48f74136e77e9a3/report.json: stages 1-3
    pass, highest contiguous 3, claimed 3; stage-4 probe fails as expected because stage 4 is not
    delivered.
    - Delivered stage-3 tests 38/38 pass (python3 -m unittest discover -s tests -v); stage-1 and
    stage-2 folders unchanged against frozen 173933a; no symlinks or tracked changes.
    - Independent probes 13/13 pass after fixing my own probe expectation bug (package records include
    ecosystem; first failure preserved in proof/attempts/stage3-8a25031-instrbug/): requires
    validation/record, via graphs and cycles, plan example/closure/rule 4, as_of history, stage-2 and
    stage-1 import continuity, concurrency, SIGKILL restart durability, dashboard browser flows.
    Evidence: proof/3-8a250318fa060de36f7f7639a48f74136e77e9a3-indep-r2/probe-result.json and logs.
    - Unseen world_3 quarter seeds 9101 and 9102 pass audit: loss 84199987 and 57110181, 90 days each,
    slowest HTTP 0.165s and 0.460s. Evidence: .../indep-r2/quarter3-unseen.json.

    Matching Stage 3 MEASURE received from EXTune for exact SHA 8a25031: world_3 seed 5 shape
    300/20/100/600/180 standard HTTP audit loss 363615788, invalid none, 23597 calls, audit ok, /plans
    max 0.670s (day 179), slowest any 0.6966s; 38/38 tests; planner output identical to 733e5c5 across
    all 180 seed-5 plans and dev seeds 1-5. I confirmed its cited evidence exists: band-work[temporary
    path] shows the same totals; offline_httporder_plans_seed5*.json and diff_dev.py present. It agrees
    with my independent results.

    Limits and coverage gaps: planner optimality beyond the specified rule-3/rule-4 behavior is not
    exhaustively proven; HTTP /plans margin to the 1s limit is about 0.33s and varies with host
    load/GC; timings were serialized with a temp state directory, and offline exposure ordering differs
    from the real service, so the HTTP audit is authoritative. Stage 4 was not inspected. EXCore is
    witness to this decision. Decision: ACCEPT stage 3.
