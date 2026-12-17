# Exposure planner comparison

**Planner 3.7 reduced total loss by 2.68% against 3.5 and won five of six held-out quarters.** Adding execution history and a bonus for expiring risk acceptance in 3.8 gave back some of that gain. Keep 3.7 as the candidate for a fresh evaluation.

## What changed

All planners used the same stage 4 service from 3.5, including the logic for dependencies and maintenance slots. Two DeepSeek V4.1 Flash teams worked in parallel on the scoring rules. The authors had no tool access and could not see simulator cases or results.

- **3.7** estimates the risk that accumulates if an update waits until the next eligible maintenance window. A lower-severity update can take priority when its next window is much further away.
- **3.8** lowers an update's priority when a later scan still shows a version below a previously planned target. It also gives an eligible update extra weight if an accepted risk will become active again before the next opportunity.
- **3.8 revision** increases the penalty for missed updates on active risks and applies the full bonus for expiring risk acceptance.

## Paired 90-day simulations

The public stage 4 simulator supplied three development quarters and six held-out quarters. The latter covered two standard, two staggered and two interrupted workloads. Each planner faced the same inputs. A separate runner measured the services over HTTP in isolated containers. Lower total loss is better.

| Planner | Development loss | Held-out loss | Change vs 3.5 on held-out quarters |
| --- | ---: | ---: | ---: |
| Current-day risk only | 310,052,535 | 784,788,619 | −0.43% |
| 3.5 reference | 309,176,597 | 788,175,000 | — |
| **3.7** | **298,837,945** | **767,076,340** | **−2.68%** |
| 3.8 | 302,134,900 | 772,474,988 | −1.99% |
| 3.8 revision | 302,586,050 | 775,821,953 | −1.57% |

For 3.7, loss rose 0.95% across the staggered workloads. Its largest increase on any one quarter was 2.85%. The overall improvement therefore depends on the workload mix.

## Independent evaluation

A separate DeepSeek evaluator received anonymized aggregate comparisons and a rule fixed before scoring. The evaluator saw neither version labels nor individual cases. Each candidate had to complete all six audited quarters, keep every request within one second and reduce total loss. The rule allowed at most a 2% loss increase per workload profile and 5% per quarter.

| Candidate | Compared with | Quarters won | Loss change | Decision |
| --- | --- | ---: | ---: | --- |
| 3.7 | 3.5 | 5/6 | −2.68% | Pass |
| 3.8 | 3.5 | 4/6 | −1.99% | Pass |
| 3.8 | 3.7 | 1/6 | +0.70% | Hold |
| 3.7 | Current-day risk only | 5/6 | −2.26% | Pass |
| 3.5 | Current-day risk only | 1/6 | +0.43% | Hold |
| 3.8 revision | 3.7 | 1/6 | +1.14% | Hold |

The evaluator agreed with the automated calculation on the five initial comparisons and the follow-up revision. Comparing 3.8 only with 3.5 would have missed the regression against 3.7. Agreement on this small sample establishes that the evaluator applied the rule consistently. Its effect on development quality remains an open question.

## Why 3.8 lost ground

Removing one signal at a time on the three development quarters isolated the main source of the difference.

| Policy | Development loss | Change vs 3.7 |
| --- | ---: | ---: |
| 3.7 | 298,837,945 | — |
| 3.8 with both signals | 302,134,900 | +1.10% |
| Without the missed-update penalty | 298,775,141 | −0.02% |
| Without the risk resumption bonus | 302,134,900 | +1.10% |

The penalty explains most of the measured regression on these three workloads. A scan below the planned target leaves the cause uncertain. The upgrade may have failed, or there may be insufficient evidence that anyone attempted it. The next experiment should distinguish those outcomes and use fresh held-out quarters.

## Scope

The 3.7 interval calculation passed 1,398 arithmetic and calendar checks. Both 3.8 versions passed 2,269 local functional checks each. Those checks did not predict which policy would minimize loss.

Across controls, candidates and diagnostic runs, 51 audited simulations completed with 595,539 HTTP calls. The slowest observed call took 342.2 ms. These runs reused nine distinct inputs. This local study compares planning rules on a shared implementation. It cannot establish an official competition score or rank complete agent workflows.
