# Exposure 3.11 · offline development run

[Opening](opening.json) · [Latest](latest.json) · [Controller](../../../infra/vm/offline311/README.md) · [3.5 intervention audit](resume-35.md) · [Superseded 3.10](../offline-310-2026-12-19/progress.md)

**Stage 1 open.** The first integrated BUILD `e353c2b` passed 8/8 isolated checks. Tune returned REPAIR on that same revision at 15:33:05 UTC on 18 December. Proof accepted the build, but Flow requested repair. The stage still needs MEASURE.

## Delivery and integration

- Core's first response hit the output limit at 14:47:59 UTC. The relay recorded a failed delivery despite exit code zero and resumed in the same workspace 15 seconds later. Tune delivered at 14:48:37. Core completed the continuation at 15:12:05 without a manual prompt.
- The relay committed 14 Core files in `cbfe17f` and one Tune file in `e2a0d45`. Core changed two files during integration. The first BUILD arrived at 15:20:18, 39 min 45 s after opening.
- The isolated runner completed all eight checks on that build with no skips or errors. Tune's decision blocks closure. The recorded counters do not establish why Tune requested repair. No comparable replay metrics are available yet. Proof returned ACCEPT at 15:51:29 UTC. Flow requested REPAIR at 15:51:45 because the same revision still lacked MEASURE.
- The relay opened the first repair round for Core and Tune together at 15:51:45 UTC. Neither had delivered a replacement at the time of this check. There is no CLOSE or frozen revision.

This demonstrates automatic recovery from a truncated delivery. Product improvement, latency, UI quality and quarter loss remain unproven.

## Opening

- **Operator.** Confirmed the empty starter `60c55c4`, checked isolation for all four roles and sealed both comparison panels before opening the stage. The twelve reference quarters passed the completeness check. The new run inherited the original cutoff of 05:41:38 UTC on 19 December. No old service, planner or agent workspace was supplied.
- **Agents.** Work began at 14:40:33 UTC on 18 December. Proof delivered one syntax-checked probe in 37.34 seconds. Flow delivered the shared interface in 43.93 seconds. Both completed without retry. The relay released Core and Tune together at 14:41:17 UTC. No manual follow-up was sent.
- **Interpretation.** The missing precheck that blocked 3.10 is resolved for this stage. The probe receipt established file delivery only. This trial does not establish memory-failure recovery on BAND or a competition score.

## Stage 1 · observation interrupted

On 18 December at 17:32 UTC the operator could not retrieve a fresh snapshot. The guest connection timed out before the check could run. The guest kernel had reported ten tasks blocked for over 122 seconds. The cause and the state of the repair round are unknown. The last archived snapshot remains unchanged. No replacement build, measurement or freeze is inferred from this outage. The operator made no changes to the run.
