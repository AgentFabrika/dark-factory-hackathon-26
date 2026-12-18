# Exposure 3.9 from an empty repository · 18 December 2026

[Opening evidence](opening.json) · [Local runner and checks](../../../infra/vm/offline39/) · [Earlier comparison on a prebuilt service](../../../experiments/bench/reports/Exposure-39.md)

**No stage had closed at the opening snapshot.** The earlier 2.06% loss reduction belongs to a different experiment. Its stage 4 runtime was already assembled. This trial starts with an empty Git tree and four isolated OpenCode roles using DeepSeek V4.1 Flash. It runs outside BAND in the same development VM as the Cachet rehearsal. A clean result here would justify further evaluation inside BAND. It cannot demonstrate BAND collaboration.

## What the team was given

- The operator supplied the assignment, the public startup convention and the division of work. From 3.5 the team got a hypothesis about groups sharing a constrained resource. From 3.7 it got a hypothesis about the cost of waiting for the next feasible opportunity. Both are explicit instructions. No earlier implementation was imported.
- The operator adapted 3.6's independent author, measurement, review and closure procedure to local files. The relay assigns work, records changes in Git, runs isolated checks on frozen commits, and opens each successive brief. It uses the original lineage, tree and report checks. It does not send or reconstruct BAND messages.
- Flow designed the initial planner interface. Core owns the service, Tune owns the planner and measurements, and Proof derives checks independently before getting the integrated product. Role reports and actual checks determine whether a revision can close.

## First observations

Times are UTC. Add 11 hours for Melbourne. The first two turns began at 09:15:22. Flow returned its interface in 68.4 seconds. Core and Tune began at 09:16:33. The local controller recorded the open stage at 09:18:34 after those initial turns had started. A working planner draft appeared before the service was integrated. At this point there is no evidence for its comparative quality.

Proof's first turn ended after 427.14 seconds. Core's first turn ended after 444.06 seconds. Both returned process status zero but stopped at an output limit without a final report. Their second attempts ran automatically. The operator subsequently updated only the waiting controller. All four original assignment texts matched byte for byte after the update. Future retries on a confirmed output cutoff ask the role to save short, incremental edits and resume from its files. If two consecutive attempts hit that limit, the controller permits one last short-step continuation within the same wall-clock budget. This recovery is an operator change. It was not discovered by a seat. Evidence of actual use appears as `compact_retry` in later projections.

## What determines the result

A revision needs a build, measured behavior, independent acceptance, a matching isolated pass and a coordinator close. Each stage has an initial build and up to two repair rounds. Failed attempts remain in the record. Earlier stage trees must stay identical. A process being present is only evidence that the process exists.

After four closures, compare against 3.5 on the same [twelve 90-day inputs](../overnight-2026-12-18/). The second set of twelve inputs was committed by hash before any stage closed. Only if the candidate completes the first panel and reduces total loss will both unchanged services see that fresh panel. Raw loss is a screening measure. Check each workload, the worst request times, UI behavior and validation failures separately. No automatic submission or replacement of the incumbent is enabled.

## One decision that changed with the next opportunity

The operator saved [Tune's stage 1 planner](ranking/draft.py) during development. Its SHA-256 matches the integrated planner at local revision `7eb728e`. Flow described sorting by immediate net benefit first, using avoided deferral as a tiebreaker. Tune instead adds the two quantities before sorting. The operator wrote [a two-case probe](ranking/probe.py) against the frozen module and reversed the order of the candidates in each case.

| One slot, two groups | Group A today | Group B today | A and B summed values | Today first | Implemented |
|---|---:|---:|---|---|---|
| Both can return tomorrow | 10 | 9 | 20 and 18 | A | A |
| B must wait five days | 10 | 9 | 20 and 54 | A | B |

[Recorded decisions](ranking/observations.json) establish that the timing signal can change the choice in the planner. They do not establish that this choice lowers total loss, or that every HTTP request reaches this planner. The synthetic cases stay outside the agent workspaces. Reproduce with `python3 -IB ranking/probe.py` from this directory.
