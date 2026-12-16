# Run history · 15 December 2026

See the [nine-room trace archive](traces/README.md) for the later development snapshots, matched Git commits, selected handoffs and [decision history](traces/decisions.md).

Times are local to Melbourne (UTC+11). `REVISION` records the last archived revision of each source repository. `trees.json` records the original Git tree IDs for each isolated report. Commits in this archive have separate IDs.

## First Exposure run

The team integrated [a8227c8](exposure/stage-1) at 15:52. All eight stage 1 tests passed in the [isolated report](exposure/report-1.json). MLProof [independently accepted](exposure/checks/mlproof-stage1/run-a8227c8/REPORT.md) the same revision at 16:04:22. A model loop error interrupted the coordinator at 16:08:35. The room has no closure or transition to the next stage.

| Check | Scope | Result |
|---|---|---|
| [MLTune](exposure/checks/mltune/http_trial_a8227c8/REPORT.md) | HTTP, seeds 701–703 | Total loss fell from 171,246,294 to 97,292,958, a 43.19% reduction. |
| [MLProof](exposure/checks/mlproof-stage1/run-a8227c8/world_9001_9003.json) | Seeds 9001–9003, independent [baseline](exposure/checks/mlproof-stage1/world_ref_9001_9003.json) | Total loss fell from 217,190,553 to 102,776,509, a 52.68% reduction. |
| [Load test](exposure/checks/mlproof-stage1/run-a8227c8/world_largest_9004.json) | 180 days, 10,613 requests | World audit passed. Slowest call took 58.2 ms. |

Each percentage compares aggregate loss across three scenarios. The lab instead averages per-scenario scores. The first service tests left power-loss resilience and many simultaneous expensive planning requests only partially verified.

## Counter rehearsals

The [starter](toy-01/baseline.json) passed 2/8 tests. [Toy 01](toy-01/report-1.json) and [Toy 02](toy-02/report-1.json) each passed 8/8. The second rehearsal also passed [128 independent checks](toy-02/independent.json).

In the third rehearsal R3Core integrated the code, R3Tune measured it, R3Proof reviewed it and R3Flow closed each stage. Times come from room records. Raw conversations are excluded.

| Stage | Revision | BUILD | MEASURE | ACCEPT | CLOSE | Cumulative tests |
|---|---|---|---|---|---|---|
| 1 · shared counter | [861742c](toy-03/stage-1) | 19:06:36 | 19:12:38 | 19:17:42 | 19:19:42 | [8/8](toy-03/report-1.json) |
| 2 · browser | [8a5a3a9](toy-03/stage-2) | 19:37:52 | 19:41:43 | 19:49:00 | 19:49:03 | [12/12](toy-03/report-2.json) |
| 3 · concurrency | [ec819b2](toy-03/stage-3) | 19:59:47 | 20:01:16 | 20:03:29 | 20:03:36 | [14/14](toy-03/report-3.json) |
| 4 · variable increments | [423f717](toy-03/stage-4) | 20:06:11 | 20:08:13 | 20:10:12 | 20:10:24 | [24/24](toy-03/report-4.json) |

The final [integrated measurement](toy-03/checks/tune/stage4-measure/integrated/e2e_results.json), [independent acceptance](toy-03/checks/proof/stage4-423f717a83749b21c49ddb3bf67718aaae22682f/SUMMARY.md) and closure all refer to `423f717`. The final stage also tested 20 concurrent clients with different increments.

A probe of the next stage checks whether that stage is already implemented. It does not count toward the current total. Closure requires a separate coordinator decision.

### What the tests changed

1. [Shared counter](toy-03/checks/tune/decision.json). A separate actor never beat a single lock on p99 latency in paired trials. The team kept the simpler counter.
2. [Clicks during page load](toy-03/checks/tune/stage2-measure/PROTOCOL.md). A click can proceed before the first read finishes. A late, stale response can no longer overwrite the new value. With artificial delay in Chromium, the change was faster in 8/8 scenarios. The [478 ms median improvement](toy-03/checks/tune/stage2-measure/decision.json) applies to that delay setting.
3. [Concurrent requests](toy-03/checks/tune/stage3-measure/backlog/decision.json). The server backlog rose from 5 to 128. `reserved_integrated_results.json` covers intermediate revision `5f29d70` with a backlog of 256. The [ec819b2 measurement](toy-03/checks/tune/stage3-measure/integrated/e2e_results.json) confirms the final setting of 128.
4. [Variable increments](toy-03/checks/tune/stage4-measure/decision.json). Releasing the lock between reading and writing lost concurrent updates. The selected implementation adds and returns the result under one lock.

### Changes since the rehearsal

This run started with a [v3 command](toy-03/factory). The team corrected recipient mentions after stage 1. Stage 2 took 2.65 seconds from independent acceptance to closure. [Version 3.1](../factory/FACTORY.md) also extended the watch window from 600 to 900 seconds, verified identities against the room and used Git blob IDs for unchanged components. This rehearsal covered only part of v3.1.

## Reading the evidence

Paths under `/home/lab/` in `checks/` refer to the original guest. The archive excludes raw logs, SQLite data, duplicate worktrees, session files and screen recordings. The [verifier](../verify.py) checks internal consistency. It cannot independently authenticate room messages or signatures.
