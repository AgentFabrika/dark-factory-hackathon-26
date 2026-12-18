# Factory5 in BAND · development rehearsal · 18 December

[Opening room events](cachet-start.json) · [First isolated smoke receipt](cachet-smoke.json) · [Earlier local experiments](../README.md)

The opening snapshot ends after the first build. A stage has **no verified closure** at that point. Eight typed records cover three parts of the assignment, four contracts and one build. The untyped message and the single operator dispatch are included in the count of ten messages. The export excludes message bodies, private identifiers and operator credentials.

## Who supplied what

- İrem's [kit at b255489](https://github.com/atacolak/dark-factory/tree/b2554891c739357e99b74179da14efe89a9c6388/factory5) supplied five roles, handoffs, decision rules and the two-stage Cachet task. The earlier local relay and this run are separate experiments.
- The operator adapted the launch, directory permissions and instructions for a Linux guest, selected five existing BAND seats with fresh sessions, set DeepSeek V4.1 Flash, and sent one task to the Conductor. The first problem used an empty Git repository. Only the Evaluator had access to the supplied Cachet measurement library. Smoke checks ran outside the agent workspace. No feedback was sent to the active room.
- The room split the assignment and produced its own contracts and service. The Builder posted `6c25eed` at 08:48 UTC, 16 min 19 s after dispatch. The independent smoke worker returned 4/4 on that revision. The four samples cover basic wiring. They cannot establish objective quality.
- The operator reproduced a transport failure during the first assignment. The sender passed the saved mention syntax to a CLI expecting handles. Despite rejected sends, the team delivered all four contracts. The [separate transport change](https://github.com/atacolak/dark-factory/commit/fe0af28ae276d4d7248dfb675ffe1ec7aae6b416) resolves the handle and checks the entire message before confirming delivery. The duplicate-header case was a regression test. No duplicate delivery was established here. The patch passed 112 portable tests and was kept out of this active run.

## Progress and selection

The queue checks [paired decisions](../../../../infra/vm/promotion.py) on the latest build, a matching isolated receipt, unchanged trees, one dispatch, zero attention events and reciprocal mentions. A budget close with an unapproved product cannot qualify. Once both Cachet stages qualify and all five seats are dormant, a fresh Exposure room can start from an empty repository. It receives the transport correction and operator guidance on cold startup, timeouts, shared capacity and [populated UI checks](../../overnight-2026-12-18/Dashboard.md). This changes several conditions. It cannot isolate the effect of one prompt or organizational choice.

Four confirmed Exposure stages qualify for the same [12-input development panel](../../overnight-2026-12-18/README.md) as 3.5. An incomplete panel cannot produce a winning total. Inspect the workload deltas even when the sum improves. The raw loss sum is a diagnostic. The organizer normalizes by the starting policy and weights the stages 1, 2, 3 and 4. A final recommendation also needs fresh workloads, visual review, an audit of team contributions and a clean package check. This queue never submits an entry.

## First latency rejection

The [09:27 UTC room snapshot](cachet-first-latency.json) contains a late decision on an earlier revision. The Evaluator rejected `6c25eed` at 09:26 UTC after reporting 251.4 ms median latency, 1024.8 ms at p99 and 1264.0 ms maximum at full volume against a 1000 ms budget. The smoke receipt on this build remains 4/4. Those four checks did not establish load performance. The Evaluator reported parity with its reference across six episodes and successful restart checks. These are the Evaluator's measurements.

At this snapshot the later `c0f4288` had a Verifier acceptance. The earlier latency verdict belongs to a different revision. The stage still requires the Evaluator's decision on the latest build.

## Both Cachet stages closed

The [decision history](cachet-closures.json) pairs each build with the Evaluator's PASS, the Verifier's ACCEPT and the Conductor's CLOSE on the same revision. Both stage trees matched the closed revisions when checked against the final ledger. Each passed four isolated smoke checks.

| Stage | Revision | PASS (UTC) | ACCEPT (UTC) | CLOSE (UTC) |
| --- | --- | --- | --- | --- |
| 1 | `c0f4288` | 09:29:43 | 09:12:46 | 09:34:01 |
| 2 | `4ff765f` | 09:47:18 | 09:55:17 | 10:09:23 |

The agents closed both stages in 1 h 37 min 42 s after one operator assignment and zero attention events. The early latency rejection remains in the record. The second close completes Cachet. Exposure requires all five seats to become dormant before dispatch. These checks give no Exposure score.

## Exposure started

After both Cachet closures and an idle check on all five seats, the operator sent one task to the new team at 10:33:06 UTC. The [opening events](exposure-start.json) confirm delivery. The Conductor assigned stage 1 work and the Evaluator, Optimizer and Builder returned contracts on `e08d72f`. That revision opens the ledger. The first six events contain no BUILD, independent test result or stage closure. No follow-up intervention was recorded.

## Exposure stage 1 · two rejections

The [next ten decisions and check counts](exposure-stage-1-rejections.json) continue the opening trace through 11:27:41 UTC on 18 December. The operator verified the isolated receipts for both builds. The agents issued both verdicts independently of those checks. The room still had one operator assignment and zero attention events.

| Builder revision | Isolated checks passed | Evaluator p99 at 50 concurrent requests | Evaluator | Verifier |
| --- | ---: | ---: | --- | --- |
| `cecd212` · reference | 8 | 1,729.1 ms | FAIL | REJECT |
| `7cf7995` · optimized | 8 | 8,051.6 ms | FAIL | REJECT |

Both builds exceeded the 1,000 ms request limit. The Evaluator reported 431 ms for a single sequential plan on the second build. The p99 values come from the Evaluator's load runs. The Verifier independently found concurrent requests over the limit. The operator did not rerun those workloads.

The Conductor requested a fix. The Optimizer changed selection under limited capacity in `7cd22eb` and reported BLOCKED. That change had no BUILD or latency verdict at this checkpoint. The second build holds the shared write lock during planning, so writes can queue. The time spent waiting for the lock has not been measured. The next build needs fresh concurrent measurements and matching approvals before stage 1 can close.

## Exposure stage 1 · latency improved, acceptance still blocked

[Decisions through 12:32:54 UTC](exposure-stage-1-ship-best.json) cover the last repair and stage 2 handoff. The Builder moved plan computation outside the shared write lock in `a4e9b80`. The Verifier accepted 18/18 checks. At 50 concurrent requests the Evaluator reported overall p99 down from 8,051.6 to 1,154.5 ms, still above 1,000 ms in three runs. Plan requests alone took 1,111.5 ms at the median and 1,192.8 ms at p99. One dispatcher waits for each computation before taking the next. Its contribution to latency is unmeasured.

After two repair rounds the Conductor issued CLOSE under SHIP_BEST despite the Evaluator's FAIL. Stage 2 started from an identical tree in `060cb9a` and received assignments. No stage 2 BUILD had arrived at this checkpoint.

The operator verified eight isolated checks and withheld stage 1 acceptance because the matching PASS was missing. The 12-scenario comparison requires all four verified stages. No further human messages or overrides occurred.

## Exposure stage 2 · first build rejected

[Six decisions through 13:27:27 UTC on 18 December](exposure-stage-2-first-build.json) cover the Optimizer's policy handoff and the Builder's integrated service and dashboard at `6048ce7`. The operator verified 20 isolated passes, eight from stage 1 and twelve from stage 2. Two independent checks blocked acceptance.

- The Evaluator measured 243–365 ms for a single plan. In a burst of 21 concurrent plan requests, 16 exceeded one second. Median latency reached 3,926.6 ms and p99 reached 7,612.8 ms. The service can re-enter planning under the write lock after 800 ms while the original worker is still running. The time attributable to this fallback is unknown.
- The Verifier rejected the launch instructions. The operator confirmed that the stage 2 guide was identical to the stage 1 guide. Both the Docker build and the local startup instructions target stage 1.

The Conductor requested the first repair. A new build needs both verdicts on the same revision. The operator left the room untouched and did not run the separate UI check on this rejected build.

## Exposure stage 2 · repaired guide, latency still over budget

[Repair decisions and checks through 14:31:39 UTC on 18 December](exposure-stage-2-ship-best.json). The Builder corrected the stage 2 launch guide. The Verifier accepted both `618a923` and `40db6c0`. The operator validated 20 isolated passes on each revision. The Evaluator reported FAIL on both. The audit parser missed both failure headers, so the results are listed separately. Neither build earned a PASS.

On `40db6c0`, the Evaluator recorded p99 of 1,335.9 and 1,313.0 ms across two bursts of 21 concurrent plan requests, down from 7,612.8 ms on `6048ce7`. Mixed traffic reached 7,833.7 and 5,497.1 ms. Both workloads exceeded the 1,000 ms limit. The service waits for earlier plans before committing and can repeat computation after a state change. Their timing contributions remain unknown.

At 14:27:39 UTC the Conductor used SHIP_BEST. Stage 3 started from an identical copy of stage 2 and received contracts on `fffe5bd`. No stage 3 BUILD was recorded at this checkpoint. Neither stage 1 nor 2 has a verified closure. The separate UI check and twelve-case comparison remain gated. No further operator intervention occurred.

## Exposure stage 3 · first builds and launch guide repair

[Eight events through 15:20:33 UTC on 18 December](exposure-stage-3-first-builds.json). The operator validated 26/26 isolated checks on the first build `9f817a4`. The Optimizer then changed the policy and tests and reported BLOCKED twice on `890ff86`. The Builder submitted that revision. No separate isolated receipt was found for it.

The Verifier rejected `890ff86` because the inherited guide still launched stage 2. The Builder changed only the guide in `1ffb2e6`. The Verifier accepted the correction and the operator validated 26/26 isolated checks on the new revision. This repeated the stale stage 2 handoff problem. A pre-build check of both documented launch targets against the current stage would catch it.

No Evaluator verdict or stage 3 CLOSE had been recorded. Latency remains unverified. Stages 1 and 2 still lack verified closures, so the separate UI check and comparison remain pending. The operator made no changes to the team or product.

## Exposure stage 3 · time limit reached without an Evaluator verdict

[Decisions through 16:31:38 UTC on 18 December](exposure-stage-3-ship-best.json). The Conductor flagged a blocker at 15:37 and closed with SHIP_BEST at 16:28:30 when the two-hour budget expired. The Verifier accepted `1ffb2e6` and all 26 isolated checks passed. The ledger records no Evaluator verdict on that revision by closure. Latency remains unknown. The operator found no verified close for stages 1–3. The separate UI check and comparison remain gated.

Stage 4 started with an identical copy of stage 3 in `516d397`. The inherited guide still targeted stage 3 at copy time. Both Builder and Optimizer posted contracts on `7650081`. No stage 4 BUILD was recorded at this checkpoint. The operator checked the receipts and tree hashes without intervening.

## Exposure stage 4 · observation interrupted

On 18 December at 17:31 UTC the operator could not reach the guest, even with a 30-second connection timeout. The guest kernel had reported ten tasks blocked for over 122 seconds. This does not establish why they blocked or whether the team stopped. No new build, verdict or closure could be verified beyond the contracts on `7650081`. The operator preserved the dispatch markers and left the room and processes untouched.
