# Exposure 3.9 · One build, two decisions

**The four-role workflow closed stage 4. Factory5 sent the same revision back for repair.** Both reviewers accepted the functional evidence. On six new 90-day workloads, total loss fell 2.06% against 3.5, but loss rose 0.63% on the staggered profile. The two decision rules treat this trade-off differently.

## What the experiment changed

- **3.5 supplied the service and grouping logic.** Upgrades that share scarce maintenance capacity compete as a group. The [3.6 comparison](Exposure-35-36.md) showed how ranking individual upgrades first can waste a slot.
- **3.7 supplied the deferral score.** It accounts for risk that accumulates before the next available maintenance window. The [earlier planner study](Exposure-37-38.md) already paired that score with 3.5 grouping. The 3.9 runtime files have the same content as that earlier candidate. No additional algorithmic gain is attributed to orchestration.
- **3.6 supplied the four-role decision code.** A local relay used its stage ordering, receipt validation, revision checks and closure rules. The roles coordinated through the relay outside BAND. The [previous unattended run](../../../runs/traces/Exposure-36.md) remains the evidence for a full build from an empty project.

The relay assembled archived stage 1–3 sources and the locked stage 4 combination. It excluded archived tests. Authors and reviewers had no tools or access to simulator cases, test code, seeds or per-case results. The operator ran isolated suites and separate HTTP simulations. The roles received assigned requirements and aggregate evidence. The same revision was checked under both workflows.

## Matched 90-day loss

Lower loss is better. Each set contains two standard, two staggered and two interrupted quarters. Both services completed all 18 quarters with successful audits. The original 12 baseline results came from the previous comparison. Both services ran again on six new inputs fixed before scoring.

| Set | 3.5 loss | 3.9 loss | Change | 3.9 wins |
| --- | ---: | ---: | ---: | ---: |
| Original six | 788,175,000 | 767,076,340 | −2.68% | 5/6 |
| Second six | 590,577,493 | 581,522,602 | −1.53% | 3/6 |
| Previous 12 combined | 1,378,752,493 | 1,348,598,942 | −2.19% | 8/12 |
| **Six new quarters** | **619,476,664** | **606,721,132** | **−2.06%** | **4/6** |

The first set reproduced all six previously recorded 3.7 losses exactly. Only the last row tests generalization to new inputs. The slowest observed 3.9 call was 245.4 ms across the 18 runs. No official competition score follows from these local measurements.

### Where the result reversed

| New workloads | 3.5 loss | 3.9 loss | Change | 3.9 wins |
| --- | ---: | ---: | ---: | ---: |
| Standard | 172,272,267 | 160,059,122 | −7.09% | 2/2 |
| Staggered | 213,505,494 | 214,845,107 | **+0.63%** | 0/2 |
| Interrupted | 233,698,903 | 231,816,903 | −0.81% | 2/2 |

Standard workloads account for 12,213,145 of the 12,755,532 units saved. The largest individual regression was 1.56%. With two new quarters per profile, the workload mix remains important. Staggered loss also rose 0.95% on the original set, then fell 4.96% on the second. Interrupted loss rose 0.15% on the second set.

## Same revision, different gates

| Stage | Cumulative isolated checks | Four-role relay | Factory5 review |
| --- | ---: | --- | --- |
| 1 | 8/8 | CLOSE | CLOSE |
| 2 | 20/20 | CLOSE | CLOSE |
| 3 | 26/26 | CLOSE | CLOSE |
| 4 | 32/32 | CLOSE | FIX |

For stages 1–3, a separate 90-day replay per stage matched its unchanged control. These are parity checks. For stage 4, the independent evaluator received the new panel totals by profile.

The four-role gate required matching build, measurement and independent acceptance records. The separate local performance rule required lower total loss, every request within one second and regressions no greater than 2% per profile or 5% per quarter. Both conditions passed.

Factory5 required the Verifier and Evaluator to approve the same build. The Verifier accepted. The Evaluator failed the build because its rule allowed no profile to regress. The handoff logic returned FIX. The comparison stopped there to preserve the matched build. No repair was attempted in this review.

**Scope.** This was a seeded comparison using DeepSeek V4.1 Flash for all text-only roles. The operator ran the checks and supplied the reference measurements. The local five-role adaptation used a frozen predecessor instead of a separately implemented starting policy. This measures how the teams interpreted shared evidence. It cannot establish that either team builds better services from scratch. The earlier [Cachet run](Factory5-Cachet.md) has its own two-stage specification.

## Next decision

Keep grouping and deferral as a candidate. Record the increase on staggered workloads as an open issue. A useful next trial would hold grouping, dependencies and the service fixed, vary only the deferral weight and compare fresh quarters under both decision rules. Keep failed trials in the record. The [handoff experiment](Factory5-Handoffs.md) examines a different question about event ordering.

## Separate cold start · Stage 1 transport failure

We also started a five-role build from an empty project. Both first source requests ended with a length limit. The Builder used the entire 32,000-token generation allowance before returning source. The Optimizer returned 193 output tokens and the relay saved a syntactically valid Python fragment with no `choose` function. Checking for nonempty text or parsing Python alone would have missed it.

We isolated the fragment and changed the local relay to reject incomplete generations and require the planning entry point. Two simulated retry sequences confirmed that each failure was rejected before the next complete response was accepted. The operator intervened, so this attempt cannot count as unattended. This observation predates grading of the cold build and has no bearing on the stage 4 veto above.
