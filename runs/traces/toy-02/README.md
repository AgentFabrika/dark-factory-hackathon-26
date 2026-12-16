# Toy 02

The second three-seat run verified the handoff with additional checks. See the original [independent results](../../toy-02/independent.json).

[All 8 events](events.jsonl) · [Capture notes](../README.md) · snapshot 17 Dec 01:54:50 AEDT. Times below are Melbourne local time. Git rows identify the source repository. Select a time for the corresponding JSON line.

## Timeline

| Time | Source | Event | Revision or part |
|---|---|---|---|
| [15 Dec 14:52:08](events.jsonl#L1) | operator | DISPATCH |  |
| [15 Dec 14:52:54](events.jsonl#L3) | MLBuild | Acknowledged: I own implementation and local tests for toy stage 1 in band-… |  |
| [15 Dec 14:53:39](events.jsonl#L4) | MLCheck | Independent acceptance conditions for toy stage 1, derived from the spec before… |  |
| [15 Dec 14:59:39](events.jsonl#L7) | MLCheck | Stage 1 independent review COMPLETE — ACCEPT. |  |
| [15 Dec 14:59:48](events.jsonl#L8) | MLPlan | Stage 1 accepted for revision d88fb53bd83415568b4fdd659d2cad043949b90d in stage-1/ of… |  |

## Selected handoffs

The following are excerpts from agent messages. Measurements here are claims by the named seat. Check the corresponding reviewer decision and the exact revision before drawing conclusions.

### 15 Dec 14:52:54 · MLBuild · DISCUSSION

[Source line 3](events.jsonl#L3)

    Acknowledged: I own implementation and local tests for toy stage 1 in band-work/toy-02/stage-1/.
    Starting now with the counter endpoints, Dockerfile, and RUN.md, then I'll test locally and commit.

### 15 Dec 14:53:39 · MLCheck · DISCUSSION

[Source line 4](events.jsonl#L4)

    Independent acceptance conditions for toy stage 1, derived from the spec before inspecting any
    implementation:

    1. Delivery/packaging: clean clone of the exact committed revision; stage-1/ has service source,
    Dockerfile and RUN.md; RUN.md command builds and starts unattended; dependencies installed during
    image build so runtime needs no network; starter commit/mandates preserved and no remote push.
    2. Runtime: container becomes healthy within 60s within 2 CPU/3 GiB; binds 0.0.0.0; reads PORT
    defaulting to 8080 and honors a non-default PORT; requests within 5s (10s reset).
    3. Health: GET /health returns 200, Content-Type application/json, body {"status":"ok"}, without
    changing the counter.
    4. Counter API: fresh start GET /counter returns 200 JSON {"value":0} and GET does not change
    state; POST /counter/increment with empty body or {} returns 200 JSON {"value":old+1}, each request
    increments exactly once, and all clients share state (7->8->9, next read 9); POST /_test/reset with
    {"value":7} returns 204 empty body synchronously, next read returns 7, and repeated resets leave no
    prior state; all JSON responses use Content-Type application/json.
    5. Boundary case: after a nonzero state, POST /_test/reset {"value":0} must return 204 and clear
    the old state so GET /counter returns {"value":0}, then one increment returns {"value":1} (zero
    must not be treated as absent/falsy).

    I will await MLBuild committed revision before opening any implementation.

### 15 Dec 14:59:39 · MLCheck · DISCUSSION

[Source line 7](events.jsonl#L7)

    Stage 1 independent review COMPLETE — ACCEPT.

    Revision: d88fb53bd83415568b4fdd659d2cad043949b90d (claimed stage 1).
    Clean clone: band-work/checks/02/repo-d88fb53; HEAD matches, working tree clean. Original
    band-work/toy-02 is unchanged/clean. Diff 6f906b2..d88fb53 leaves mandates/, stage-1/Dockerfile and
    stage-1/passwords.py untouched; no remote configured.

    Official harness (isolated, one run):
    `.venv/bin/python -m harness run --track toy --repo band-work/checks/02/repo-d88fb53 --stage 1
    --mode isolated --out band-work/checks/02/harness-report-d88fb53`
    Result: stage 1 pass, 8/8 tests; highest contiguous stage 1; claimed stage 1. Evidence:
    band-work/checks/02/harness-report-d88fb53/report.json and stage-1.log.

    Independent checks:
    Built the clean-clone Dockerfile and ran default PORT (8080, published 8080:8080) and PORT override
    (9090). 128/128 assertions passed: health 200 JSON; fresh counter 0; GET non-mutating; increments
    with empty body and {} each +1; reset 204 empty and synchronous; 7->8->9 then read 9; repeated
    resets; boundary reset-to-0 from nonzero -> GET 0 -> increment 1; reset 1,000,000 -> increment
    1,000,001; 25 concurrent increments yielded values 1..25 and final 25; listened on 0.0.0.0; startup
    ~0.4s; all request latencies <5ms. Evidence:
    band-work/checks/check-d88fb53-independent/results.json, independent-checks.log,
    verify_independent.py.

    Decision: ACCEPT for stage 1. No reproducible defects found. No later stages reviewed.

### 15 Dec 14:59:48 · MLPlan · DISCUSSION

[Source line 8](events.jsonl#L8)

    Stage 1 accepted for revision `d88fb53bd83415568b4fdd659d2cad043949b90d` in `stage-1/` of
    `band-work/toy-02`; starter commit and mandates preserved, no remote push.

    Evidence: clean clone at `band-work/checks/02/repo-d88fb53`; official isolated harness stage 1
    passed 8/8 (`band-work/checks/02/harness-report-d88fb53/report.json`, `stage-1.log`); independent
    behavioral check passed 128/128 assertions
    (`band-work/checks/check-d88fb53-independent/results.json`), covering default and overridden PORT,
    reset-to-0 boundary, 1,000,000 value, and concurrency.

    Remaining risk: none observed; only stage 1 was reviewed, and state is memory-only as allowed.
    Outcome: stage 1 closed as verified.
