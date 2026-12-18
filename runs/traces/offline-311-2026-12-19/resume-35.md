# What the extra 3.5 intervention changed

**The intervention resumed work on stage 3. The planner already grouped compatible upgrades.** The archived team was assisted. The assistance supplied no scoring rule, patch, test answer or approval.

## Evidence from 16 December 2026

Times are UTC. Sources include the [published event sequence](../dev35/README.md), the original product history, completed tool counters, the service journal and a hash check of the single recovery event. Private identifiers and message bodies are omitted.

| Time | Observation |
| --- | --- |
| 08:36:58 | Initial dispatch to four roles. |
| 09:39:35 | Stage 2 planner `a2adde4` already grouped upgrades sharing capacity and summed positive benefits before ranking groups. |
| 10:37:30 | Stage 3 planner `6011511` grouped moves by resource set and ranked combined benefit per unit. It is an ancestor of the final build. |
| 10:52:06 | [Last team message before the gap](../dev35/events.jsonl#L115). The last completed tool event was at 10:52:31. |
| 10:52:40–41 | The service manager reported a process killed for lack of memory and the BAND core service failed. |
| 11:05:44–11:26:12 | The core service started, stopped again at 11:23:30 and started again at 11:26:12. No completed role tools were recorded between 10:52:31 and the intervention. |
| 11:36:45 | [Operator intervention](../dev35/events.jsonl#L116), 44 min 39 s after the preceding message. The second and last owner text matched the recovery receipt by time and digest. Its only action was to ask the four seats to resume. |
| 11:37:07–24 | All four seats completed tools again. The next team message arrived at 11:38:20. |
| 12:12:27–14:14:30 | Agent revisions `733e5c5` and `8a25031` accelerated search and scoring. The [stage 3 close](../dev35/events.jsonl#L140) followed measurement, 26 isolated passes and acceptance. |
| 17:27:49 | The original room history records the stage 4 close on `289ebe0` after the published trace snapshot. |

The local operator also changed the development audit to admit that exact recovery event while retaining the assisted classification. This change did not make the run eligible as autonomous. The evidence does not identify which workload exhausted memory or establish whether the team would eventually have resumed without help.

## Implications

The [matched comparison](../../../experiments/bench/reports/Exposure-35-36.md) favors 3.5 on all ten jointly completed quarters. It finished 12/12 against 10/12 for 3.6. The [3.6 trace](../Exposure-36.md) independently establishes four closures from one instruction. Those results measure different things. They do not show an intrinsic tradeoff between autonomy and planner quality.

3.11 tests whether a local relay can complete handoffs without another owner turn while the agents choose their own implementation. It removes the BAND dependency for this trial. Demonstrating unattended recovery on BAND itself would require a separate controlled outage test.
