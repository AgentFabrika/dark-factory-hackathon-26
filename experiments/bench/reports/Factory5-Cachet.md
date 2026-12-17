# Factory5 on Cachet

**The five-role workflow completed both stages in a local Linux rehearsal.** The stage 1 service reduced fetch cost by 7.55%. Stage 2 matched the reference after adding expiry, pinned objects and a mobile dashboard.

## Task and results

Each cached object takes space and has a cost to fetch. At the end of each time step, the service chooses which objects to keep within a fixed capacity. Requests for missing objects incur a fetch cost. A separate runner measured both policies on the same requests across six 200-step episodes per stage, two per demand profile. Lower cost is better.

| Stage | Reference cost | Service cost | Cost reduction |
| --- | ---: | ---: | ---: |
| 1 · Cache admission | 2,305,782 | 2,131,600 | **7.55%** |
| 2 · Expiry, pinning and dashboard | 2,217,150 | 2,217,150 | **0.00%** |

In stage 1, cost fell by 8.86% under bursty demand, 6.02% under steady demand and 7.86% when popularity shifted over time.

## What the workflow verified

The Conductor coordinated the Builder and Optimizer. The Verifier checked correctness and the Evaluator assessed performance separately. Both approved the same revision before the Conductor closed each stage.

- Both stages passed four smoke checks each. Acknowledged requests survived a process kill before the service made its cache admission decision.
- Stage 2 also passed checks for object expiry, insufficient capacity for pinned objects and dashboard reload in a 360 × 640 Chromium viewport.
- A separate stage 1 load test used 2,000 objects and 10,000 object requests per step for 500 steps. The slowest operation took 715 ms, within the one-second limit. Admission latency grew from 6.7 ms to 607 ms as the implementation rebuilt request history at each step.

## A stronger comparison for stage 2

A separate experiment kept the stage 1 selection policy, first reserving capacity for pinned objects and excluding expired objects. This reduced cost by **7.11%** on the original six episodes and **8.16%** on nine additional episodes, from 3,347,458 to 3,074,364 on the additional set.

The five-role workflow delivered the 0.00% result in the table. The later experiment shows why a stage transition should compare the new policy with both the reference and the previous winner adapted to the new constraints.

## Limits

The rehearsal reused the Factory5 role instructions, handoff rules, specifications and simulator. A local Linux relay handled communication, packaging and isolated checks. All five roles used DeepSeek V4.1 Flash. The original configuration assigns Pro to the Conductor and Verifier.

Two timeouts required one intervention to shorten the generation instruction and resume from the stage 1 contracts. Native BAND wake-ups, macOS isolation, the original model mix and fully unattended operation remain unverified. Cachet measures cache management and provides no Exposure competition score.
