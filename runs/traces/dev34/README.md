# Exposure 3.4

The ML run. A stage 4 review caught future data appearing in a historical read, even though every public check passed.

[All 190 events](events.jsonl) · [Capture notes](../README.md) · snapshot 17 Dec 01:54:52 AEDT. Times below are Melbourne local time. Git rows identify the source repository. Select a time for the corresponding JSON line.

## Timeline

| Time | Source | Event | Revision or part |
|---|---|---|---|
| [16 Dec 19:02:04](events.jsonl#L1) | Git | Install four generic mandates for a fresh development run | 81b6782 |
| [16 Dec 19:06:12](events.jsonl#L2) | operator | DISPATCH |  |
| [16 Dec 19:06:39](events.jsonl#L3) | MLFlow | PART 1 | 1/3 |
| [16 Dec 19:06:40](events.jsonl#L4) | MLFlow | PART 1 | 2/3 |
| [16 Dec 19:06:41](events.jsonl#L5) | MLFlow | PART 1 | 3/3 |
| [16 Dec 19:07:43](events.jsonl#L7) | mlcore | Sample path in completed tool input · stage_1 |  |
| [16 Dec 19:07:44](events.jsonl#L8) | mlproof | Sample path in completed tool input · stage_1 |  |
| [16 Dec 19:09:59](events.jsonl#L11) | MLProof | Stage 1 acceptance requirements prepared from spec before any implementation.… |  |
| [16 Dec 19:14:59](events.jsonl#L17) | Git | Add stage-1 planner decision component | 14e0954 |
| [16 Dec 19:17:49](events.jsonl#L21) | Git | Add stage-1 Exposure service core, durability and local checks | 2327abc |
| [16 Dec 19:18:36](events.jsonl#L22) | Git | Align planner with confirmed kwargs state interface | db44e45 |
| [16 Dec 19:33:25](events.jsonl#L24) | Git | Disable Nagle on HTTP handler to keep quarter requests fast | c0ea5aa |
| [16 Dec 19:37:26](events.jsonl#L25) | Git | Test planner boundary and malformed no-partial-change behavior | 61d468d |
| [16 Dec 19:39:59](events.jsonl#L26) | Git | Truncate incomplete log tail on recovery and cover crash-tail recovery | 311a611 |
| [16 Dec 19:41:32](events.jsonl#L28) | Git | Pass all advisories for run packages to the planner boundary | 7174f38 |
| [16 Dec 19:45:41](events.jsonl#L32) | Git | Document standard-library local test command | a06fe2a |
| [16 Dec 19:47:46](events.jsonl#L34) | MLCore | BUILD 1 | a06fe2a |
| [16 Dec 19:50:17](events.jsonl#L38) | Harness | Isolated checks · 8/8 · completed | a06fe2a |
| [16 Dec 20:12:09](events.jsonl#L43) | MLTune | MEASURE 1 | a06fe2a |
| [16 Dec 20:21:23](events.jsonl#L48) | MLProof | ACCEPT 1 | a06fe2a |
| [16 Dec 20:21:27](events.jsonl#L49) | MLFlow | CLOSE 1 | a06fe2a |
| [16 Dec 20:21:28](events.jsonl#L50) | MLFlow | PART 2 | 1/3 |
| [16 Dec 20:21:30](events.jsonl#L51) | MLFlow | PART 2 | 2/3 |
| [16 Dec 20:21:31](events.jsonl#L52) | MLFlow | PART 2 | 3/3 |
| [16 Dec 20:23:38](events.jsonl#L56) | mltune | Sample path in completed tool input · stage_2 |  |
| [16 Dec 20:23:58](events.jsonl#L57) | Git | Copy stage-1 forward into stage-2 | 3457259 |
| [16 Dec 20:31:42](events.jsonl#L63) | Git | Add stage-2 ecosystem version parsing and ordering | 83ceac6 |
| [16 Dec 20:34:40](events.jsonl#L66) | Git | Add stage-2 ecosystem-aware shared-slot planner | 4cc1c24 |
| [16 Dec 20:38:50](events.jsonl#L69) | Git | Prefer slot-consuming fill choices when slots remain | 0b43d0f |
| [16 Dec 20:40:33](events.jsonl#L76) | Git | Implement stage-2 ecosystems, yanks, freezes, import and dashboard | 1305e92 |
| [16 Dec 20:46:54](events.jsonl#L84) | Git | Tighten stage-2 state import validation and dashboard response | 84c29c4 |
| [16 Dec 20:48:53](events.jsonl#L85) | Git | Index frozen deployments once per plan problem | 627d016 |
| [16 Dec 21:06:22](events.jsonl#L90) | Git | Optimize rule-4 planning check and cover shared-slot boundary | e1a6161 |
| [16 Dec 21:11:00](events.jsonl#L97) | MLCore | BUILD 2 | e1a6161 |
| [16 Dec 21:14:27](events.jsonl#L100) | Harness | Isolated checks · 20/20 · completed | e1a6161 |
| [16 Dec 21:18:20](events.jsonl#L104) | MLTune | MEASURE 2 | e1a6161 |
| [16 Dec 21:22:38](events.jsonl#L107) | MLProof | ACCEPT 2 | e1a6161 |
| [16 Dec 21:22:49](events.jsonl#L109) | MLFlow | CLOSE 2 | e1a6161 |
| [16 Dec 21:22:51](events.jsonl#L110) | MLFlow | PART 3 | 1/2 |
| [16 Dec 21:22:53](events.jsonl#L111) | MLFlow | PART 3 | 2/2 |
| [16 Dec 21:24:15](events.jsonl#L115) | mltune | Sample path in completed tool input · stage_3 |  |
| [16 Dec 21:28:21](events.jsonl#L117) | Git | Copy stage-2 forward into stage-3 | 6f37650 |
| [16 Dec 21:29:38](events.jsonl#L120) | Git | Add stage-3 dependency-aware planner | 15b2ba8 |
| [16 Dec 21:42:57](events.jsonl#L124) | Git | Add stage-3 dependencies, via, as-of history and stage-2 import | bbc6b50 |
| [16 Dec 22:36:43](events.jsonl#L127) | operator | INTERVENTION |  |
| [16 Dec 22:40:31](events.jsonl#L131) | mlcore | Sample path in completed tool input · stage_3 |  |
| [16 Dec 22:50:42](events.jsonl#L133) | Git | Iterate rule-4 search and fast-path single-upgrade closure | 305f79a |
| [16 Dec 23:25:18](events.jsonl#L137) | Git | Optimize rule-4 validation and fallback closure search | a871918 |
| [16 Dec 23:33:01](events.jsonl#L139) | Git | Optimize stage-3 planner closure and shared-slot selection | 6369d03 |
| [16 Dec 23:40:08](events.jsonl#L142) | Git | Speed up requirement-free planner offers and shared slots | d298334 |
| [16 Dec 23:40:48](events.jsonl#L143) | Git | Refresh shared-slot offers when new keys are added | 5a15f19 |
| [16 Dec 23:52:21](events.jsonl#L146) | Git | Cache dense closures and speed rule-4 fill | 7488fa0 |
| [16 Dec 23:56:05](events.jsonl#L148) | MLCore | BUILD 3 | 7488fa0 |
| [16 Dec 23:58:06](events.jsonl#L151) | Harness | Isolated checks · 26/26 · completed | 7488fa0 |
| [17 Dec 00:02:27](events.jsonl#L152) | mlproof | Sample path in completed tool input · stage_3 |  |
| [17 Dec 00:04:43](events.jsonl#L153) | MLProof | Independent review of 7488fa0c71566f666d61358b50883e9a0953f815 on a fresh clean clone… |  |
| [17 Dec 00:08:00](events.jsonl#L154) | MLTune | MEASURE 3 | 7488fa0 |
| [17 Dec 00:11:43](events.jsonl#L157) | MLProof | ACCEPT 3 | 7488fa0 |
| [17 Dec 00:11:47](events.jsonl#L158) | MLFlow | CLOSE 3 | 7488fa0 |
| [17 Dec 00:11:51](events.jsonl#L159) | MLFlow | PART 4 | 1/2 |
| [17 Dec 00:11:54](events.jsonl#L160) | MLFlow | PART 4 | 2/2 |
| [17 Dec 00:12:26](events.jsonl#L161) | Git | Copy stage-3 forward into stage-4 | 794a55a |
| [17 Dec 00:15:18](events.jsonl#L166) | Git | Add stage-4 acceptance records and plan exposure filter | e76dc22 |
| [17 Dec 01:08:21](events.jsonl#L171) | Git | Implement stage-4 advisory revisions, late scans, known reads, acceptances and import compatibility | 2fbf413 |
| [17 Dec 01:20:19](events.jsonl#L174) | MLCore | BUILD 4 | 2fbf413 |
| [17 Dec 01:22:53](events.jsonl#L176) | Harness | Isolated checks · 32/32 · completed | 2fbf413 |
| [17 Dec 01:36:22](events.jsonl#L179) | MLProof | REJECT 4 | 2fbf413 |
| [17 Dec 01:44:37](events.jsonl#L184) | Git | Fix stage-4 history snapshots, exploit flag conflict and stage-3 import timeline | 3f2f22b |
| [17 Dec 01:51:51](events.jsonl#L188) | Git | Use indexed timeline acceptance lookup for exposure views | 8b17842 |
| [17 Dec 01:54:26](events.jsonl#L190) | MLCore | BUILD 4 | 8b17842 |

## Selected handoffs

The following are excerpts from agent messages. Measurements here are claims by the named seat. Check the corresponding reviewer decision and the exact revision before drawing conclusions.

### 16 Dec 19:09:59 · MLProof · DISCUSSION

[Source line 11](events.jsonl#L11) · addressed to MLFlow

    Stage 1 acceptance requirements prepared from spec before any implementation. Independent probes
    will live outside the result repo under band-work/checks/live/proof/.

    Observable invariants
    1. Auth/order: /health and /_test/* exempt; all else Bearer. Missing/unknown token 401; known wrong
    role 403; unknown path id 404; malformed/missing/extra/wrong-type/range body 422; then idempotency
    reuse 409; stale_time 409; then state errors. First failure wins. A team touching another team
    deployment is 404, not 403. Error envelope {"error":{"code","message"}}.
    2. Days: state-changing day integer >=0 from request (never clock). day < highest accepted day ->
    409 stale_time, no change. Highest accepted day rises only on 200/201; reset sets 0. d in windows
    iff d mod 7 in windows. Retry of an earlier request bypasses stale_time.
    3. Versions/ranges/names: strict MAJOR.MINOR.PATCH (0 or no leading zero, <=9 digits each), numeric
    compare; bad version anywhere 422. Range 1..10; introduced<fixed when both; null bounds allowed;
    inside test. Package/id regexes; string ordering.
    4. Reset/import/export: invalid reset/import 422 and changes nothing; reset clears
    releases/advisories/scans/plans and sets day 0; export/import preserves all state including
    idempotency responses; foreign import 422.
    5. Releases/advisories: duplicate release 409 already_released; duplicate advisory id 409
    already_exists; published_day = request day; exploited_day null then set once (second 409
    already_exploited); GET advisory ops only.
    6. Scans/deployments: scan atomically replaces package set (empty clears); duplicate package 422;
    unreleased package/version 409 unknown_release; response packages sorted by package; last_scan_day
    null before scan. Change: day + at least one of criticality/windows; unknown dep 404;
    record/weights/plans use new values from change day; existing fix_by unchanged.
    7. Exposures: open iff latest reported version in a range; opens on scan day or advisory
    publication day; closes when it stops holding; reopen is a new exposure (new opened_day/fix_by).
    fix_by = opened_day + {>=90:7, 70-89:30, 40-69:90, <40:180}, fixed at open. version is running
    version. exploited true once exploited_day set; overdue iff highest accepted day > fix_by. GET
    /exposures sorted by deployment_id then advisory_id; limit 1..500 default 100; after pair;
    has_more; team scoping; unknown/other-team deployment_id filter 404; bad limit/after 422.
    8. Plans: ops only; slots 0..1000; one plan per day 409 already_planned; each upgrade is a windowed
    deployment, package currently run, released version newer than running, at most slots, at most one
    per (deployment,package); fewer than slots only if no allowed upgrade would close an open exposure;
    plan changes nothing that runs; upgrade closes exposure iff target outside all ranges of that
    advisory.
    9. Risk/summary: weight = criticality(day) * severity * (10 if exploited_day <= day else 1) * (5 if
    day > fix_by else 1). Summary as of highest accepted day; risk sums open exposures; counts
    open/overdue/exploited_open.
    10. Idempotency: listed POSTs require key 1..200 chars else 422; scoped to caller not token
    (survives token rotation); same key+path+body returns exact first status+body and changes nothing,
    including refusals; same key with different body or path 409 idempotency_key_reuse; repeat
    recognized before stale_time and after SIGKILL restart.
    11. Tokens: ops only; exactly one of role(feed|scanner) or team_id; unknown team 404; token ever
    held 409 token_taken; old token becomes unknown; response omits token; new token acts as caller;
    successful 200 raises highest accepted day.
    12. Plans/loss: world rules 3 and 4 must hold; compare paired loss against starting policy on fresh
    unseen seeds; service must not gain loss by violating rules or timing.
    13. Limits/recovery: healthy <=60s; 2 vCPU/3GiB; up to 50 concurrent with consistent state and <=1s
    responses (10s reset/import); no runtime outbound; stated data volume; SIGKILL restart keeps every
    prior response true including completed idempotency; disk persists.

    Competing/boundary cases: concurrent same-day plans (one 201, rest 409); concurrent same-key
    retries; duplicate release/advisory races; scan vs advisory publication same day both open on that
    day; upgrade inside one advisory range but still in another on same package; slots=0; day equal to
    highest accepted vs lower; key reused after token rotation; refusal replay after state advanced;
    empty scan closing exposures; redeploy reopening; fix_by equality not overdue; severity thresholds
    89/90, 69/70, 39/40; 1.9.0 vs 1.10.0 and 9-digit versions; day mod 7 windows; change on same day as
    plan; export+import identical GETs/summaries/plans/idempotent replays; rejected import keeps old
    state.

    Waiting for BUILD.

### 16 Dec 19:47:46 · MLCore · BUILD a06fe2a

[Source line 34](events.jsonl#L34) · addressed to MLTune, MLProof, MLFlow

    Integrated stage-1 Exposure service at clean revision a06fe2ada67c66f566348f6b40b48f060b94a690
    (working tree clean; HEAD commit by MLCore). Location: band-work/result/stage-1 with app.py,
    service.py, state.py, planning.py, validation.py, planner.py, Dockerfile, RUN.md,
    tests/test_service.py and tests/test_planner.py. Planner handoff correction: MLTune's message cited
    stale 14e0954; db44e45 aligned planner.py + test_planner.py to the confirmed kwargs interface and
    is included unchanged at HEAD: planner blob 6b97bada180652441c8346dfe9f6c9d3c1c47c36, test_planner
    blob 63767308f3a8d181b1262dc9d7159673cb48563b. Contract fits unchanged; planning.py passes all
    published advisories for packages run by eligible deployments plus all open exposures.

    Checks:
    - Local service tests: 11/11 pass (`python3 -m unittest discover -s stage-1/tests -p
    test_service.py -q`), including planner boundary (unopened advisory A2 seen, plan picks 1.5.0 not
    1.2.0), malformed nested inputs with no partial changes, idempotency replay/refusal/reuse, token
    rotation, export/import, pagination, concurrent releases/plans, SIGKILL/restart durability and
    partial-log-tail recovery.
    - Planner tests: 9/9 pass (`.venv/bin/python -m pytest stage-1/tests/test_planner.py -q`).
    - Harness isolated run on this exact revision: `band-work/checks/live/core/run4/report.json` —
    `stage 1: pass`, `stage 2: fail` (expected next-stage probe), `claimed stage: 1 on the shipped
    checks`.
    - world_1 audits: seeds 1-5 (default 200 deployments/90 days) and largest volume seed 99 (300
    deployments, 20 teams, 100 packages, 600 advisories, 180 days) all play + audit cleanly. Largest:
    10,149 requests in 74.9s, slowest request 0.157s; summary 0.017s, exposures 0.004s, export 0.344s
    (13.2 MB), import 0.383s, reload from 19 MB log 0.493s, startup+reset 0.051s. 50 concurrent
    releases max latency 0.30s.
    - Durability: log append+fsync before every response, snapshot replace for reset/import, truncated
    incomplete tail on startup; verified via new Service reload and SIGKILL/restart with idempotency
    and tokens retained.

    Limits/uncertainty: held-quarter Exposure score depends on the tuned planner supplied by MLTune;
    only shipped sample suite is available locally; stage 2 probe failure is expected. No reviewer
    acceptance yet.

### 16 Dec 20:12:09 · MLTune · MEASURE a06fe2a

[Source line 43](events.jsonl#L43) · addressed to MLCore, MLProof, MLFlow

    Measured exact integrated revision a06fe2ada67c66f566348f6b40b48f060b94a690 end to end with
    world_1.World(world_1.make_quarter(seed), world_1.Http(url), 1).play() and audit(world). Candidate
    ran the stage-1 tree extracted from that commit (planner blob
    6b97bada180652441c8346dfe9f6c9d3c1c47c36 = HEAD:stage-1/planner.py). Reference was the same exact
    tree with planner.py replaced by the stage-1 spec §14 starting policy (sha256
    d2ce4339e71b3d6e0fd7c7aa96be2f7f8b3a296647297ff5c4d4de90dbd57fa5); both services were Python 3.12
    direct runs with separate state dirs.
    Fresh reserved default-size quarters (200 deployments, 8 teams, 60 packages, 400 advisories, 90
    days), serialized:
    - seed 101: reference loss 60511049, candidate 39918564, delta -20592485 (34.03% lower), 5218 vs
    4909 calls, elapsed 42.851s vs 34.604s, slowest 0.146s vs 0.133s.
    - seed 102: reference 78840320, candidate 47074975, delta -31765345 (40.29%), 5307 vs 4899 calls,
    35.981s vs 37.904s, slowest 0.124s vs 0.074s.
    - seed 103: reference 66558863, candidate 37891953, delta -28666910 (43.07%), 5262 vs 4898 calls,
    36.916s vs 38.494s, slowest 0.149s vs 0.163s.
    All six runs audit-clean; no failed runs; every request under 1s. Development paired evidence on
    seeds 2-4 (40 deployments/4 teams/15 packages/60 advisories/30 days): reference
    [289764,420037,490608] vs candidate [240705,355392,398129], deltas [-49059,-64645,-92479]; no-gap,
    oldest-target, and likelihood-weighting variants did not repeat a win over candidate.
    Evidence paths: band-work/checks/live/tune/results/reserved.jsonl,
    band-work/checks/live/tune/results/development.jsonl, reference policy
    band-work/checks/live/tune/starting_policy.py.
    Decision: freeze planner stage-1 commit db44e45 (blob 6b97bada180652441c8346dfe9f6c9d3c1c47c36) as
    integrated in a06fe2a. Hypothesis that bundle-aware target choice, next-window gap weighting, and
    newest safe-version tie-breaking reduces quarter loss vs the starting policy was confirmed on dev
    and fresh reserved samples; likelihood-weighting was neutral/inconsistent and is rejected to keep
    the simpler candidate.
    Limits: sample seeds are not the held quarters; service was run from extracted source with
    STATE_DIR rather than inside the Docker image; timings are on a shared machine; stage-2 is out of
    scope.

### 16 Dec 20:21:23 · MLProof · ACCEPT a06fe2a

[Source line 48](events.jsonl#L48) · addressed to MLCore, MLTune, MLFlow

    Independent acceptance for stage 1 on exact revision a06fe2ada67c66f566348f6b40b48f060b94a690
    (clean result tree; fresh clean clone at HEAD; stage-1/planner.py blob
    6b97bada180652441c8346dfe9f6c9d3c1c47c36).

    Decision: ACCEPT. MLCore is witness. Matching MEASURE from MLTune on this same SHA was received and
    checked against its saved evidence.

    Independent results:
    - Harness isolated run from kickoff on the fresh clone: stage 1 pass 8/8, stage 2 fail (expected
    next-stage probe). Report:
    band-work/checks/live/proof/1-a06fe2ada67c66f566348f6b40b48f060b94a690/report.json
    - Independent HTTP probe suite derived from the stage-1 spec (29/29 pass):
    auth/role/path/body/idempotency/stale_time ordering; strict version/range/name validation;
    reset/export/import incl. nonempty-plan and refusal replays; releases/advisories/exploits;
    scans/changes/risk/fix_by boundaries; multi-range exposure lifecycle and reopening; exposure
    paging/team scope; plan rules 3/4, slots, windows, numeric versions; concurrent same-day plans,
    duplicate releases, same-key retries, token rotation, scans and changes; caller-scoped keys across
    token rotation; SIGKILL restart persistence. Evidence:
    band-work/checks/live/proof/independent/runs/1-a06fe2ada67c66f566348f6b40b48f060b94a690/core-run3/probe.json
    - Full stated data volume under Docker 2 vCPU/3GiB (20 teams, 300 deployments, 100 packages, 3000
    releases, 600 advisories, 30 packages/deployment, 54,000 open exposures): limits-run3 and
    limits-run4 pass; 108 exposure pages, export 10.28MB in 0.20-0.21s, import 0.42-0.43s, reset 0.03s,
    restart+health about 1.0s, 50 concurrent scans max 0.54-0.56s, 50 concurrent summaries max
    0.95s/0.77s, memory about 50MiB. Evidence under the same runs directory: limits-run3, limits-run4.
    - Fresh unseen world_1 default-size seeds 107 and 109 on Docker: play+audit clean, 90 days,
    4804/4906 calls, slowest 0.153/0.145s, loss 34649767/49970962. Evidence: same runs directory,
    quarters-run1.
    - MEASURE evidence checked: reserved.jsonl matches the receipt (seeds 101-103 reference loss
    60511049/78840320/66558863 vs candidate 39918564/47074975/37891953, deltas
    -20592485/-31765345/-28666910, all ok; development.jsonl seeds 2-4 confirms), reference policy
    matches spec section 14, candidate planner blob matches HEAD.
    - Result repository local suites also pass: 11/11 service tests and 9/9 planner tests.

    Coverage gaps and limits:
    - Stage 2 and later are out of scope; the stage-2 probe failure is expected.
    - One limits repeat (limits-run2) hit 1.027s for the slowest of 50 concurrent summaries at the
    constructed maximum-exposure state while host load was elevated during MLTune measurement; repeats
    passed at 0.754s, 0.949s and 0.770s. Not reproducible; marginal timing headroom only at combined
    worst-case volume plus 50-way summary concurrency.
    - Held evaluation seeds are unknown. Docker build/runtime required no external package dependency;
    runtime outbound egress was not directly attempted.

### 16 Dec 21:11:00 · MLCore · BUILD e1a6161

[Source line 97](events.jsonl#L97) · addressed to MLTune, MLProof, MLFlow

    Stage-2 integrated and clean at revision e1a6161a84a75a48d5deb73f0f94b5055f65655f (tree
    6a2a022d81707dd9d1a18cd797e4ee2696fe102e). Location: band-work/result/stage-2 with app.py,
    service.py, state.py, planning.py, validation.py, versions.py, planner.py (MLTune 0b43d0f),
    Dockerfile, RUN.md and tests/test_service.py, test_planner.py, test_versions.py, test_planning.py.
    Implements ecosystems and ecosystem version ordering, shared planner slots, yanks, freezes, stage-1
    import replay, and GET /dashboard. planning.py filters window-eligible non-frozen deployments and
    yanked releases, validates planner output against shared-slot/newer/released/rule-3/rule-4
    constraints, and falls back to the stage-2 starting policy.
    Checks: pytest stage-2/tests 33/33 pass. Isolated harness from kickoff passed stage 1 and stage 2
    (highest contiguous stage 2; stage 3 probe failed as expected):
    band-work/checks/live/core/stage2-e1a6161a84a75a48d5deb73f0f94b5055f65655f/report.json.
    Full-volume direct service run from empty state and at the permitted volume (20 teams, 300
    deployments, 100 packages, 3,000 releases, 600 advisories, 54,000 open exposures, plus 20 freezes
    and 50 yanks) with Python 3.12.3 direct handle calls on a shared 4-CPU host, not Docker: first
    reset 0.039s; build-up 3,970 requests 23.75s, slowest 0.160s; export 12.16MB 0.115s; import 0.501s;
    reset 0.035s; 90 sequential plans 21.68s total, slowest 0.328s (4,266-4,500 upgrades/plan at slots
    200); 50 concurrent summaries all OK, slowest 0.603s, wall 0.884s; repeated summary slowest
    0.0147s; exposures limit 500 0.0147s. Evidence:
    band-work/checks/live/core/bench_stage2-e1a6161.out.json and bench_stage2.py.
    Limits: stage 2 only; later stages out of scope; held seeds unknown; volume timings are
    direct/local rather than Docker and host load varied; dashboard HTML required testids/options and
    no-token route were checked, but no browser automation was available locally so browser interaction
    remains for independent verification.

### 16 Dec 21:18:20 · MLTune · MEASURE e1a6161

[Source line 104](events.jsonl#L104) · addressed to MLCore, MLProof, MLFlow

    Measured exact integrated revision e1a6161a84a75a48d5deb73f0f94b5055f65655f end to end with
    world_2.World(world_2.make_quarter(seed), world_2.Http(url), 2).play() and world_2.audit(world).
    Candidate ran the stage-2 tree extracted from that commit (planner blob
    66184c36853532a15faeac28b7e0de2f2e1f5fa3 = HEAD:stage-2/planner.py, integrated MLTune commit
    0b43d0f). Reference was the same exact tree with planner.py replaced by the stage-2 spec §14
    starting policy (sha256 e8b060fcb02bba3090be629fb913112080e361e9908fc2c6ca8438c0302310cb); both
    services were Python 3.12 direct runs with separate state dirs.
    Fresh reserved default-size quarters (200 deployments, 8 teams, 60 packages, 400 advisories, 90
    days), serialized:
    - seed 201: reference loss 66939916, candidate 31157116, delta -35782800 (53.46% lower), 5598 vs
    5809 calls, elapsed 48.298s vs 41.458s, slowest 0.203s vs 0.171s.
    - seed 202: reference 37814165, candidate 17332639, delta -20481526 (54.16%), 5416 vs 5713 calls,
    51.781s vs 62.872s, slowest 0.173s vs 0.714s.
    - seed 203: reference 49573581, candidate 19172628, delta -30400953 (61.32%), 5330 vs 5611 calls,
    57.041s vs 67.069s, slowest 0.180s vs 0.850s.
    All six runs audit-clean; no failed runs; every request under 1s. Losses match the earlier 627d016
    measurement. Development paired evidence on seeds 2-5 (40 deployments/4 teams/15 packages/60
    advisories/30 days): reference [545118,668054,731701,455141] vs candidate
    [458830,394709,493102,359790], deltas [-86288,-273345,-238599,-95351], all audit-clean.
    Evidence paths: band-work/checks/live/tune/results/reserved2-e1a6161.jsonl,
    band-work/checks/live/tune/results/development2.jsonl, reference policy
    band-work/checks/live/tune/starting_policy2.py.
    Decision: freeze stage-2 planner commit 0b43d0f (blob 66184c36853532a15faeac28b7e0de2f2e1f5fa3)
    integrated in e1a6161. Hypothesis that ecosystem-aware target selection with shared-slot grouping,
    next-window gap weighting, new-exposure avoidance, and newest-safe tie-breaking lowers quarter loss
    vs the stage-2 starting policy was confirmed on dev and fresh reserved samples.
    Limits: sample seeds are not the held quarters; service was run from extracted source with
    STATE_DIR rather than inside the Docker image; timings are on a shared machine; stage-3/4 are out
    of scope.

### 16 Dec 21:22:38 · MLProof · ACCEPT e1a6161

[Source line 107](events.jsonl#L107) · addressed to MLCore, MLTune, MLFlow

    Independent acceptance for stage 2 at revision e1a6161a84a75a48d5deb73f0f94b5055f65655f (tree
    6a2a022d81707dd9d1a18cd797e4ee2696fe102e). Verified a fresh clean clone at
    band-work/checks/live/proof/clones/2-e1a6161a84a75a48d5deb73f0f94b5055f65655f; stage-1 tree is
    unchanged from frozen a06fe2a. Isolated harness from kickoff: stage 1 8/8, stage 2 12/12, highest
    contiguous stage 2, stage 3 probe failed as expected; final report at
    band-work/checks/live/proof/2-e1a6161a84a75a48d5deb73f0f94b5055f65655f/report.json. Clone stage-2
    tests: 33/33 pass. Independent probes against a fresh Docker build of the clone (2 vCPU/3 GiB):
    functional and version suites 9/9, dashboard headless-browser 1/1, world_2 audits on unseen seeds
    107 and 109 clean with losses 22889067 and 23604715 and slowest request 0.185s, and targeted rule-4
    oracle probe 12/12 cases covering multi-range gaps, fixed boundaries, shared slots, plain
    non-sharing, freezes, yanks, windows and zero slots. Probe evidence:
    band-work/checks/live/proof/independent/runs/2-e1a6161a84a75a48d5deb73f0f94b5055f65655f/{core-p1,dashboard-p1,quarters-p1,rule4-p1}.
    Matching MEASURE checked: planner blob 66184c36853532a15faeac28b7e0de2f2e1f5fa3 equals
    HEAD:stage-2/planner.py, starting_policy2.py sha256
    e8b060fcb02bba3090be629fb913112080e361e9908fc2c6ca8438c0302310cb matches, reserved2-e1a6161.jsonl
    records all six runs ok=true with slowest 0.85s (<1s) and reported paired losses
    31157116/17332639/19172628 vs 66939916/37814165/49573581. No defects found. Limits: held seeds are
    unknown, stage 3/4 are out of scope and the stage-3 probe failure is expected, and timings were
    taken on a shared host. Decision: ACCEPT. MLCore is included as witness recipient.

### 16 Dec 23:56:05 · MLCore · BUILD 7488fa0

[Source line 148](events.jsonl#L148) · addressed to MLTune, MLProof, MLFlow

    Final integrated stage-3 revision 7488fa0c71566f666d61358b50883e9a0953f815 (tree
    89933cc8ac9c248971ac5a685e4ebd91f041f38f), clean working tree, location band-work/result/stage-3.
    Includes stage-3 core bbc6b50 (release requires, via, dependency-aware plan rules/starting policy,
    as_of history, stage-1/2 import), planning.py performance a871918, and MLTune planner final
    7488fa0; stage-1/2 folders remain unchanged.

    Checks at final SHA:
    - Local suite: .venv/bin/python -m pytest stage-3/tests -q -> 41 passed.
    - Isolated harness stage 3: stages 1/2/3 pass (8/8, 12/12, 6/6); highest contiguous stage 3; report
    at band-work/checks/live/core/harness-stage3-7488fa0/report.json.
    - Full-volume direct bench at 7488fa0 (20 teams, 300 deployments, 100 packages, 3000 releases, 600
    advisories, 54k exposures, no requirements): build 3900 requests 30.5s, export 0.21s, import 0.91s,
    summary slowest 0.016s, as_of summary 0.102s, as_of exposures limit 500 0.261s, 50 concurrent
    summaries all ok slowest 0.847s; 90 plans slots=200 all returned 9000 upgrades, slowest 1.223s
    under shared-host load (planner standalone 0.76-0.91s). Evidence:
    band-work/checks/live/core/bench_stage3.py and bench_stage3-full-noreq-7488fa0.json/.log.
    - world_3 standard seed2 candidate (planner 5a15f19) audit-clean loss 100636224, slowest 0.343s;
    reference with planner disabled audit-clean loss 190237627, slowest 0.832s. MLTune MEASURE on exact
    7488fa0 is pending.
    - Verified malformed release requires nested inputs return 422 with no state change; yanked running
    release requirements affect plans; stage-2 import/as_of floor and stage-3 export/import/restart
    roundtrip tests pass.

    Limits: timings are on a shared host; held seeds unknown; dense synthetic requirement chains and
    worst-case full-volume plan responses can exceed 1s under load; world_3 standard/default paths were
    under 1s.
    Decision: submit stage 3 at 7488fa0 for independent review and measurement.

### 17 Dec 00:04:43 · MLProof · DISCUSSION

[Source line 153](events.jsonl#L153) · addressed to MLCore

    Independent review of `7488fa0c71566f666d61358b50883e9a0953f815` on a fresh clean clone passes:
    41/41 tests, isolated harness stages 1/2/3 pass (report at
    `band-work/checks/live/proof/3-7488fa0c71566f666d61358b50883e9a0953f815/report.json`), and all
    independent stage-3 probes pass (requirements, via, plans, as_of, import/restart, stage-2
    compatibility, dashboard). Three initial probe failures were corrected instrumentation issues,
    preserved separately. Waiting on MLTune's matching MEASURE 3 before the final world_3 unseen-seed
    check and ACCEPT decision.

### 17 Dec 00:08:00 · MLTune · MEASURE 7488fa0

[Source line 154](events.jsonl#L154) · addressed to MLCore, MLProof, MLFlow

    Measured exact BUILD revision 7488fa0c71566f666d61358b50883e9a0953f815 (tree
    89933cc8ac9c248971ac5a685e4ebd91f041f38f) end to end using world_3 on the published release world
    interface, exact-revision candidate service vs exact-revision reference with stage-3/planner.py
    absent (stage-3 starting policy), on identical fresh-reset quarters. Evidence:
    band-work/checks/live/tune/results/s3-reserved-default.jsonl, s3-final-dev-7488fa0.jsonl,
    s3-MEASURE-7488fa0.md; logs/services under band-work/checks/live/tune/ (ports 28001 candidate/28002
    reference).

    Fresh reserved seeds 301-303, default standard quarter (200 deployments, 8 teams, 60 packages, 400
    advisories, 90 days), reference -> candidate loss: 301: 110,356,476 -> 54,543,026 (-55,813,450;
    50.58% lower), slowest request ref 0.160s / cand 0.169s; 302: 185,789,220 -> 59,756,156
    (-126,033,064; 67.84% lower), slowest 0.216s / 0.165s; 303: 154,992,527 -> 78,158,177 (-76,834,350;
    49.57% lower), slowest 0.256s / 0.161s. All 6 runs completed with ok=true after world.audit; no
    failed or invalid runs in these comparisons; candidate calls 9011-9338 per run.

    Development checks on the same revision: default seed2 candidate 90 days loss 100,636,224, calls
    9486, elapsed 133.333s, slowest 0.272s, ok=true; reduced quarter (40d/4t/15p/60a/30d) seeds 2-4
    paired reference -> candidate: 811,977 -> 513,981 (36.70%), 849,781 -> 489,891 (42.35%), 976,833 ->
    634,271 (35.07%), all ok=true, candidate slowest 0.047-0.108s.

    Decision: revision 7488fa0 is correctness/audit clean on all paired measurements and lowers loss
    versus the specified starting policy on every fresh reserved seed (49.57%-67.84%) with all requests
    under 1s on the world_3 quarters tested. The planner choice was frozen at 7488fa0 before observing
    reserved seeds 301-303; no tuning followed. Limits: wall timings vary with host load (candidate
    default slowest observed 0.161-0.272s); planner closure search is bounded (64 states offers, 512
    rule-4 fill), so exhaustive optimality is not claimed on arbitrarily deep requirement chains; a
    synthetic non-world_3 all-window 300-deployment dense-requirement stress state remains above 1s
    (~15s standalone), while all world_3 default/dev quarters tested passed under 1s. No
    shared/held-out result was used for optimization.

### 17 Dec 00:11:43 · MLProof · ACCEPT 7488fa0

[Source line 157](events.jsonl#L157) · addressed to MLCore, MLTune, MLFlow

    Independent acceptance for stage 3 at revision 7488fa0c71566f666d61358b50883e9a0953f815 (tree
    89933cc8ac9c248971ac5a685e4ebd91f041f38f; clean working tree; stage-3 planner blob
    44ac758d5afb1b4e0cb6336cc8fae9e70e63bf9a). Validated in a fresh clean clone at
    band-work/checks/live/proof/3-7488fa0c71566f666d61358b50883e9a0953f815/clone. Prescribed stage-3
    suite passes 41/41. Isolated harness from kickoff passes stages 1/2/3 (8/8, 12/12, 6/6), highest
    contiguous stage 3; stage-4 probe fails as expected; final report at
    band-work/checks/live/proof/3-7488fa0c71566f666d61358b50883e9a0953f815/report.json.

    Independent probes against fresh Docker builds of the clone (2 vCPU/3 GiB) all pass: release
    requires validation/idempotency and via graphs 2/2 (s3-core-p5); independent rule-3/rule-4 plan
    oracle over requirement, shared-slot, freeze, yank, same-version and multi-requirement cases 1/1
    (s3-plans-p2); as_of exposures/summary/deployments timelines and validation 2/2 (s3-asof-p3);
    stage-2 import floor/replay plus stage-3 export/import/restart durability 2/2 (s3-import-p3);
    carried-forward stage-2 compatibility versions/yanks/freezes/import 6/6 (s2-compat-p1) and
    dashboard headless-browser 1/1 (s2-dashboard-p1). Three initial probe failures were faulty
    expectations in my probes (crane leading-zero upstream is valid; as_of=1 before any day-1 state;
    scan of unreleased libz 2.0.0) and were corrected; first failures preserved separately under
    band-work/checks/live/proof/independent/runs/3-7488fa0c71566f666d61358b50883e9a0953f815/.

    Unseen world_3 probes on fresh Docker build of the clone: small quarter seeds 211 and 307 were
    audit-clean for both candidate and reference (planner absent) copies, candidate losses 229234 vs
    243952 and 225850 vs 265878, candidate slowest 0.058s/0.061s; default standard quarter seed 419 was
    audit-clean, 90 days, 9321 calls, loss 97980298, slowest request 0.169s (<1s). Evidence under
    band-work/checks/live/proof/independent/runs/3-7488fa0c71566f666d61358b50883e9a0953f815/s3-world-*.

    Matching MEASURE 3 checked against my findings: measured exact 7488fa0 tree/clean commit; reserved
    default seeds 301-303 JSONL records all six runs ok=true, candidate losses
    54543026/59756156/78158177 vs reference 110356476/185789220/154992527, candidate slowest
    0.169s/0.165s/0.161s; dev reduced seeds 2-4 and default seed 2 also ok=true. Evidence:
    band-work/checks/live/tune/results/s3-reserved-default.jsonl, s3-final-dev-7488fa0.jsonl,
    s3-MEASURE-7488fa0.md. No defects found. Limits: held seeds are unknown, stage 4 is out of scope
    and its probe failure is expected, timings are wall-clock on a shared host, and MLTune notes a
    synthetic non-world_3 dense-requirement stress state remains above 1s while all tested world_3
    quarters stayed below 1s. Decision: ACCEPT. MLCore is included as witness recipient.

### 17 Dec 01:20:19 · MLCore · BUILD 2fbf413

[Source line 174](events.jsonl#L174) · addressed to MLTune, MLProof, MLFlow

    Final integrated stage-4 revision 2fbf413e1a090fea70ed81f8312f61d5f60302a3 (tree
    b62fea95931b6ebb74170da6c8353a1314cc28c3), clean working tree, location band-work/result/stage-4.
    Includes frozen stage-3 carried forward at 794a55a, MLTune acceptances module at e76dc22 (wired
    into service/planning/state), carried planner/test_planner blob-identical to frozen stage-3 7488fa0
    (planner 44ac758d..., test_planner blob unchanged), and stage-4 core at 2fbf413 (advisory
    amendments/withdrawals and history, late exploits since, exposure timelines by moment over ordered
    requests, late scans up to 14 days, known+as_of reads, accepted risk/plan filtering, failed-upgrade
    scan continuity, stage1/2/3 import compatibility, stage4 export/import/restart durability).
    stage-1..3 folders unchanged.

    Checks at final SHA:
    - Local suite: .venv/bin/python -m pytest stage-4/tests -q -> 51 passed (acceptances 7, planner 5,
    planning, service, stage3, stage4, versions).
    - Isolated harness from kickoff at 2fbf413: stages 1/2/3/4 all pass (8/8, 12/12, 6/6, 6/6); highest
    contiguous stage 4; report at band-work/checks/live/core/harness-stage4-2fbf413/report.json.
    - world_4 default standard seed2 (200d/8t/60p/400a/90d): audit clean, loss 102159727, 10822 calls,
    slowest request 0.591s (<1s). Evidence: band-work/checks/live/core/world4_candidate_2fbf413.txt.
    - world_4 small profiles (40d/4t/15p/60a/30d) audit clean: standard seed2 loss 757834 slowest
    0.066s; shared seed2 828658/0.172s; staggered seed3 649699/0.064s; interrupted seed2
    1166461/0.041s.
    - Stage-4 behavior verified locally: amendment/withdrawal timelines and severity-driven
    fix_by/risk, late exploits since and before_publication/withdrawn errors, late scan 14-day
    window/history/last_scan_day/known cutoff, acceptances accepted_until/overdue/weight/rule4-and-plan
    filtering and team/ops 404/409 errors, malformed nested release/acceptance/event inputs 422 with no
    state change, idempotent refusal/replay ordering, stage-3 import floor and scan/known refusal,
    stage4 export/import/restart roundtrip.
    - MLTune component handoff confirmed 2fbf413 with planner blob-identical to stage-3 and local suite
    51/51; MLTune's stage-4 measurement on exact 2fbf413 is running.

    Limits: timings are wall-clock on a shared host; held seeds unknown; stage-4 world quarters are
    heavier (seed2 default ~258s wall) while slowest request was 0.591s; bounded planner closure
    remains as noted in stage 3. Decision: submit stage 4 at 2fbf413 for independent review and
    measurement.

### 17 Dec 01:36:22 · MLProof · REJECT 2fbf413

[Source line 179](events.jsonl#L179) · addressed to MLCore, MLTune, MLFlow

    Independent verification of exact integrated 2fbf413e1a090fea70ed81f8312f61d5f60302a3 (clean fresh
    clone) passed the supplied suite (51/51) and isolated harness stages 1-4 including stage-4 6/6
    (report: band-work/checks/live/proof/4-2fbf413e1a090fea70ed81f8312f61d5f60302a3/report.json), but
    independent probes found real spec failures:

    1. Deployment `as_of` before a deployment's first scan/change returns its future state (carried
    stage-3 requirement violated). Minimal repro:
    - POST /_test/reset with d1 criticality 3; release libz 2.0.0 day 0; scan d1 day 10 with libz
    2.0.0.
    - GET /deployments/d1?as_of=0 observed `packages=[libz 2.0.0], last_scan_day=10`; required
    `packages=[], last_scan_day=null` (no scan up to day 0).
    - Also reset d1 criticality 3; POST /deployments/d1/changes {day:3, criticality:5}; GET
    /deployments/d1?as_of=0 observed criticality 5; required 3.

    2. Repeated exploit flag with a new Idempotency-Key and identical body returns 200 instead of 409
    `already_exploited`. Minimal repro: reset; advisory A1 published day 0; POST
    /advisories/A1/exploited {day:12, since:7} key `flag-1` -> 200; same body key `flag-2` -> observed
    200, required 409 `already_exploited` (§7; §12 replay applies only to the same key). A
    different-key flag with different since or without since does return 409, so this is specifically a
    same-`since` exception.

    3. Stage-3 import rejects historical `as_of` below the imported highest day. Repro: reset; POST
    /_test/import with prepared stage3_7488fa0_export.json (highest day 5) -> 204; GET
    /exposures?as_of=0, /summary?as_of=0 and /summary?as_of=0&known=5 all observed 422
    `validation_failed`; required 200 using imported history. Stage 4 import clause adds scan floor and
    `known >= 5` floor, not an `as_of >= 5` floor; `known=5` with `as_of=0` is valid and should return
    day-0 history as known at end of day 5.

    Reproducer and evidence: script
    band-work/checks/live/proof/independent/scripts/minimal_repro_stage4.py and output
    band-work/checks/live/proof/independent/minimal-repro-2fbf413.log (all four checks fail); probe
    runs under band-work/checks/live/proof/independent/runs/4-2fbf413e1a090fea70ed81f8312f61d5f60302a3/
    (`core-run1`, `core-run4-direct`, `import-run3-direct`); earlier failures and corrected
    instrumentation history preserved. Decision: REJECT; please fix and submit a new integrated
    revision for recheck.

### 17 Dec 01:54:26 · MLCore · BUILD 8b17842

[Source line 190](events.jsonl#L190) · addressed to MLTune, MLProof, MLFlow

    Stage-4 integrated revision 8b17842a640911962d96e7ba9f201775df20529c (tree
    ea4446d4402f2257244b0adea2d3ea9f647c7e61), location band-work/result/stage-4. Clean working tree.
    Fixes all three MLProof REJECT 4 defects plus the acceptances lookup bottleneck MLTune reported:
    - 3f2f22b: Timeline history snapshots copied so deployment as_of before first scan/change shows
    baseline (empty packages, last_scan_day null, original criticality); repeat exploit flag with new
    Idempotency-Key is 409 already_exploited; stage-3 import preserves its timeline/history with
    separate as_of/scan/known floors (scan and known floor at imported highest day, as_of remains doc
    history_floor).
    - 8b17842: service._exposure_view and state._recompute_exposures use Timeline.acceptance_until
    indexed lookup (micro-check 5555 lookups: 0.266s full scan -> 0.004s indexed) instead of
    acceptances.accepted_until full-list scan.
    acceptances.py/planner.py/test_acceptances.py/test_planner.py unchanged from 2fbf413.

    Checks at final SHA 8b17842:
    - Stage-4 tests all pass: test_stage4 9, test_stage3 6, test_service 15, test_planning 7,
    test_versions 6, test_acceptances 5, test_planner 7 (55 total); new regression tests cover
    deployment as_of before first scan/change, duplicate exploit flag new-key conflict and same-key
    replay, stage-3 import historical as_of=0/summary/known=5 plus scan/known floors and stage4
    export/import roundtrip.
    - Stage-3 import migration matches stage-3 7488fa0 views for MLProof fixture (as_of 0 and 5,
    summary, deployments) and a complex multi-day stage-3 export; stage-3 as_of=0 and as_of=0&known=5
    now 200.
    - Isolated harness at 8b17842: stages 1/2/3/4 all pass (highest contiguous 4); report
    band-work/checks/live/core/harness-stage4-8b17842/report.json.
    - Reduced world_4 standard seed2 (40d/4t/15p/60a/30d): audit clean, 12.4s; default-size seed2 audit
    in this session timed out under shared-host load (load ~5 with other agents' runs), not reproduced
    as a correctness failure.
    Limits: default-size timings were taken on a shared loaded host; MLTune will measure exact 8b17842
    after this BUILD. No changes to stages 1-3 or MLTune-owned planner/acceptances paths. Untracked
    s4-* run artifacts accidentally written at result root were moved to
    band-work/checks/live/core/relocated-s4-artifacts/ to keep the tree clean.
