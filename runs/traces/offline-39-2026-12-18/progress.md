# 3.9 offline run · 18 December 2026

[Opening snapshot](opening.json) · [Latest role and revision records](latest.json) · [Ranking probe](ranking/observations.json)

## Final outcome · stopped at stage 1

Proof rejected `f4d467a` at 12:56:57 UTC on 18 December. Flow requested repair at 12:57:25 UTC. The relay preserved the failed build and stopped after the initial attempt and both permitted repairs. The time limit had not expired.

All three builds passed eight isolated checks each. None received both MEASURE and ACCEPT. No stage closed or froze. Stage 2, UI review, the 12 paired quarters and the fresh comparison never ran. The varied workload exceeded the deadline, but the decision counters do not establish Proof's specific reason for rejection.

## First working build, stage 1 still open

Core integrated the service and planner at 10:04:47 UTC. At 10:09:04 UTC, 53 min 42 s after assignment, Core recorded BUILD on `3a049a4`. The isolated runner passed eight checks on that revision. At 10:20:17 UTC Tune requested REPAIR. The required MEASURE decision is missing, so this revision cannot close. Proof began its independent review.

Tune reported two separate observations on the integrated service.

- Under stress, all five planning calls exceeded the 1,000 ms limit. They took 1,092.3 to 1,169.7 ms, with a median of 1,133.1 ms. All returned the expected status. Latency blocks acceptance.
- On a smaller paired workload, loss was 24,410,930 with deferral, 24,324,245 with immediate grouping and 29,524,085 with the specification reference. The deferral policy lost 0.36% against immediate grouping and gained 17.3% against the reference. This regression alone would not block closure.

These figures come from Tune's local measurements. The isolated checks do not independently replicate them. No quarter from the matched 3.5 comparison has run. UI quality remains unassessed.

## Stage 1 rejection and first repair

Proof's first review exited with code 1 at 10:28:34 UTC after 497 seconds. The cause remains unknown. The relay retried 15 seconds later. At 10:49:32 UTC Proof returned REJECT on `3a049a4`. Flow requested REPAIR at 10:49:48 UTC and the relay opened the first repair round. The revision lacks MEASURE and ACCEPT. There is no CLOSE or frozen revision.

Tune reported after 8 min 49 s and Core after 46 min 4 s, working in parallel. The relay integrated Core’s service changes at 11:35:52 UTC. The planner was unchanged. Core issued BUILD on `2656f80` at 11:37:57 UTC. The isolated receipt for that revision recorded eight passes at 11:38:09 UTC.

## Stage 1 remains open after the first repair

Tune requested REPAIR at 11:48:31 UTC on `2656f80`. The relay confirmed the eight isolated passes. Proof returned REJECT at 11:59:23 UTC and Flow requested REPAIR at 11:59:42 UTC. The decision records establish that this revision lacks both MEASURE and ACCEPT. They do not identify whether the original latency problem recurred.

Core and Tune started the second and last allowed repair round at 11:59:42 UTC. The previous repair took 48 minutes to reach BUILD and another 22 minutes to reach a decision. The operator left the budget and acceptance rules unchanged. Stage 2 still required a verified stage 1 closure.

## Stage 1 · last repair build lacks MEASURE

Core changed the service in `c38870d` and Tune changed the planner in `f4d467a`. The relay integrated both. Core issued BUILD at 12:23:20 UTC. The isolated runner passed eight checks on `f4d467a`. At 12:31:35 UTC Tune again returned REPAIR. The decision record does not establish why.

Proof started its independent review at 12:31:35 UTC. The operator left the acceptance rules and repair budget unchanged.

## Where the last repair missed the one-second limit

Tune ran two service checks during the measurement turn for `f4d467a`. The operator checked the aggregate timing counters and matched the server and planner in Tune's workspace to the Git blobs. The probes used copies of that workspace. They did not record executable digests at launch. These are development observations, separate from the isolated runner and the reserved 90-day comparisons.

| UTC on 18 Dec | Calls | Call failures | Over 1 s | Slowest response | Plan response times |
| --- | ---: | ---: | ---: | ---: | ---: |
| 12:25:45 · original stress probe | 3,904 | 0 | 0 | 219.9 ms | 89.6 and 69.2 ms |
| 12:29:29 · varied workload | 3,904 | 0 | 1 | 2,504.2 ms | 2,504.2 ms |

The slow plan returned successfully but exceeded the deadline by 1,504.2 ms. The summary calls around it took 26.6 and 28.4 ms. Equal call counts do not imply equal work. Core built candidate lists before ranking. Tune reused scores when candidate lists were shared. No phase timings establish which operation dominated. Measure preparation, ranking and commit separately on both workload types before choosing a fix.

The controller allowed three builds. For context, [3.6](../Exposure-36.md) needed four and [3.7](../overnight-2026-12-18/) needed five to close stage 1. This difference limits comparisons of autonomous recovery. It does not establish that more attempts would fix 3.9. Stage 1 has no cross-deployment slot sharing, so this trial never reached that part of the grouping hypothesis.

## How the first blocker cleared

Proof and Core each reached the model's output limit twice. All four incomplete processes returned zero. The operator changed the retry instructions to persist smaller edits and resume from local files. The assigned tasks and acceptance conditions stayed fixed. Both roles delivered on the next attempt. Proof prepared its checks in 8 min and Core supplied the service in 33 min 18 s on those attempts. These durations overlap.

## What the evidence supports

The operator supplied the shared-capacity and deferral hypotheses, the four roles and the closure checks. Flow specified the interface, Core authored the HTTP service and packaging, Tune implemented the ranking and Proof prepared independent tests. The local relay made the commits. This was an empty-start run outside BAND.

The separate ranking probe shows a change in the planner's choice when waiting gets more expensive. Tune's initial text handoff had invalid formatting. The planner file and the reproducible probe are the evidence for that choice.
