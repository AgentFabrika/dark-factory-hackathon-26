# Exposure 3.9 · What caused the different decisions?

The operator gave two groups of reviewers the **same prebuilt service** and different instructions. One group closed stage 4 after verifying the integration evidence. The other requested a repair because loss rose on both staggered workloads. No role authored a new planner in this comparison.

[Decisions by stage](../../../runs/traces/factory5/exposure/decisions.json) · [Runner log](../../../runs/traces/factory5/exposure/relay.log) · [Fresh project, tracked separately](../../../runs/traces/factory5/cold-start/)

## Where the code came from

| Source | What it supplied |
|---|---|
| 3.5 | The existing HTTP service, dependencies and grouping upgrades by shared maintenance slots. |
| Earlier 3.7 planner experiment | The [operator brief](../../../runs/traces/factory5/exposure/planner-brief.txt) explicitly requested a deferral calculation, including the next maintenance window and the due-day transition. The model proposed the arithmetic. One review caught an off-by-one error, the author repaired it and a second review disputed the repair. The integrating reviewer accepted the repaired interval after the operator clarified the comparison. [Read the six turns](../../../runs/traces/factory5/exposure/planner-origin.json). |
| 3.6 | The four-role receipt and closure logic. The relay assembled earlier sources, ran the checks and supplied aggregate measurements. |
| 3.9 | A new review of the assembled service. [All six runtime file hashes](../../../runs/traces/factory5/exposure/identical-runtime-hashes.json) match the earlier 3.7 candidate. The measured gain below is relative to 3.5. |

## Six paired 90-day workloads

The operator ran each arm on the same six inputs in separate containers. A second run reproduced **all 12 losses**. Each completed 90 days and passed its simulator audit. The [individual records](../../../runs/traces/factory5/exposure/paired-replay.csv) include timings, call counts and input and code digests.

| Workload | 3.5 loss | 3.9 loss | Change | 3.9 wins |
|---|---:|---:|---:|---:|
| Standard | 172,272,267 | 160,059,122 | −7.09% | 2/2 |
| Staggered | 213,505,494 | 214,845,107 | +0.63% | 0/2 |
| Interrupted | 233,698,903 | 231,816,903 | −0.81% | 2/2 |
| Total | 619,476,664 | 606,721,132 | −2.06% | 4/6 |

Standard workloads accounted for 12,213,145 of the 12,755,532 units saved. The two staggered losses increased by 1,251,712 and 87,901. With only two samples per profile, the conclusion depends heavily on the mix. Repeating the same inputs does not increase the sample size.

## Why the votes diverged

Stages [1](../../../runs/traces/factory5/exposure/parity-stage-1.json), [2](../../../runs/traces/factory5/exposure/parity-stage-2.json) and [3](../../../runs/traces/factory5/exposure/parity-stage-3.json) each compared one service against a copy of itself. Equal loss checked repeatability. Stage 4 used the 3.5 baseline. The [32 isolated checks](../../../runs/traces/factory5/exposure/isolated-stage-4.json) concern functional behavior.

- **Four roles.** The [review instruction](../../../runs/traces/factory5/exposure/relay-instructions.txt) explicitly separated workflow closure from performance promotion. Proof accepted the evidence and the [relay recorded CLOSE](../../../runs/traces/factory5/exposure/four-role-records.json). A separate operator rule allowed up to 2% regression per profile and 5% per quarter, provided overall loss fell and latency and audit checks passed.
- **Five roles.** The operator imposed the [kit’s per-variant rule](https://github.com/atacolak/dark-factory/blob/50305e7b32c1c85d09b56c505896b66611114fdd/factory5/mandates/evaluator.md#L46-L52) against a frozen predecessor. Verifier accepted the checks. Evaluator identified the staggered regression and voted FAIL. [The handoff logic returned FIX](../../../runs/traces/factory5/exposure/five-role-records.json#L405-L445). The operator stopped the comparison there to preserve the build.

The [stage 4 model turns](../../../runs/traces/factory5/exposure/stage-4-turns.json) show the reviewers applying the supplied instructions. The experiment cannot rank autonomous factories or attribute the planner gain to the number of roles.

[18 December follow-up · 3.9 from an empty repository](../../../runs/traces/offline-39-2026-12-18/)
