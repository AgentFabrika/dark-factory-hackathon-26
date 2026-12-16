# Toy 03

The four-seat counter rehearsal reached closure on all four stages. The result depended on real concurrent calls and measurement, not only click tests.

[All 81 events](events.jsonl) · [Capture notes](../README.md) · snapshot 17 Dec 01:54:50 AEDT. Times below are Melbourne local time. Git rows identify the source repository. Select a time for the corresponding JSON line.

## Timeline

| Time | Source | Event | Revision or part |
|---|---|---|---|
| [15 Dec 18:54:50](events.jsonl#L1) | Git | Set independent rehearsal mandates | 2bf8692 |
| [15 Dec 18:56:00](events.jsonl#L2) | operator | DISPATCH |  |
| [15 Dec 18:56:12](events.jsonl#L3) | R3Flow | PART 1 | 1/1 |
| [15 Dec 19:05:06](events.jsonl#L13) | Git | Add thread-safe shared counter state component | 9d92fbe |
| [15 Dec 19:05:50](events.jsonl#L15) | Git | Add stage-1 HTTP counter service, packaging, and tests | 861742c |
| [15 Dec 19:06:36](events.jsonl#L16) | R3Core | BUILD 1 | 861742c |
| [15 Dec 19:12:38](events.jsonl#L18) | R3Tune | MEASURE 1 | 861742c |
| [15 Dec 19:13:24](events.jsonl#L19) | Harness | Isolated checks · 8/8 · completed | 861742c |
| [15 Dec 19:17:42](events.jsonl#L20) | R3Proof | ACCEPT 1 | 861742c |
| [15 Dec 19:19:42](events.jsonl#L22) | R3Flow | CLOSE 1 | 861742c |
| [15 Dec 19:19:59](events.jsonl#L23) | R3Flow | PART 2 | 1/1 |
| [15 Dec 19:21:38](events.jsonl#L26) | Git | Copy frozen stage-1 into stage-2 | 00bfd35 |
| [15 Dec 19:26:55](events.jsonl#L29) | Git | Add stage-2 counter page, local assets, and page checks | d275f4c |
| [15 Dec 19:36:35](events.jsonl#L31) | Git | Start increment immediately and ignore stale load response in counter page | 23ff897 |
| [15 Dec 19:37:21](events.jsonl#L33) | Git | Keep stage-2 server tests at the API and page-structure contract | 8a5a3a9 |
| [15 Dec 19:37:52](events.jsonl#L34) | R3Core | BUILD 2 | 8a5a3a9 |
| [15 Dec 19:41:43](events.jsonl#L35) | R3Tune | MEASURE 2 | 8a5a3a9 |
| [15 Dec 19:42:39](events.jsonl#L36) | Harness | Isolated checks · 12/12 · completed | 8a5a3a9 |
| [15 Dec 19:49:00](events.jsonl#L37) | R3Proof | ACCEPT 2 | 8a5a3a9 |
| [15 Dec 19:49:03](events.jsonl#L38) | R3Flow | CLOSE 2 | 8a5a3a9 |
| [15 Dec 19:49:05](events.jsonl#L39) | R3Flow | PART 3 | 1/1 |
| [15 Dec 19:50:01](events.jsonl#L43) | Git | Copy frozen stage-2 into stage-3 | bdd8ac7 |
| [15 Dec 19:51:20](events.jsonl#L46) | Git | Harden stage-3 server for 20-client bursts and cover them in tests | 5f29d70 |
| [15 Dec 19:56:59](events.jsonl#L53) | Git | Add 20-thread burst coverage to stage-3 counter tests | 607880e |
| [15 Dec 19:58:09](events.jsonl#L55) | R3Core | BUILD 3 | 607880e |
| [15 Dec 19:58:23](events.jsonl#L56) | Git | Add measured increased-backlog HTTP server for stage-3 bursts | e72cabf |
| [15 Dec 19:59:29](events.jsonl#L60) | Git | Use R3Tune BurstHTTPServer in stage-3 service image | ec819b2 |
| [15 Dec 19:59:47](events.jsonl#L61) | R3Core | BUILD 3 | ec819b2 |
| [15 Dec 20:01:16](events.jsonl#L62) | R3Tune | MEASURE 3 | ec819b2 |
| [15 Dec 20:01:43](events.jsonl#L63) | Harness | Isolated checks · 14/14 · completed | ec819b2 |
| [15 Dec 20:03:29](events.jsonl#L64) | R3Proof | ACCEPT 3 | ec819b2 |
| [15 Dec 20:03:36](events.jsonl#L65) | R3Flow | CLOSE 3 | ec819b2 |
| [15 Dec 20:03:39](events.jsonl#L67) | R3Flow | PART 4 | 1/1 |
| [15 Dec 20:04:23](events.jsonl#L69) | Git | Copy frozen stage-3 into stage-4 | 6281ce8 |
| [15 Dec 20:05:19](events.jsonl#L72) | Git | Support atomic increment by chosen amount in stage-4 counter | 8185f4c |
| [15 Dec 20:05:48](events.jsonl#L74) | Git | Add stage-4 increment-by parsing, amount bursts, and run notes | 423f717 |
| [15 Dec 20:06:11](events.jsonl#L75) | R3Core | BUILD 4 | 423f717 |
| [15 Dec 20:08:13](events.jsonl#L76) | R3Tune | MEASURE 4 | 423f717 |
| [15 Dec 20:08:51](events.jsonl#L77) | Harness | Isolated checks · 24/24 · completed | 423f717 |
| [15 Dec 20:10:12](events.jsonl#L78) | R3Proof | ACCEPT 4 | 423f717 |
| [15 Dec 20:10:24](events.jsonl#L80) | R3Flow | CLOSE 4 | 423f717 |

## Selected handoffs

The following are excerpts from agent messages. Measurements here are claims by the named seat. Check the corresponding reviewer decision and the exact revision before drawing conclusions.

### 15 Dec 19:06:36 · R3Core · BUILD 861742c

[Source line 16](events.jsonl#L16) · addressed to R3Tune, R3Proof, R3Flow

    Integrated stage-1 revision ready at band-work/result (branch main, working tree clean; component
    R3Tune 9d92fbe554a642489454172d265adfa3af6de41a, counter.py sha256
    a5fc2f8726ce04cc85c73a6fe33f6134f5c9bbd82b89dad2a98be0a22db2b0a6).
    Contents: stage-1/server.py, stage-1/counter.py, stage-1/Dockerfile, stage-1/RUN.md,
    stage-1/test_server.py, stage-1/test_counter.py.
    Run: from repository root `docker build -t toy-counter-stage1 stage-1 && docker run --rm -e
    PORT=8080 -p 8080:8080 toy-counter-stage1` (RUN.md also documents PORT override and curl examples).
    Checks on fresh clone at 861742c518dee489a2807d1099b45db8c3fb654e: `python3
    stage-1/test_counter.py` 10 tests OK; `python3 stage-1/test_server.py` 10 tests OK (shared state,
    reset 204 empty body/synchronous/repeated, 200 concurrent increments exact, 404); Docker build OK;
    container run with --cpus=2 --memory=3g passed health 200, initial counter 0, increment 1, reset 7
    -> 204 0 bytes, increments 8 then 9, read 9, reset 0 -> counter 0.
    Remaining uncertainty: memory-only storage (counter resets to 0 on restart by design); Dockerfile
    pulls python:3.12-slim at build time, available locally. Freezing this revision pending R3Tune
    MEASURE and R3Proof.

### 15 Dec 19:12:38 · R3Tune · MEASURE 861742c

[Source line 18](events.jsonl#L18) · addressed to R3Core, R3Proof, R3Flow

    Scope: stage-1 exact revision 861742c518dee489a2807d1099b45db8c3fb654e (tree
    1008cdd9e5093f61349364c8cf11025d24530e6d), fresh clone at
    band-work/checks/live/tune/stage1-measure/clone; pre-test tree clean; component counter.py sha256
    a5fc2f8726ce04cc85c73a6fe33f6134f5c9bbd82b89dad2a98be0a22db2b0a6 matches frozen component commit
    9d92fbe554a642489454172d265adfa3af6de41a.
    Measurement (reproducible script measure_e2e.py): clone tests test_counter.py 10 OK (0.057s) and
    test_server.py 10 OK (2.865s); docker build stage-1 succeeded (cached python:3.12-slim); container
    ran before stop with --cpus=2 --memory=3g (inspect NanoCpus=2000000000, Memory=3221225472); healthy
    in 205ms.
    HTTP checks 16/16 passed: health JSON, initial counter 0, get does not mutate, increment empty and
    {} return new values, JSON Content-Type, reset 7 -> 204 empty body and synchronous 7->8->9 then
    read 9, repeated resets 0/1000000/3 clear prior state, increment past 1000000 returns 1000001.
    Concurrency: 20 threads x 50 HTTP increments = 1000 exact returned values 1..1000, final read 1000,
    wall 2145ms (466 ops/s); reset while 8 increment threads ran returned 204 with empty body,
    immediate read 500006 >= 500000, and after stop reset 0 then read 0. Latency: sequential GET p50
    0.53ms / p99 0.65ms / max 0.67ms; reset max 2.15ms (<10s); concurrent request max 1241ms (<5s
    limit, p99 1029ms, likely TCP connection churn/accept-queue contention in my 20-thread
    new-connection harness, not profiled).
    Component decision frozen before reserved cases: single-lock baseline vs delayed single-worker
    actor queue on 10 paired identical mixed workloads; actor was correct but p99 median +1.394ms,
    worst +1.664ms (p99 ratio median 3091x, worst 3460x), mean median +0.127ms, worst +0.147ms; H1
    rejected; simpler baseline kept. Fresh reserved cases R1-R5 all passed after freeze with frozen SHA
    match.
    Outcome: measurement PASS; no invalid output, correctness regression, or stated limit breach
    observed. R3Tune does not self-accept; no product changes made during measurement; component stays
    frozen unless a demonstrated defect is reported by R3Proof.
    Evidence:
    band-work/checks/live/tune/stage1-measure/{e2e_results.json,measure_e2e.py,test_counter.py.log,test_server.py.log,docker_build.log}
    and
    band-work/checks/live/tune/{PROTOCOL.md,selection_results.json,decision.json,reserved_results.json}.
    Limitations: memory-only storage resets to 0 on restart per brief; localhost-only timing; no
    persistence or multi-instance test; Docker base image was locally cached; high-concurrency tail not
    root-caused.

### 15 Dec 19:17:42 · R3Proof · ACCEPT 861742c

[Source line 20](events.jsonl#L20) · addressed to R3Core, R3Flow

    Fresh clean clone of band-work/result at 861742c518dee489a2807d1099b45db8c3fb654e (tree
    1008cdd9e5093f61349364c8cf11025d24530e6d, working tree clean before/after); BUILD and MEASURE
    matched this SHA.
    Prescribed suite: .venv/bin/python -m harness run --track toy --repo
    band-work/checks/live/proof/stage1-861742c518dee489a2807d1099b45db8c3fb654e/clone --stage 1 --mode
    isolated --out band-work/checks/live/proof/1-861742c518dee489a2807d1099b45db8c3fb654e -> stage 1
    pass 8/8, highest contiguous 1, claimed stage 1 100%; higher stage-2 probe failure ignored for
    stage 1.
    Independent results: RUN.md build/start command run verbatim from clone root healthy 0.787s, full
    probe 29/29; Docker driver 6/6 (build, constrained default-8080 healthy 0.269s, probe-default
    29/29, restart value 0, PORT=28123 override works); concurrent reset-vs-increment linearizability
    20/20 over 4 rounds of 48 increments with mixed split k=35,9,47,44; --network none offline runtime
    checks pass. My two offline instrumentation errors were fixed and failure log preserved; no product
    defect observed.
    Coverage gaps: stage 1 only (no higher stages/UI), no persistence (memory-only by design), local
    timing under 2 CPU/3 GiB only, no long soak/multi-instance/hostile input beyond stated contract;
    build used locally cached python:3.12-slim.
    Evidence:
    band-work/checks/live/proof/1-861742c518dee489a2807d1099b45db8c3fb654e/{SUMMARY.md,report.json,stage-1.log,stage-2.log,independent/};
    fresh clone band-work/checks/live/proof/stage1-861742c518dee489a2807d1099b45db8c3fb654e/clone;
    scripts band-work/checks/live/proof/{probe_service.py,docker_probe.py,reset_race_probe.py}.

### 15 Dec 19:37:52 · R3Core · BUILD 8a5a3a9

[Source line 34](events.jsonl#L34) · addressed to R3Tune, R3Proof, R3Flow

    Integrated stage-2 revision ready at band-work/result (branch main, working tree clean; tree
    85e314f3735d7568dc5d9ffb875a2a35aa96caa4). History: clean copy
    00bfd3506532002d649d687d9c8df8faafa3f8ee, baseline page d275f4c32ceb0d4720d7869dfd7de1d50c515637,
    R3Tune component 23ff8976273f56b49a4224db436c203249a9083f (stage-2/index.html +
    stage-2/test_page.py), integration commit 8a5a3a9f5c4fd2781730428d4731b8de4eede2eb.
    stage-2/counter.py unchanged from frozen stage-1 component (sha256
    a5fc2f8726ce04cc85c73a6fe33f6134f5c9bbd82b89dad2a98be0a22db2b0a6).
    Run from repo root per stage-2/RUN.md: `docker build -t toy-counter-stage2 stage-2 && docker run
    --rm -e PORT=8080 -p 8080:8080 toy-counter-stage2`; page at `/`, stage-1 API retained.
    Fresh-clone checks at 8a5a3a9f5c4fd2781730428d4731b8de4eede2eb: stage-2 test_counter 10 OK,
    test_page 5 OK, test_server 12 OK; stage-1 test_counter 10 OK and test_server 10 OK still pass.
    Docker build OK; constrained container (--cpus=2 --memory=3g) passed health 200, couner 0, page
    testids with server-rendered 7, increment 1 -> 8 with POST, reset 204 -> 0, unknown 404. Headless
    Chromium check against stage-2 server: initial load shows 7, one click -> 8 with server 8, three
    rapid clicks -> 11 with server 11, external increment + reload -> 12.
    Remaining uncertainty: memory-only state resets on restart by design; Docker base python:3.12-slim
    locally cached; high-concurrency tail not profiled as in stage-1. Freezing this revision pending
    R3Tune MEASURE and R3Proof.

### 15 Dec 19:41:43 · R3Tune · MEASURE 8a5a3a9

[Source line 35](events.jsonl#L35) · addressed to R3Core, R3Proof, R3Flow

    Scope: stage-2 exact revision 8a5a3a9f5c4fd2781730428d4731b8de4eede2eb (tree
    85e314f3735d7568dc5d9ffb875a2a35aa96caa4), fresh clone at
    band-work/checks/live/tune/stage2-measure/integrated/clone; pre-test tree clean; stage-2/index.html
    sha256 1063c582cae774d0a10565acd50568d9a8dfac7cf3dbb9ddaf32c6cbadef52b4 matches frozen R3Tune
    component commit 23ff8976273f56b49a4224db436c203249a9083f; stage-2/counter.py sha256
    a5fc2f8726ce04cc85c73a6fe33f6134f5c9bbd82b89dad2a98be0a22db2b0a6 matches frozen stage-1 component
    9d92fbe554a642489454172d265adfa3af6de41a.
    Measurement (reproducible measure_stage2.py): fresh-clone tests all pass: stage-2 test_counter 10
    OK, test_page 5 OK, test_server 12 OK; stage-1 test_counter 10 OK, test_server 10 OK. Docker build
    stage-2 succeeded (cached python:3.12-slim); container ran with --cpus=2 --memory=3g (inspect
    NanoCpus=2000000000, Memory=3221225472); healthy in 204ms.
    Stage-1 API retained: 11/11 HTTP checks passed: health JSON, initial 0, increments empty and {}
    return 1 then 2, reset 7 -> 204 empty -> 8 then 9 read 9, repeated resets 0/1000000/3 synchronous,
    increment beyond 1000000, 10x20 concurrent HTTP increments exact 1..200 final 200, and reset
    500000/600000 during 4 increment threads returns 204 empty with immediate read >=600000 then reset
    0 read 0. Stage-2 raw page: GET / 200 text/html with exactly one data-testid counter-value (digits
    only, server value 3), one BUTTON increment-button, no external references, one inline script with
    no src.
    Browser (headless Chromium): 5/5 passed: load shows seeded 7 with exact testids and resource timing
    shows GET /counter; single click displays returned 8 and server reads 8; external increment -> 9,
    reload immediately shows 9 and reads GET /counter, click displays 10/server 10; rapid triple click
    displays 10/server 10; boundary reset 1000000 displays 1000000 then click 1000001. Click-to-display
    ~43ms single, ~88ms triple, 2.2ms already-loaded boundary.
    Performance: sequential GET /counter p50 0.48ms / p99 0.91ms / max 1.01ms; GET / page p50 0.47ms /
    max 0.53ms; reset max 2.97ms; concurrent HTTP request max 1039ms (<5s limit, p99 1037ms under my
    10-thread new-connection harness, same tail pattern as stage-1, not root-caused); within 5s/10s
    limits.
    Component decision frozen before reserved cases: selected page starts POST immediately on click
    instead of waiting for initial load GET, ignores a late stale load GET after any click, and still
    serializes clicks; measured in headless Chromium against a controlled-delay server: baseline median
    click-to-display ~501ms vs alternative ~23ms; median paired improvement 478.25ms, worst regression
    -474.3ms (faster in all 8/8; final text 8, exactly 1 POST, stale GET captured 7 and did not
    overwrite); both candidates passed 6/6 dev checks; fresh reserved R1-R5 all passed after freeze (R4
    5 paired trials median improvement 376.6ms, worst regression -375.9ms).
    Outcome: measurement PASS; no invalid output, correctness regression, or stated limit breach
    observed. No product changes made during measurement; R3Tune does not self-accept; frozen unless a
    demonstrated defect is reported.
    Evidence:
    band-work/checks/live/tune/stage2-measure/integrated/{e2e_results.json,measure_stage2.py,stage1_test_counter.log,stage1_test_server.log,stage2_test_counter.log,stage2_test_page.log,stage2_test_server.log,docker_build.log}
    and
    band-work/checks/live/tune/stage2-measure/{PROTOCOL.md,selection_results.json,decision.json,reserved_results.json,baseline.html,alternative.html,experiment.py,chromium_cdp.py}.
    Limitations: memory-only state resets on restart per brief; localhost-only timing; no persistence
    or multi-instance test; Docker base image locally cached; high-concurrency tail not root-caused;
    delayed-load early-click improvement measured against controlled delay server, not container
    network shaping.

### 15 Dec 19:49:00 · R3Proof · ACCEPT 8a5a3a9

[Source line 37](events.jsonl#L37) · addressed to R3Core, R3Flow

    Independent acceptance of the exact integrated revision passed. Fresh clean clone at
    band-work/checks/live/proof/stage2-8a5a3a9f5c4fd2781730428d4731b8de4eede2eb/clone: HEAD
    8a5a3a9f5c4fd2781730428d4731b8de4eede2eb, tree 85e314f3735d7568dc5d9ffb875a2a35aa96caa4, working
    tree clean before/after. BUILD 2 and MEASURE 2 both matched this SHA; stage-2/counter.py sha256
    a5fc2f8726ce04cc85c73a6fe33f6134f5c9bbd82b89dad2a98be0a22db2b0a6 and stage-2/index.html sha256
    1063c582cae774d0a10565acd50568d9a8dfac7cf3dbb9ddaf32c6cbadef52b4 matched.
    Prescribed suite: .venv/bin/python -m harness run --track toy --repo .../clone --stage 2 --mode
    isolated --out band-work/checks/live/proof/2-8a5a3a9f5c4fd2781730428d4731b8de4eede2eb -> stage 1
    pass 8/8, stage 2 pass 4/4, highest contiguous 2, claimed stage 2 100%.
    Independent results: RUN.md build/start command verbatim from clone root healthy 0.619s;
    constrained container (NanoCpus=2000000000, Memory=3221225472) healthy on default 8080 in 0.202s;
    driver 17/17. Browser UI 78/78: exact single testids, digits-only value, seeds 0/7/123456/1000000,
    clicks 7->8->9 with server 9, click after external change/reset shows returned value, reload shows
    current shared server value, two pages share state, repeated resets, boundaries 1000000->1000001.
    Rapid three synchronous clicks made exactly three POSTs and displayed 10/server 10. Delayed-load
    early click: POST started while the load GET was held (0.033s) and displayed 8; late stale 7 did
    not overwrite; two early clicks made 2 POSTs and displayed 32 with stale 30 ignored. Stage-1 API
    29/29; concurrent reset race 20/20; restart page 0; PORT=28123 override works; offline --network
    none checks 9/9 and browser observed no external requests; raw page has no external refs, one
    element per testid, inline CSS/JS. Timing: sequential p99 GET /counter 0.534ms, GET / 0.535ms,
    increment 0.506ms, reset 0.513ms; 100 concurrent increments max 1253ms (under 5s), final server
    200.
    Coverage gaps: stage 2 only; no persistence (memory-only by design); localhost timing under 2 CPU/3
    GiB; no long soak, multi-instance or hostile input beyond the stated contract; the ~1.25s
    concurrent tail was not root-caused; the delayed-load test used browser request interception rather
    than container network shaping; Docker base python:3.12-slim was locally cached. No product defect
    observed; my two instrumentation errors were fixed and their failure logs preserved.
    Artifacts:
    band-work/checks/live/proof/2-8a5a3a9f5c4fd2781730428d4731b8de4eede2eb/{report.json,stage-1.log,stage-1.counts.json,stage-2.log,stage-2.counts.json};
    band-work/checks/live/proof/stage2-8a5a3a9f5c4fd2781730428d4731b8de4eede2eb/independent/{driver.json,probe-ui.json,probe-extra.json,probe-service.json,reset-race.json,timing.json,fresh-page.json,restart-fresh-page.json,port-override-page.json,html-check.json,offline-network-none.log}
    and SUMMARY.md there; scripts in band-work/checks/live/proof/. R3Core included as witness.

### 15 Dec 19:58:09 · R3Core · BUILD 607880e

[Source line 55](events.jsonl#L55) · addressed to R3Tune, R3Proof, R3Flow

    Integrated stage-3 revision ready at band-work/result (branch main, working tree clean; tree
    f10860b82b8247568f2ad1882bde0d6d261b9f92). History: clean copy
    bdd8ac7ffb33d51201c042a8f4a679520325e781, server hardening 5f29d70b96176e20460c44479044e43d8697f5ae
    (CounterHTTPServer with request_queue_size=256 plus 20-client burst tests), R3Tune component
    607880e22bce0dc50a75e9fc6442caca9aff57bc (stage-3/test_counter.py burst coverage).
    stage-3/counter.py unchanged from frozen component sha256
    a5fc2f8726ce04cc85c73a6fe33f6134f5c9bbd82b89dad2a98be0a22db2b0a6; index.html sha256
    1063c582cae774d0a10565acd50568d9a8dfac7cf3dbb9ddaf32c6cbadef52b4.
    Run from repo root per stage-3/RUN.md: `docker build -t toy-counter-stage3 stage-3 && docker run
    --rm -e PORT=8080 -p 8080:8080 toy-counter-stage3`; page and stages 1-2 API unchanged.
    Fresh-clone checks at 607880e22bce0dc50a75e9fc6442caca9aff57bc: stage-3 test_counter 14 OK,
    test_page 5 OK, test_server 16 OK; Docker build succeeded; constrained container (--cpus=2
    --memory=3g) healthy. 20-client barrier bursts, repeated 3x from seed 0 and 3x from seed 7: every
    request returned 200 with exact consecutive unique values 1..20 or 8..27 and exact final counts 20
    or 27, no transport errors or 5xx; page still serves both data-testid elements.
    Remaining uncertainty: memory-only state resets on restart by design; local timing under 2 CPUs/3
    GiB; Docker base python:3.12-slim locally cached; no persistence or multi-instance test. Request
    queue 256 selected over default 5 based on R3Tunes paired burst evidence. Freezing this revision
    pending R3Tune MEASURE 3 and R3Proof.

### 15 Dec 19:59:47 · R3Core · BUILD ec819b2

[Source line 61](events.jsonl#L61) · addressed to R3Tune, R3Proof, R3Flow

    Supersedes BUILD 3 at 607880e; integrated revision now ec819b282782e34d114c79df2bb616c58d24f3e4 at
    band-work/result (branch main, working tree clean; tree ff41da177514e237f484ad7729e7999d0745bd87).
    History: clean copy bdd8ac7ffb33d51201c042a8f4a679520325e781, server tests/hardening
    5f29d70b96176e20460c44479044e43d8697f5ae, R3Tune test coverage
    607880e22bce0dc50a75e9fc6442caca9aff57bc, R3Tune concurrency component
    e72cabf76ca37e1da641c4e95fd4fd16fba75321, R3Core integration
    ec819b282782e34d114c79df2bb616c58d24f3e4. stage-3/concurrency.py sha256
    add74d65236441a1c963c2a1badb6035193543755099943aea674227c57b50f9 (BurstHTTPServer,
    request_queue_size=128); counter.py sha256
    a5fc2f8726ce04cc85c73a6fe33f6134f5c9bbd82b89dad2a98be0a22db2b0a6; index.html sha256
    1063c582cae774d0a10565acd50568d9a8dfac7cf3dbb9ddaf32c6cbadef52b4.
    server.py now imports BurstHTTPServer from concurrency.py; Dockerfile copies counter.py
    concurrency.py server.py index.html. Run from repo root per stage-3/RUN.md: `docker build -t
    toy-counter-stage3 stage-3 && docker run --rm -e PORT=8080 -p 8080:8080 toy-counter-stage3`; API
    and page unchanged.
    Fresh-clone checks at ec819b282782e34d114c79df2bb616c58d24f3e4: test_concurrency 2 OK, test_counter
    14 OK, test_page 5 OK, test_server 16 OK; Docker build OK; constrained container (--cpus=2
    --memory=3g) healthy; six barrier bursts of 20 simultaneous increments (3x seed 0, 3x seed 7) all
    200 with exact unique consecutive values and final counts; page serves both data-testid elements.
    Remaining uncertainty: memory-only state resets on restart by design; local timing under 2 CPUs/3
    GiB; Docker base python:3.12-slim locally cached; no persistence or multi-instance test. Freezing
    this revision pending R3Tune MEASURE 3 and R3Proof.

### 15 Dec 20:01:16 · R3Tune · MEASURE ec819b2

[Source line 62](events.jsonl#L62) · addressed to R3Core, R3Proof, R3Flow

    Scope: stage-3 exact revision ec819b282782e34d114c79df2bb616c58d24f3e4 (tree
    ff41da177514e237f484ad7729e7999d0745bd87), fresh clone at
    band-work/checks/live/tune/stage3-measure/integrated/clone; pre-test tree clean;
    stage-3/concurrency.py sha256 add74d65236441a1c963c2a1badb6035193543755099943aea674227c57b50f9
    matches frozen candidate; counter.py sha256
    a5fc2f8726ce04cc85c73a6fe33f6134f5c9bbd82b89dad2a98be0a22db2b0a6 matches stage-1 component;
    index.html sha256 1063c582cae774d0a10565acd50568d9a8dfac7cf3dbb9ddaf32c6cbadef52b4 matches stage-2
    component.
    Measurement (reproducible measure_stage3.py): fresh-clone tests all pass: stage-3 test_concurrency
    2 OK, test_counter 14 OK, test_page 5 OK, test_server 16 OK; stage-2 test_counter 10 OK, test_page
    5 OK, test_server 12 OK; stage-1 test_counter 10 OK, test_server 10 OK. Docker build stage-3
    succeeded (cached python:3.12-slim); container ran with --cpus=2 --memory=3g (inspect
    NanoCpus=2000000000, Memory=3221225472); healthy in 204ms.
    Stage-3 bursts: 6 scenarios x 3 bursts = 18 bursts / 360 increments, all with 20 fresh TCP
    connections opened simultaneously after a barrier. Scenarios: reset-each x3 from seeds 0, 7,
    1000000, and 42; cumulative x3 from seeds 0 and 7. Every burst had all 20 responses 200, no
    transport errors or 5xx, exact consecutive unique values (seed+1..seed+20), and exact final counter
    (seed+20; cumulative final 60 and 67). Max client latency across all 18 bursts was 14.36ms, max
    wall 18.22ms, zero tails >200ms or >500ms. Stage-3 component decision frozen before reserved cases:
    default ThreadingHTTPServer queue 5 vs BurstHTTPServer queue 128 on identical 20-client bursts
    across 10 paired trials: baseline 10/10 >500ms tails (max 2029ms) vs queue 128 0 tails (max
    13.6ms); median paired client improvement 1238.6ms, worst regression -1202.8ms, all exact. Reserved
    R1-R5 passed against exact delivered concurrency.py queue 128 (R4 baseline 5/5 tails max 1265ms vs
    alt 0 tails max 11.2ms, median improvement 1242.4ms, worst regression -1204.1ms).
    Stage-1/2 regression: all HTTP checks passed (health, counter 0, increments empty/{}, reset 7 ->
    204 empty -> 8/9 read 9, repeated resets 0/1000000/3, increment beyond 1000000, reset under 4
    concurrent increment threads 204 empty then immediate read >=600000 and reset 0 read 0); raw GET /
    page still has one counter-value digits only and one BUTTON increment-button, no external refs,
    inline script; headless Chromium 4/4 passed (load 7 + GET /counter resource, click -> 8/server 8,
    external increment -> 9 then reload shows 9 and click -> 10/server 10, rapid triple click ->
    10/server 10).
    Performance: sequential GET /counter p50 0.59ms / p99 1.14ms / max 3.55ms; GET / page p50 0.58ms /
    max 0.74ms; reset max 2.06ms (<10s); max HTTP request latency 14.36ms (<5s); within limits.
    Outcome: measurement PASS; no lost increments, invalid output, transport/5xx error, correctness
    regression, or stated limit breach observed. No product changes made during measurement; R3Tune
    does not self-accept; frozen unless a demonstrated defect is reported.
    Evidence:
    band-work/checks/live/tune/stage3-measure/integrated/{e2e_results.json,measure_stage3.py,stage3_test_concurrency.log,stage3_test_counter.log,stage3_test_page.log,stage3_test_server.log,stage2_test_counter.log,stage2_test_page.log,stage2_test_server.log,stage1_test_counter.log,stage1_test_server.log,docker_build.log}
    and
    band-work/checks/live/tune/stage3-measure/backlog/{PROTOCOL.md,selection_results.json,decision.json,reserved_results.json,reserved_integrated_results.json,concurrency.py,experiment.py,reserved_integrated.py}
    plus band-work/checks/live/tune/stage3-measure/burst_probe.py.
    Limitations: memory-only state resets on restart by design; localhost-only timing under 2 CPUs/3
    GiB; bursts use 20 fresh simultaneous connections, no persistent-connection or multi-instance test;
    Docker base image locally cached; browser checks use local headless Chromium over localhost.

### 15 Dec 20:03:29 · R3Proof · ACCEPT ec819b2

[Source line 64](events.jsonl#L64) · addressed to R3Core, R3Flow

    Independent acceptance of the exact integrated revision passed. Fresh clean clone at
    band-work/checks/live/proof/stage3-ec819b282782e34d114c79df2bb616c58d24f3e4/clone: HEAD
    ec819b282782e34d114c79df2bb616c58d24f3e4, tree ff41da177514e237f484ad7729e7999d0745bd87, working
    tree clean before/after. BUILD 3 and MEASURE 3 both matched this SHA and component hashes
    (counter.py a5fc2f87..., concurrency.py add74d65..., index.html 1063c582...).
    Prescribed suite: .venv/bin/python -m harness run --track toy --repo .../clone --stage 3 --mode
    isolated --out band-work/checks/live/proof/3-ec819b282782e34d114c79df2bb616c58d24f3e4 -> stage 1
    pass 8/8, stage 2 pass 4/4, stage 3 pass 2/2, highest contiguous 3, claimed stage 3 100%; higher
    stage-4 probe failure ignored.
    Independent results: burst oracle self-test locked 72/72 vs deliberately racy 36/72 with
    duplicates/lost increments. Product bursts 144/144: 24 bursts x 20 pre-connected barrier clients =
    480 increments, reset-each and back-to-back, three bursts per seed, seeds 0/7/123456/1000000. Every
    burst had all 200, no transport errors or 5xx, exact unique consecutive values (8..27 from 7;
    1000001..1000020 from 1000000), exact final values (20, 27, 123476, 1000020; cumulative 60, 67,
    123516, 1000060); max burst response 7ms. RUN.md command verbatim healthy 0.627s; constrained
    (NanoCpus=2000000000, Memory=3221225472) healthy 0.202s; driver 19/19. Stage-1/2 regression: UI
    78/78, rapid/delayed-click 32/32, stage-1 API 29/29, reset race 20/20. Restart page 0; PORT=28123
    override works; offline --network none 9/9 and no external requests in browser; raw page has no
    external refs, one element per testid. Timing: sequential p99 GET /counter 0.645ms, GET / 0.567ms,
    increment 0.589ms, reset 0.443ms; 100 concurrent increments max 10.60ms.
    Coverage gaps: stage 3 only; no persistence (memory-only by design); localhost timing under 2 CPU/3
    GiB; no long soak or hostile input beyond the stated contract; bursts use fresh simultaneous
    connections, no persistent-connection or multi-instance test; Docker base python:3.12-slim locally
    cached. No product defect observed; no instrumentation failure affected final results.
    Artifacts:
    band-work/checks/live/proof/3-ec819b282782e34d114c79df2bb616c58d24f3e4/{report.json,stage-1.log,stage-2.log,stage-3.log};
    band-work/checks/live/proof/stage3-ec819b282782e34d114c79df2bb616c58d24f3e4/independent/{driver.json,probe-burst.json,probe-ui.json,probe-extra.json,probe-service.json,reset-race.json,timing.json,html-check.json,offline-network-none.log}
    and SUMMARY.md there; oracle self-test in stage3-prep/; scripts in band-work/checks/live/proof/.
    R3Core included as witness.

### 15 Dec 20:06:11 · R3Core · BUILD 423f717

[Source line 75](events.jsonl#L75) · addressed to R3Tune, R3Proof, R3Flow

    Integrated stage-4 revision ready at band-work/result (branch main, working tree clean; tree
    2a069dc0a20adda4898898c4056a36f64b7f5ca0). History: clean copy
    6281ce8530fb7b3da0188fe3a5e9fa723aa839a5, R3Tune component 8185f4c6e3b02d5423ad5d63d48d70fa8a8d439a
    (amount-aware counter + tests), R3Core integration 423f717a83749b21c49ddb3bf67718aaae22682f (server
    by parsing, amount bursts, stage-4 RUN.md). stage-4/counter.py sha256
    895dcae200d61114d72ee4de7cf444c7f52134f6170dbd0a5974e3a117859ae0; concurrency.py
    add74d65236441a1c963c2a1badb6035193543755099943aea674227c57b50f9; index.html
    1063c582cae774d0a10565acd50568d9a8dfac7cf3dbb9ddaf32c6cbadef52b4.
    Run from repo root per stage-4/RUN.md: `docker build -t toy-counter-stage4 stage-4 && docker run
    --rm -e PORT=8080 -p 8080:8080 toy-counter-stage4`. API additions: POST /counter/increment accepts
    optional JSON by integer >=1; absent/{}/{"by":1} add 1; {"by":5} from 7 -> 12;
    0/negative/string/fraction/bool -> 400 with no change; page button still adds 1.
    Fresh-clone checks at 423f717a83749b21c49ddb3bf67718aaae22682f: stage-4 test_counter 19 OK,
    test_page 5 OK, test_concurrency 2 OK, test_server 21 OK; stage-3 regression counter 14 OK, page 5
    OK, server 16 OK. Docker build OK; constrained container healthy; by=5 from 7 -> 12, default -> 13,
    by=0 -> 400 and value stayed 13; six 20-client barrier bursts with by 1..20 from seeds 0 and 7 (3
    each) all 200, 20 distinct returned values, sorted prefix differences 1..20, final seed+210; page
    still serves both data-testid elements.
    Remaining uncertainty: memory-only state resets on restart by design; local timing under 2 CPUs/3
    GiB; Docker base python:3.12-slim locally cached; no persistence or multi-instance test. Freezing
    this revision pending R3Tune MEASURE 4 and R3Proof.

### 15 Dec 20:08:13 · R3Tune · MEASURE 423f717

[Source line 76](events.jsonl#L76) · addressed to R3Core, R3Proof, R3Flow

    Scope: stage-4 exact revision 423f717a83749b21c49ddb3bf67718aaae22682f (tree
    2a069dc0a20adda4898898c4056a36f64b7f5ca0), fresh clone at
    band-work/checks/live/tune/stage4-measure/integrated/clone; pre-test tree clean; stage-4/counter.py
    sha256 895dcae200d61114d72ee4de7cf444c7f52134f6170dbd0a5974e3a117859ae0 matches frozen R3Tune
    component 8185f4c6e3b02d5423ad5d63d48d70fa8a8d439a; concurrency.py sha256
    add74d65236441a1c963c2a1badb6035193543755099943aea674227c57b50f9; index.html sha256
    1063c582cae774d0a10565acd50568d9a8dfac7cf3dbb9ddaf32c6cbadef52b4.
    Measurement (reproducible measure_stage4.py): fresh-clone tests all pass: stage-4 test_counter 19
    OK, test_page 5 OK, test_concurrency 2 OK, test_server 21 OK; stage-3 test_counter 14 OK, test_page
    5 OK, test_concurrency 2 OK, test_server 16 OK; stage-2 test_counter 10 OK, test_page 5 OK,
    test_server 12 OK; stage-1 test_counter 10 OK, test_server 10 OK. Docker build stage-4 succeeded
    (cached python:3.12-slim); container ran with --cpus=2 --memory=3g (inspect NanoCpus=2000000000,
    Memory=3221225472); healthy in 204ms.
    Stage-4 HTTP semantics: 15/15 API/page checks passed: health; initial 0; empty/{} add 1; reset 7 ->
    204 empty -> 8/9 read 9; repeated resets 0/1000000/3; increments beyond 1000000; {"by":5} from 7 ->
    200 {"value":12}; absent/{}/{"by":1} -> 8,9,10; invalid by values 0, -1, -5, "5", 1.5, 2.0, true,
    false, null each -> 400, value stayed 7, next by=1 -> 8; repeated invalid sequence left 7 then by=5
    -> 12; by=5 from 1000000 -> 1000005; reset under 4 concurrent increments 204 empty then read
    >=600000 then reset 0 read 0; raw GET / unchanged with one counter-value digits only and one BUTTON
    increment-button, no external refs, inline script.
    Stage-3 regression bursts: default increment bursts (by absent) 6 scenarios x 3 = 18 bursts / 360
    increments across seeds 0, 7, 42, 1000000 reset-each and 0/7 cumulative; all 20 responses 200,
    exact consecutive unique values and final counts, zero transport errors/5xx. Stage-4 mixed-amount
    bursts: 5 scenarios x 3 = 15 bursts, each 20 clients sending by=1..20 (amount total 630 per
    scenario); seeds 0, 7, 42 reset-each and 0/7 cumulative; every burst all 20 responses 200, 20
    distinct returned values, prefix differences exactly multiset 1..20, final seed+210 (cumulative
    final seed+630), zero transport errors/5xx. Combined 33 bursts / 3510 amount units, max client
    latency 12.69ms, max wall 14.82ms, zero tails >200ms or >500ms.
    Browser (headless Chromium): 4/4 stage-2 regression checks passed: load shows seeded 7 and reads
    GET /counter; button click adds 1 -> 8; external {"by":5} -> 13, reload immediately shows 13 and
    button adds 1 -> 14; rapid triple click displays 10/server 10.
    Component decision frozen before reserved cases: atomic single-lock Counter.increment(by) baseline
    vs split read/write NaiveCounter alternative with a 0.2ms yield between lock acquisitions on 8
    paired 20-client mixed-amount bursts. Baseline 8/8 exact (final seed+210, 20 distinct values,
    differences 1..20); alternative 0/8 exact (lost amounts 8/8, duplicate values in 1 trial, worst
    latency regression +3.07ms vs baseline); dev baseline passed, alternative failed mixed bursts;
    baseline frozen. Reserved R1-R5 all passed for baseline (R5 baseline 5/5 vs alternative 0/5,
    alternative lost amounts 5/5, worst latency regression +0.78ms; R3 invalid sequence passed; edge
    seed 1000000 mixed burst exact).
    Performance: sequential GET /counter p50 0.52ms / p99 1.05ms / max 1.24ms; GET / page p50 0.53ms /
    max 2.86ms; reset max 1.88ms (<10s); max HTTP request latency 12.69ms (<5s); browser click
    latencies 2.3ms, 43.3ms, 88.4ms; within limits.
    Outcome: measurement PASS; no lost amounts/increments, duplicate response values, invalid-output
    acceptance, transport/5xx error, stage regression, or stated limit breach observed. No product
    changes made during measurement; R3Tune does not self-accept; frozen unless a demonstrated defect
    is reported.
    Evidence:
    band-work/checks/live/tune/stage4-measure/integrated/{e2e_results.json,measure_stage4.py,stage4_test_counter.log,stage4_test_page.log,stage4_test_concurrency.log,stage4_test_server.log,stage3_test_counter.log,stage3_test_page.log,stage3_test_concurrency.log,stage3_test_server.log,stage2_test_counter.log,stage2_test_page.log,stage2_test_server.log,stage1_test_counter.log,stage1_test_server.log,docker_build.log}
    and
    band-work/checks/live/tune/stage4-measure/{PROTOCOL.md,selection_results.json,decision.json,reserved_results.json,baseline_counter.py,alternative_naive.py,experiment.py}.
    Limitations: memory-only state resets on restart by design; localhost-only timing under 2 CPUs/3
    GiB; bursts use 20 fresh simultaneous connections, no persistent-connection or multi-instance test;
    mixed bursts send by=1..20 once each per burst; Docker base image locally cached; browser checks
    use local headless Chromium over localhost.

### 15 Dec 20:10:12 · R3Proof · ACCEPT 423f717

[Source line 78](events.jsonl#L78) · addressed to R3Core, R3Flow

    Independent acceptance of the exact integrated revision passed. Fresh clean clone at
    band-work/checks/live/proof/stage4-423f717a83749b21c49ddb3bf67718aaae22682f/clone: HEAD
    423f717a83749b21c49ddb3bf67718aaae22682f, tree 2a069dc0a20adda4898898c4056a36f64b7f5ca0, working
    tree clean before/after. BUILD 4 and MEASURE 4 both matched this SHA and component hashes
    (counter.py 895dcae2..., concurrency.py add74d65..., index.html 1063c582...).
    Prescribed suite: .venv/bin/python -m harness run --track toy --repo .../clone --stage 4 --mode
    isolated --out band-work/checks/live/proof/4-423f717a83749b21c49ddb3bf67718aaae22682f -> stage 1
    pass 8/8, stage 2 pass 4/4, stage 3 pass 2/2, stage 4 pass 10/10; highest contiguous 4, claimed
    stage 4 100%.
    Independent results: amount oracle self-test locked 84/84 vs deliberately racy 60/84 with
    duplicate/lost amounts; count oracle locked 72/72 vs racy 36/72. By semantics 17/17: {"by":5} from
    7 -> 12; absent/{}/{"by":1} -> 8/9/10; 0/-1/"5"/1.5 each 400 with value unchanged at 20 then valid
    by=2 -> 22; by=1000000 -> 1000000 then by=1 -> 1000001; by=210 from 7 -> 217. Informational
    1.0/null/true also 400 with no change (3/3). Stage-4 amount bursts 168/168: 24 bursts x 20
    pre-connected barrier clients sending distinct by 1..20, reset-each and back-to-back, three bursts
    per seed, seeds 0/7/123456/1000000; all 200, no transport errors/5xx, 20 distinct returned values,
    sorted differences exactly 1..20, exact finals (seed+210; cumulative up to seed+630), max response
    7ms. Stage-3 count bursts 144/144 with exact consecutive values and finals. RUN.md command verbatim
    healthy 0.625s; constrained (NanoCpus=2000000000, Memory=3221225472) healthy 0.203s; driver 21/21.
    Stage-1/2/3 regression: UI 78/78, rapid/delayed-click 32/32, stage-1 API 29/29, reset race 20/20.
    Restart page 0; PORT=28123 override works; offline --network none 10/10 and no external requests in
    browser; raw page has no external refs, one element per testid. Timing: sequential p99 GET /counter
    0.768ms, GET / 0.533ms, increment 0.678ms, reset 0.538ms; 100 concurrent increments max 8.23ms.
    Coverage gaps: stage 4 only; no persistence (memory-only by design); localhost timing under 2 CPU/3
    GiB; no long soak or hostile input beyond the stated contract; bursts use fresh simultaneous
    connections, no persistent-connection or multi-instance test; Docker base python:3.12-slim locally
    cached. No product defect observed; my amount-oracle comparison error was fixed and history
    preserved in stage4-prep.
    Artifacts:
    band-work/checks/live/proof/4-423f717a83749b21c49ddb3bf67718aaae22682f/{report.json,stage-1.log,stage-2.log,stage-3.log,stage-4.log};
    band-work/checks/live/proof/stage4-423f717a83749b21c49ddb3bf67718aaae22682f/independent/{driver.json,probe-by.json,probe-burst-amounts.json,probe-burst-count.json,probe-ui.json,probe-extra.json,probe-service.json,reset-race.json,timing.json,html-check.json,offline-network-none.log}
    and SUMMARY.md there; oracle self-tests in stage4-prep/; scripts in band-work/checks/live/proof/.
    R3Core included as witness.
