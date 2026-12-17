# Factory5 built Exposure with operator assistance

The empty-project run reached stage 4 with all 32 cumulative checks passing. The original builder stalled before producing a service. An assistant outside the five roles split the work, wrote service code, repaired the planner and ran the checks. The result shows what this assisted team delivered. It leaves unattended completion unproven.

[Builds and failures](../../../runs/traces/factory5/cold-start/) · [Role ledger](../../../runs/traces/factory5/cold-start/ledger.json) · [Final code](../../../runs/traces/factory5/cold-start/stage-4/source/) · [Final measurements](../../../runs/traces/factory5/cold-start/stage-4/ee72b84c.json)

## Stage 4 under three workloads

Each row covers one 90-day workload. The candidate, external reference and reference switch ran over HTTP in separate containers. Lower loss is better. The two references agreed on total loss in each row. The final column divides the decrease by the external reference loss.

| Workload | Candidate | Both references | Reduction |
|---|---:|---:|---:|
| Standard | 219,066,780 | 262,370,048 | 16.50% |
| Interrupted | 214,117,609 | 291,021,663 | 26.43% |
| Staggered | 344,812,590 | 429,716,041 | 19.76% |
| Total | 777,996,979 | 983,107,752 | 20.86% |

The longest measured candidate request across the three quarters took 538.7 ms. A separate dense plan took 389.6 ms under two CPUs and 3 GiB. All nine simulations passed their audits. One workload per profile provides no estimate of run-to-run variability.

## Which decisions came from whom?

| Source | Supplied or decided | Record |
|---|---|---|
| Project owner | Requested a fresh run, continuation to stage 4 and publication of failures and interventions. | [Experiment scope](../../../runs/traces/factory5/cold-start/) |
| Problem specification and factory kit | Defined the API, scoring, starting policy and decision rules. The project already specified shared slots and how snapshots should work. | [Kit at the tested revision](https://github.com/atacolak/dark-factory/tree/50305e7b32c1c85d09b56c505896b66611114fdd/factory5) |
| Coordinating assistant | Chose the text relay and implementation boundaries. Integrated HTTP, persistence, version checks, dependency resolution, historical queries, backfills and risk handling. Supplied the first external reference and replaced the first stage 3 ranking. | [Work split and original outputs](../../../runs/traces/factory5/cold-start/stage-1/turns.json) · [Repair](../../../runs/traces/factory5/cold-start/stage-3/9724c9f9.json) |
| Builder | Delivered API fragments, dashboard, version keys, root traversal and the knowledge cutoff function under those instructions. | [Dashboard](../../../runs/traces/factory5/cold-start/stage-2/model/dashboard.py.txt) · [Roots](../../../runs/traces/factory5/cold-start/stage-3/model/via.py.txt) · [Cutoff](../../../runs/traces/factory5/cold-start/stage-4/model/cutoff.py.txt) |
| Optimizer | Aggregated risk across intervals in stage 1 and ranked groups by shared benefit in stage 2. Its first stage 3 heuristic counted unrelated versions. In stage 4 it chose to reuse the operator's repaired planner. | [Stage 1](../../../runs/traces/factory5/cold-start/stage-1/source/planner.py) · [Stage 2](../../../runs/traces/factory5/cold-start/stage-2/model/policy.py.txt) · [Rejected ranking](../../../runs/traces/factory5/cold-start/stage-3/model/policy.py.txt) · [Reuse decision](../../../runs/traces/factory5/cold-start/stage-4/turns.json) |
| Verifier and evaluator | The verifier caught an omitted path check despite 8/8 passing. The evaluator failed the first stage 3 submission despite 26/26 passing. Both approved the final revision from the supplied evidence. | [First rejection](../../../runs/traces/factory5/cold-start/stage-1/8305ffd6.json) · [Timeouts](../../../runs/traces/factory5/cold-start/stage-3/2c651b53.json) · [Final votes](../../../runs/traces/factory5/cold-start/ledger.json) |

## What can be compared

The local relay used DeepSeek V4.1 Flash. It provided public requirements to the authors and ran checks outside their sessions. The reviewers received selected evidence. The five roles did not operate independent native BAND workspaces. The external planner and switch use the same operator-supplied eligibility and dependency selector, so a shared defect could survive their comparison.

The [earlier 3.9 review](Exposure-39.md) began with a prebuilt service, different inputs and a 3.5 baseline. Its stage 4 repair request still stands. Comparing those totals with this experiment would mix baselines and workloads.

Run `python3 -B verify.py` at the repository root to verify archived sources, approvals, panel coverage, losses and transfers. Replaying the private workloads requires the original runner and inputs.
