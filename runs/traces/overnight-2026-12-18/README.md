# Overnight BAND rehearsals · 18 December 2026

**3.5 won every completed comparison.** The four-seat 3.7 team closed all four stages from one dispatch. Its service finished only nine of twelve subsequent 90-day simulations. The four-seat 3.8 team stopped before acceptance on stage 1. These were development runs. The [planner experiments](../../../experiments/bench/reports/Exposure-37-38.md) used an existing 3.5 service and have different results.

[Room events](room-events.csv) · [Queue transitions](queue.csv) · [All 48 panel entries](quarters.csv) · [Room counts and post-run diagnostics](diagnostics.json)

## What happened in the rooms

Times here use Melbourne time (AEDT). The records use UTC. Each room had one user message and zero attention records. The operator supplied the roles and dispatch, ran isolated checks and set up the separate measurement panel. Both sets of mandates named DeepSeek V4.1 Flash. The 3.7 instructions asked Tune to compare immediate gain with the cost of delay under shared capacity. The 3.8 instructions added a comparison for failed actions and suspended obligations. The rooms supplied implementation, measurements and review. The record cannot establish that these instructions alone caused a difference in performance.

| 3.7 stage | Closed | Builds | Rejections | Cumulative samples |
|---|---|---:|---:|---:|
| 1 | 17 Dec 23:02 | 5 | 4 | 8/8 |
| 2 | 18 Dec 00:39 | 2 | 0 | 20/20 |
| 3 | 18 Dec 01:57 | 2 | 1 | 26/26 |
| 4 | 18 Dec 04:02 | 2 | 1 | 32/32 |

The room received its task at 21:13 on 17 December. Stage 4 closed 6 h 48 min later. Proof rejected the first stage 4 build after an export from the previous stage failed to import. The team changed the engine and API tests. The final build, measurement, review and closure refer to the same revision, `467d666`. The queue recorded closure at 04:13 after the room went idle.

## What the independent panel found

The runner committed to twelve inputs before measurement. Each build faced the same three inputs per stage. Lower loss is better. The table compares sums on pairs that finished, using 3.5 as the denominator. Failures have no loss value. Stages 3 and 4 each cover three profiles, with one trial per profile. These percentages describe this panel only.

| Stage | 3.5 passed | 3.6 passed | 3.6 loss change | 3.7 passed | 3.7 loss change |
|---|---:|---:|---:|---:|---:|
| 1 | 3/3 | 3/3 | +20.95% | 3/3 | +20.95% |
| 2 | 3/3 | 3/3 | +25.96% | 3/3 | +16.52% |
| 3 | 3/3 | 3/3 | +187.90% | 2/3 | +201.47% |
| 4 | 3/3 | 3/3 | +143.34% | 1/3 | +197.65% |

The panel contains 33 completions, three simulator errors and twelve unrun entries for 3.8. For a direct check, group the CSV by index. Across the 12 completed pairs 3.6 lost 1,486,238,398 versus 651,161,569. Across the nine completed pairs 3.7 lost 896,856,246 versus 398,645,289. The two comparisons have different denominators. A sum across stages does not give a competition score.

The original runner retained only the exception class on errors. A post-run replay of the same immutable revisions on inputs 6, 9 and 10 hit the one-second POST timeout in all three cases. The counts of completed calls matched the originals (3,108, 4,632 and 4,417, respectively). This identifies the reproduced failure mode. The original records alone cannot identify an endpoint. The client updates its recorded peak only after a response, so a peak below one second can coexist with a timeout. A replay never replaces a measured row.

## Why 3.8 stopped

1. The queue dispatched at 04:13. Core posted `687a839` at 05:03 and Tune measured it at 05:07. Proof waited for a receipt, reported the blockage and withheld acceptance.
2. The frozen service returned HTTP 200 with `{"ok":true}` on `/health`. A separate isolated probe of the unchanged revision reproduced this. The stage 1 brief specifies HTTP 200. The harness also requires `status` to equal `ok`. It timed out before running the checks.
3. The evaluator treated a matching revision with a null claimed stage and state `error` as a report mismatch. It retried the unchanged job without delivering a failure. The 319 recorded startup errors between 05:10 and 19:10 all belong to the same revision. They represent one failed build.
4. At 06:31 Flow put a mention before its stop message. The queue looks for a stop marker at the beginning of the message. It classified the room as stalled at 08:47 after two hours of silence. The evaluator continued independently. At 19:10 the operator moved the stale request out of the queue, preserving every result and the original outcome.

## Next experiment

Before testing another planner, have the team check that a fresh service starts through the actual runner. Inject one startup failure in a rehearsal. Require the evaluator to return a terminal failure for the correct build, the reviewer to receive it, and the queue to stop retrying the same build. Repeat with a different task. Keep the original four roles and measure recovery time, manual interventions and successful deliveries. This tests a transferable behavior before changing the organization.

The CSV files contain selected role events and measurement fields. The diagnostic file includes the input commitment, with the actual inputs kept outside the rooms. These records support checking the arithmetic and chronology. They omit personal messages, room identifiers, test fixtures and private paths.

[Follow-up with two container replays and two simulated quarters](Recovery.md)

[Dashboard behavior across three builds and four widths](Dashboard.md)
