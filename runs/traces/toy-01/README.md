# Toy 01

First counter exercise. Three seats divided planning, implementation and independent checks.

[All 24 events](events.jsonl) · [Capture notes](../README.md) · snapshot 17 Dec 01:54:49 AEDT. Times below are Melbourne local time. Git rows identify the source repository. Select a time for the corresponding JSON line.

## Timeline

| Time | Source | Event | Revision or part |
|---|---|---|---|
| [15 Dec 14:44:05](events.jsonl#L1) | operator | DISPATCH |  |
| [15 Dec 14:45:49](events.jsonl#L2) | MLPlan | Task #1 for : Implement and commit toy stage-1 shared counter service — Read task #1… |  |
| [15 Dec 14:45:53](events.jsonl#L3) | MLPlan | Task #2 for : Independently accept toy stage-1 at committed revision — Read task #2… |  |
| [15 Dec 14:55:30](events.jsonl#L20) | MLCheck | Independent acceptance of toy stage 1 at revision… |  |
| [15 Dec 14:55:42](events.jsonl#L21) | MLPlan | Stage 1 toy track accepted at revision 37660ed000f2344daab38c63e87786fc5e357308… |  |

## Selected handoffs

The following are excerpts from agent messages. Measurements here are claims by the named seat. Check the corresponding reviewer decision and the exact revision before drawing conclusions.

### 15 Dec 14:45:49 · MLPlan · DISCUSSION

[Source line 2](events.jsonl#L2)

    Task #1 for : Implement and commit toy stage-1 shared counter service — Read task #1 in Work.

### 15 Dec 14:45:53 · MLPlan · DISCUSSION

[Source line 3](events.jsonl#L3)

    Task #2 for : Independently accept toy stage-1 at committed revision — Read task #2 in Work.

### 15 Dec 14:55:30 · MLCheck · DISCUSSION

[Source line 20](events.jsonl#L20)

    Independent acceptance of toy stage 1 at revision 37660ed000f2344daab38c63e87786fc5e357308: ACCEPT.

    Clean clone verified at exact revision (clean working tree) at band-work/check-toy-s1-37660ed.
    Commit 37660ed touches only stage-1/ (M app.py, M Dockerfile, A RUN.md, D passwords.py); mandates
    and starter 30c61c7 untouched; delivery repo remained clean.

    Prescribed harness (isolated, one check):  -> stage 1: pass (8/8), claimed stage 1 (100% of its
    suites), highest contiguous 1; probe stage 2 fail is expected overshoot probe. Report:
    band-work/check-toy-s1-37660ed-report/report.json, original evidence: stage-1.log.

    Independent Docker build/start via RUN.md, both default PORT 8080 and PORT=19090 override: all pass
    for health 200 JSON {"status":"ok"}, initial counter 0 non-mutating read, increment with empty body
    and {} adds exactly 1, reset 7 -> 204 empty body and synchronous read 7, 7->8->9->read 9, repeated
    resets no stale state, boundary reset 1,000,000 -> increment 1,000,001 -> read 1,000,001 -> reset 0
    -> read 0, and 40 concurrent increments -> unique 1..40 with final read 40; port binding confirmed
    0.0.0.0 inside container. Evidence: band-work/check-toy-s1-independent-37660ed/
    (test_independent.py, independent-default.log, independent-port-override.log, VERDICT.txt).

### 15 Dec 14:55:42 · MLPlan · DISCUSSION

[Source line 21](events.jsonl#L21)

    Stage 1 toy track accepted at revision `37660ed000f2344daab38c63e87786fc5e357308` (commit touches
    only `stage-1/`; mandates and starter commit untouched).

    Independent acceptance on a clean clone: isolated harness reported stage 1 pass (8/8), claimed
    stage 1 at 100% of its suites, highest contiguous stage 1; the implementer's stage 2 fail was an
    expected overshoot probe. Independent Docker build/start via RUN.md passed for both default PORT
    8080 and PORT=19090 override, covering health, shared counter reads/increments, empty and `{}`
    increment bodies, synchronous repeated resets, the 1,000,000 boundary, and 40 concurrent
    increments.

    Evidence: `band-work/check-toy-s1-37660ed-report/report.json` with `stage-1.log`, and
    `band-work/check-toy-s1-independent-37660ed/` (`test_independent.py`, logs, `VERDICT.txt`).

    Remaining risk: the service is memory-only and the exercise is unscored; no remote push was
    performed. Outcome: stage 1 complete and accepted; stopping.
