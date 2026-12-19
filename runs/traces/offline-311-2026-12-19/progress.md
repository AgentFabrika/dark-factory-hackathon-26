# Exposure 3.11 · offline development run

[Opening](opening.json) · [Latest](latest.json) · [Controller](../../../infra/vm/offline311/README.md) · [3.5 intervention audit](resume-35.md) · [Superseded 3.10](../offline-310-2026-12-19/progress.md)

**Stage 1 incomplete.** The recovered ledger ends at BUILD `df9f20c`. Tune's measurement has no confirmed result. No revision has MEASURE, CLOSE or a freeze. No quarters were scored. The UI and both comparison panels remain unevaluated.

## Recovered decisions · 18 December UTC

- **First repair.** Core and Tune delivered changes to seven files and one file respectively. Core integrated `7b6941e` at 16:20:13. It passed 8/8 isolated checks. Tune requested REPAIR. Proof changed from ACCEPT on `e353c2b` to REJECT at 16:34:23. Flow requested REPAIR at 16:34:48. The counters do not explain the rejection.
- **Measurement limits.** The relay recorded 240 probe calls on `7b6941e`, zero wrong, zero over limit and a 1,610.224 ms peak. The previous revision lacked matching probe counters. This one sample cannot establish improvement or a latency regression. The relay still lacked MEASURE.
- **Second repair.** Core and Tune again delivered seven files and one file. The diff from `7b6941e` covers eight files (+507/−223 lines). Core recorded BUILD `df9f20c` at 17:05:11. Tune started measurement that second. No subsequent isolated result, Tune decision, Proof verdict or Flow decision was recovered for this build.

## Machine recovery · 19 December UTC

The operator preserved a disk copy and restarted the unresponsive VM at 05:39:06 with its existing configuration. SSH returned at 05:39:15. No controller process was present after boot. No agent task was sent, no controller was relaunched and the deadline was unchanged. The last pre-stall sample at 17:00:12 UTC on 18 December showed 88 KiB of 4 GiB swap free with about 2.55 GiB of available RAM. The same sample showed 0.00% memory stalls over 60 seconds. Swap occupancy alone cannot establish the cause. The restart may have lost work held only in memory.

## Delivery and integration

- Core's first response hit the output limit at 14:47:59 UTC. The relay recorded a failed delivery despite exit code zero and resumed in the same workspace 15 seconds later. Tune delivered at 14:48:37. Core completed the continuation at 15:12:05 without a manual prompt.
- The relay committed 14 Core files in `cbfe17f` and one Tune file in `e2a0d45`. Core changed two files during integration. The first BUILD arrived at 15:20:18, 39 min 45 s after opening.
- The isolated runner completed all eight checks on that build with no skips or errors. Tune's decision blocked closure on that build. The recorded counters do not establish why Tune requested repair. No comparable replay metrics are available yet. Proof returned ACCEPT at 15:51:29 UTC. Flow requested REPAIR at 15:51:45 because the same revision still lacked MEASURE.
- The relay opened the first repair round for Core and Tune together at 15:51:45 UTC. Both deliveries were pending at that first check.

This demonstrates automatic recovery from a truncated delivery. Product improvement, latency, UI quality and quarter loss remain unproven.

## Opening

- **Operator.** Confirmed the empty starter `60c55c4`, checked isolation for all four roles and sealed both comparison panels before opening the stage. The twelve reference quarters passed the completeness check. The new run inherited the original cutoff of 05:41:38 UTC on 19 December. No old service, planner or agent workspace was supplied.
- **Agents.** Work began at 14:40:33 UTC on 18 December. Proof delivered one syntax-checked probe in 37.34 seconds. Flow delivered the shared interface in 43.93 seconds. Both completed without retry. The relay released Core and Tune together at 14:41:17 UTC. No manual follow-up was sent.
- **Interpretation.** The missing precheck that blocked 3.10 is resolved for this stage. The probe receipt established file delivery only. This trial does not establish memory-failure recovery on BAND or a competition score.

## Earlier observation gap · 18 December UTC

On 18 December at 17:32 UTC the operator could not retrieve a fresh snapshot. The guest connection timed out before the check could run. The guest kernel had reported ten tasks blocked for over 122 seconds. The repair round could not be observed at that time. The operator preserved the previous snapshot until access returned.
