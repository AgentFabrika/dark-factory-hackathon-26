# Exposure 3.5 and 3.6 over 90 days

**Keep 3.5 as the performance reference.** It had lower loss in all 10 quarters that both services completed within the limits. The [3.6 rehearsal](../../../runs/traces/Exposure-36.md) demonstrated that the team could close every stage after one dispatch. The resulting service still needs work on planning quality and latency.

## Matched results

Each row reports completion across all attempts. Loss totals use only the quarters that **both** services completed and passed. Lower loss is better. A timeout earns no loss value and stays in the completion count as a failure.

| Set | 3.5 passed | 3.6 passed | 3.5 paired loss | 3.6 paired loss | Change in loss |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 6/6 | 4/6 | 436,954,668 | 837,662,508 | +91.70% |
| Fresh | 6/6 | 6/6 | 590,577,493 | 1,375,516,697 | +132.91% |
| Combined | 12/12 | 10/12 | 1,027,532,161 | 2,213,179,205 | +115.39% |

The first six inputs match the [earlier planner comparison](Exposure-37-38.md). The 3.5 reference completed all six with 788,175,000 total loss. Two 3.6 attempts timed out, so only the matched subset appears in the first row. The second set used six newly generated inputs fixed before scoring, with both builds run again. Each set had two standard, two staggered and two interrupted quarters.

| Workload | Completed pairs | 3.5 paired loss | 3.6 paired loss | Change in loss |
| --- | ---: | ---: | ---: | ---: |
| Standard | 4/4 | 405,158,454 | 662,655,612 | +63.55% |
| Staggered | 3/4 | 264,400,743 | 671,345,073 | +153.91% |
| Interrupted | 3/4 | 357,972,964 | 879,178,520 | +145.60% |

## Deadline failures

The original set had two one-second timeouts on 3.6. One affected a plan request and one affected an exposure read. The two requests occurred in different workloads. Both builds completed every fresh quarter within the limits. Across successful runs, the longest observed request took 342.2 ms on 3.5 and 999.1 ms on 3.6.

A separate diagnostic increased the client timeout to ten seconds for the two failed original inputs. Both replays finished and passed the simulator audit. Their slowest calls took 933 ms and 743 ms, so the original timeouts did not recur. Using those replays to complete the original set gives an illustrative 3.6 loss of 1,618,605,944, or 2.05 times the 3.5 total. This estimate is excluded from the scored results.

## Where the planners differ

In a separate one-slot HTTP probe, a single deployment could remove 90 units of current risk. Three other deployments could each remove 60 through the same package upgrade, sharing a slot. The 3.5 plan selected all three for 180 units. The 3.6 plan selected the single deployment for 90. With two slots, both chose all four.

The 3.5 planner groups compatible moves by their required slots and ranks the groups by combined benefit per slot. The 3.6 planner ranks individual moves first. It can reuse a slot after selecting a target, but that ordering can overlook the value of a group.

A separate replay counted proposed upgrades in one standard quarter. Each build reproduced its original loss over 90 daily plans.

| Version | Proposed upgrades | Slots used | Slots shared by multiple upgrades | Upgrades per slot | Loss |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3.5 | 6,554 | 1,293 | 534 | 5.07 | 120,629,395 |
| 3.6 | 4,805 | 1,293 | 444 | 3.72 | 188,706,766 |

The counts measure recommendations. Actual execution can fail. This example identifies a decision that differs between the builds. It does not isolate how much of the total loss gap came from grouping. A controlled follow-up would change only the grouping step and repeat the evaluation on fresh inputs.

## Scope

The comparison used the frozen stage 4 services, separate HTTP judges and the public Exposure simulator. Services ran in isolated containers with a 1.5 CPU quota and 1 GiB of memory each. Input and service digests were checked against the measurement records. The two builds differ in several implementation choices. The six fresh pairs provide a small replication. These local results have no official ranking value.
