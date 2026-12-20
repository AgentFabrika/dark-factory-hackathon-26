# Run4: why stages 3 and 4 scored 0

Times are UTC, 19 Dec 2026, from the room and the seats' OpenCode logs. Paths under `factory5/` are at 7f32e52.
"Native" results are my own: the kit's simulator against copies of the services, no container, so latency is noisy.

## Summary

The factory had a stage-3 policy that gains about 30% and threw it away, because the Optimizer judged it on a weak home-made generator. It believed it was not allowed to open the judges' simulator. Stage 4 then skipped optimization. Separately, stage 3 shipped the one build that nobody had finished judging, and it was too slow.

The two stage-3 faults are independent. Fixing only the slow build gives a stage 3 that does not break but still scores 0.

| Policy on the development quarters | Stage 3 gain | Stage 4 gain |
|---|---|---|
| Shipped by run4 | 0 (3 of 3 quarters broke) | 0.0 |
| Last stage-3 build 712772b, not shipped | 0.0, none broke | - |
| Stage-2 policy carried over unchanged (native) | about 0 (87-88 of 90 plans invalid) | -0.3 (1 quarter; 89 of 90 invalid) |
| **The candidate run4 rejected (native)** | **30.0** (27.5 / 38.7 / 23.7) | **23.3** (18.7 / 32.2 / 23.9 / 18.4) |
| Ata, band-313 stage 3 (native; 63.1 in the dev benchmark) | 64.3 (47.1 / 74.9 / 70.9) | not run |

Order: standard / shared / staggered / interrupted. On six fresh stage-3 seeds the rejected candidate gained 38.5 on average (11.8 to 62.2), and no quarter broke. The stage-4 row is the stage-3 candidate with no stage-4 changes; its slowest request was 0.607 s, so it needs a container check.

With stage weights 1/2/3/4, run4's development score is about 16. The rejected candidate in both stages would have made it about 34 (my arithmetic, native numbers).

## Root causes, ranked

### 1. The Optimizer and Evaluator did not use the judges' simulator (confirmed)
- The guide says `challenges/exposure/test/world_N.py` is "the one the judges use" and to open it when the stage starts (`docs/participant-guide.md:468-476`).
- Our task never names it. It says checks are "not for reading to fit the code to them" (`factory5/TASK.md`, the Stage checks bullet).
- Ground rule 9 (line 18 of every mandate) bans test sources but allows "a shipped instance generator or simulator". The file is in `test/`, so the rule reads both ways.
- Optimizer, 17:08:32: "Ambiguous whether world_1.py counts as simulator… I'd better not read world_1.py". 17:12:41: "test source which I must not read". Evaluator, 17:08:42: "To be safe, I'll write my own simulator/generator from the spec."
- The Optimizer's first stage-3 instances had 40 deployments, 24 packages and 30 days. The judges' have 200, 60 and 90.

### 2. A good stage-3 candidate was rejected on those instances (confirmed)
- 18:22:19 and 18:25:40: 12 fresh seeds of its own generator gave broad -2.7%, scarce +2.8%, burst +3.4%. One outlier seed (-45.9%) dominated the broad result.
- The mandate requires a win on every variant (`optimizer.md:58`) and otherwise says to hand off the reference-equal module (`optimizer.md:60` and `:107`). It did so at 18:28:35 (d9dbfdf), about 21 minutes into a 45-minute box.
- The same file gains 30.0 on the judges' simulator (`private/optimizer/policy3_draft.py`, md5 404724e7).

### 3. Stage 4 skipped optimization (confirmed)
- CONTRACT 19:27:16, HANDOFF 19:30:57 (b77de6b): 3 min 41 s of 45 min.
- 19:28:29: "our previous optimized candidate failed objective; trust?… safest deliver exact reference-equal". 19:29:11: "risk repeating stage3".
- The Evaluator's PASS means "no worse than the reference", so a gain of 0.000% closed as a success.

### 4. An unjudged, slow build shipped for stage 3 (confirmed)

| Time | Event |
|---|---|
| 18:21:09 | BUILD 79f4778, reference behavior. The Builder had not timed it at maximum volume |
| 18:23:35 | Verifier ACCEPT. Latency is not in its scope |
| 18:31:12 | Evaluator measures one plan at 13.6 s and the next at 17.1 s |
| 18:32:02 | Its FAIL post does not go out: `cd repo` fails in the wrong folder |
| 18:32:09 | It sees the newer BUILD f8787dc and drops the FAIL, as `evaluator.md:48` (step 2) tells it to |
| 18:37:33 | FAIL f8787dc: the "reference-equal" module was not equal (-0.9 / -0.3 / -2.1%). The slowness of 79f4778 is only a side remark |
| 19:01:46 | FAIL f7c22d4: latency, p99 2281 ms |
| 19:24:00 | FAIL 712772b: objective -1.1 / 0 / -0.3%. Latency is fixed, p99 165 ms |
| 19:24:19 | `next` prints SHIP_BEST:79f4778, "fix rounds exhausted (2)" |

- `handoff.py:302` takes any accepted build whose Evaluator verdict is not FAIL. A build with no verdict therefore beats a measured one that is 1% worse. `FACTORY.md:114` lists this as a known limit.
- Both fix rounds went on a module that could gain nothing and on a latency problem known since 18:31. The stage was 1 h 18 min into its 2 h budget.

### 5. Why the plan code is slow (confirmed)
- `_reference_plan` (`stage-3/exposure/state.py:1480` at 79f4778) repeats its whole walk while anything was added, and restarts after each closing set. Each step recounts slots over the whole plan (`_slots_count`, :1312), rechecks consistency and searches for closing sets (`_solve_deployment_set`, :1323).
- Profile, native, first 40 days of one development quarter: the first plans take milliseconds. Day 39 takes 2.3 s with 10,487 open exposures: 52,599 consistency checks (1.1 s), 32,588 slot counts (0.8 s), 4,059 searches (0.5 s).
- There is no time limit. The optimized policy's 200 ms limit falls back to this same slow code.

## Comparison with Ata's factory (band-313, 33981ec)

**Shown**
- His dispatch tells the tuning seat to use "the published current or earlier world_N interface" through `World(...).play()` and `audit`. Ours does not.
- The tuning seat measures the integrated build and must post `pairs=`, `control=`, `candidate=` and `peak_ms=`. A stage closes only when build, measurement and review are on one revision.
- There is no fix-round limit and no ship-best path. The stage budget is 6 h, and the run took 6 h 33 min.
- His stage-3 policy gains 64.3 on our three development quarters; our rejected candidate gains 30.0.

**What his policy does that ours does not (from reading the code)**
- It groups packages that depend on each other, lists compatible version sets for each group, and builds the plan three ways (value, ratio, bundle). It keeps the best of the three.
- Ours has the same basis: value over time, shared slots and dependency bundles. It makes one greedy pass.

**Inferred**
- Simulator access is the main process difference. It explains our 0. It does not by itself prove we would reach 64: half of that gap is policy quality, which run5 must find itself.

**His own failure:** one fresh stage-4 quarter broke at day 88 of 90 with a 1004 ms plan. His reported reductions (45 / 52 / 57 / 50%) are his claims; I checked only stage 3, on three quarters.

## Not established
- Official held-quarter scores.
- Whether the run5 Optimizer will find gains once it has the simulator. Only a run shows that.
- The candidate's latency in the judges' container.
- Why the Evaluator's notes were worded as they were. One line says the FAIL on 79f4778 was posted; a later line corrects it.
