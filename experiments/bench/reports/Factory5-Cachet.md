# Cachet lost its stage 1 advantage

The [stage 2 assignment](../../../runs/traces/factory5/cachet/stage-2-ledger.json#L2-L14) asked the optimizer both to follow the reference selection rule and to beat its cost. The optimizer implemented that rule. Its choices matched the reference at **all 3,000 decisions** on 15 episodes. The [evaluator accepted the tie](../../../runs/traces/factory5/cachet/stage-2-ledger.json#L85-L99). A tie means zero savings. This experiment did not estimate an error rate.

## Who contributed what

| Source | Contribution | Evidence |
|---|---|---|
| Factory5 kit | Counts current requests, breaks ties by object ID and packs objects that fit. Stage 2 reserves space for pinned objects and excludes expired ones. | [Stage 1 §10](https://github.com/atacolak/dark-factory/blob/50305e7b32c1c85d09b56c505896b66611114fdd/factory5/problems/cachet/spec/stage-1.md#L158-L170) · [Stage 2 amendment](https://github.com/atacolak/dark-factory/blob/50305e7b32c1c85d09b56c505896b66611114fdd/factory5/problems/cachet/spec/stage-2.md#L73-L81) |
| Operator | Specified the interface, persistence technology and file ownership. Supplied prior sources, simulation, reference, and aggregate measurements. Shortened generation instructions after two stage 1 timeouts. | [Runner log](../../../runs/traces/factory5/cachet/run.log) |
| Builder and optimizer | Builder wrote the service. In stage 1 the optimizer compared three greedy orders, scored the resulting sets by current fetch value, then filled leftover space. In stage 2 it dropped that comparison. | [First selector](../../../runs/traces/factory5/cachet/stage-1-delivered-policy.py) · [Second selector](../../../runs/traces/factory5/cachet/stage-2-delivered-policy.py) |
| Reviewers | Read the service and operator results. Both roles approved each build. The [kit](https://github.com/atacolak/dark-factory/blob/50305e7b32c1c85d09b56c505896b66611114fdd/factory5/mandates/evaluator.md#L46-L52) allows equality on objective cost. The local run did not demonstrate all the kit’s independent switch and maximum-load checks. | [Stage 1 ledger](../../../runs/traces/factory5/cachet/stage-1-ledger.json) · [Stage 2 ledger](../../../runs/traces/factory5/cachet/stage-2-ledger.json) |
| Operator after closure | Wrapped the first selector in the new constraints and kept the stage 2 HTTP service fixed. This alternative never received a release vote. | [Adaptation](../../../runs/traces/factory5/cachet/stage-2-adapted-policy.py) · [Original comparison](../../../runs/traces/factory5/cachet/transfer.json) |

## Repeated HTTP measurement

Each episode lasted 200 ticks. Each group covered steady, bursty and drifting demand equally. Stages used different inputs. Compare costs within each row. Savings equal 100 × (1 − service cost / reference cost).

| Build or follow-up | Episodes | Reference | Service | Savings |
|---|---:|---:|---:|---:|
| [Stage 1 · 5791e5f](../../../runs/traces/factory5/cachet/stage-1-grade.json) | 6 | 2,305,782 | 2,131,600 | 7.55% |
| [Stage 2 · 49f965d](../../../runs/traces/factory5/cachet/stage-2-grade.json) | 6 | 2,217,150 | 2,217,150 | 0.00% |
| Stage 2, adapted | 6 | 2,217,150 | 2,059,524 | 7.11% |
| Stage 2, additional | 9 | 3,347,458 | 3,347,458 | 0.00% |
| Stage 2, adapted, additional | 9 | 3,347,458 | 3,074,364 | 8.16% |

The audit reimplemented the reference from the specification, matched its six published calibration costs and compared each returned set over HTTP. The [36 episode rows](../../../runs/traces/factory5/cachet/replay.csv) include program digests. The additional episodes had already been used in the operator comparison. This replay checks reproducibility. Generalization still needs new inputs.

A stage transition can satisfy the public baseline while discarding an improvement. Compare the next build against both the specification baseline and a feasible version of the previous winner. Cachet ends at stage 2. It supplies no evidence about completing Exposure.
