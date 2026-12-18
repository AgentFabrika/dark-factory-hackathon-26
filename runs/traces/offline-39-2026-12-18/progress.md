# 3.9 offline run · 18 December 2026

[Opening snapshot](opening.json) · [Latest role and revision records](latest.json) · [Ranking probe](ranking/observations.json)

## First working build, stage 1 still open

Core integrated the service and planner at 10:04:47 UTC. At 10:09:04 UTC, 53 min 42 s after assignment, Core recorded BUILD on `3a049a4`. The isolated runner passed eight checks on that revision. At 10:20:17 UTC Tune requested REPAIR. The required MEASURE decision is missing, so this revision cannot close. Proof began its independent review.

Tune reported two separate observations on the integrated service.

- Under stress, all five planning calls exceeded the 1,000 ms limit. They took 1,092.3 to 1,169.7 ms, with a median of 1,133.1 ms. All returned the expected status. Latency blocks acceptance.
- On a smaller paired workload, loss was 24,410,930 with deferral, 24,324,245 with immediate grouping and 29,524,085 with the specification reference. The deferral policy lost 0.36% against immediate grouping and gained 17.3% against the reference. This regression alone would not block closure.

These figures come from Tune's local measurements. The isolated checks do not independently replicate them. No quarter from the matched 3.5 comparison has run. UI quality remains unassessed.

## Stage 1 review interrupted

Proof's first review of `3a049a4` exited with code 1 at 10:28:34 UTC after 497 seconds. No review decision was recorded. The cause remains unknown. The relay retried the same review 15 seconds later. At this checkpoint the second attempt had no verdict. The latency failure still stands and no product repair has been verified.

## How the first blocker cleared

Proof and Core each reached the model's output limit twice. All four incomplete processes returned zero. The operator changed the retry instructions to persist smaller edits and resume from local files. The assigned tasks and acceptance conditions stayed fixed. Both roles delivered on the next attempt. Proof prepared its checks in 8 min and Core supplied the service in 33 min 18 s on those attempts. These durations overlap.

## What the evidence supports

The operator supplied the shared-capacity and deferral hypotheses, the four roles and the closure checks. Flow specified the interface, Core authored the HTTP service and packaging, Tune implemented the ranking and Proof prepared independent tests. The local relay made the commits. This was an empty-start run outside BAND.

The separate ranking probe shows a change in the planner's choice when waiting gets more expensive. Tune's initial text handoff had invalid formatting. The planner file and the reproducible probe are the evidence for that choice.
