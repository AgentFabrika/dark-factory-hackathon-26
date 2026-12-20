# Two factories: what we built, what we tried, what worked

Date: 21 Dec 2026. For the video and the final choice. Sources: our kit (`factory5/`), run logs, Ata's 3.13 export (`FACTORY.md`, mandates, `run.json`). Numbers marked *dev* are our own benchmark: both teams' services on the same 13 development quarters, scored like the judges (stage weights 1/2/3/4).

## 1. One-line summary

- **Ata (branch `Ata`, "Memory Leak 3.13"):** four seats, short mandates, long stages (6 h), one tuning seat that also measures. Strongest result so far: **58.2 dev**.
- **Irem (branch `irem`, `factory5`):** five seats, a tool-driven state machine, a separate hidden Evaluator, tight time boxes. Run5 **31.4 dev**; run6 is running with the fix found after run5.

## 2. Seats

| Role | Ata | Irem |
|---|---|---|
| Coordinator | NXFlow: hands out the brief in parts, closes a stage | Conductor: runs `handoff.py next` in a loop, acts on one row, nudges, closes |
| Builder | NXCore: service, API, state, dashboard, integration | Builder: everything except the policy module |
| Optimizer | NXTune: planner **and** measuring the integrated build | Optimizer: policy module only; never judges itself |
| Correctness review | NXProof: checks from the brief, isolated harness, verdict | Verifier: acceptance list written from the spec before reading code |
| Objective + latency judge | (NXTune measures, NXProof decides) | Evaluator: own reference, own hidden seeds, latency at max volume, differential check |

The core difference: **Ata lets the author of the planner measure the product; we split author and judge.** Our reason is research on scorer gaming (FACTORY.md section 4). His reason is fewer seats and less coordination.

## 3. Architecture decisions

| Decision | Ata | Irem | Why ours |
|---|---|---|---|
| Seats | 4 | 5 | Each layer (contract, latency, objective, UI) checked by someone who did not write it |
| Mandate size | 1,160-1,400 words | up to 1,800 words, fixed 7-section format, tested | Machine-checked: same ground rules in all, generic vocabulary, every record has a receiver |
| Coordination | `factory/advance.py` posts records | `handoff.py` posts, confirms delivery, and `next` decides the Conductor's one move | The Conductor cannot improvise: deadlocks and stalls are handled in code with unit tests |
| Records | BASELINE, BUILD, MEASURE, REPAIR, ACCEPT, REJECT, CLOSE | ASSIGN, CONTRACT, BUILD, ACCEPT/REJECT, PASS/FAIL, BLOCKED (HANDOFF, FIX, NUDGED, STUCK, DECISION, MISMATCH), CLOSE | Every transition is typed; the tool refuses malformed ones |
| Stage budget | 6 h | 3 h + 30 min if a build is in review | Whole run must fit before the deadline; ship the best judged build when time is up |
| Optimizer box | 45 min or two rounds without gain | was 45 min; **75 min** in run6, stop after three full-size rounds without gain | Run5's Optimizer stopped after 10 min in stage 4 |
| Measuring | NXTune plays the judges' simulator against the running service | Evaluator plays the judges' simulator on hidden seeds; Optimizer tunes on its own seeds | Optimizer never sees the scorer's instances |
| Sandbox | VM with Landlock | macOS Seatbelt per seat, Docker shares limited | Seats cannot read our notes, other runs, or the owner's files (probed) |
| Effort | default | high | |
| Memory between stages | not stated | fresh conversation every stage; resume from ledger and notes | Keeps context small over 6+ hours |

## 4. What we tried, in order

| Run | What happened | What we changed |
|---|---|---|
| Early rehearsals (Cachet, run1-3) | Infrastructure: Docker file sharing, Band stopping idle seats, seat identity | Preflight checks (`tools/preflight_models.sh`), 4 h idle limit, setup guards |
| Run4 | Stages 1-2 fine (51 / 55 dev); **stages 3-4 scored 0** | Root cause: the Optimizer thought the judges' simulator was a forbidden test file and judged on its own weak generator; stage 3 shipped an unjudged slow build. Fix: name the simulator in the task; ship only measured builds |
| Run5 | All 4 stages closed, one human message: **31.4 dev** (53.0 / 55.9 / 24.0 / 19.4), slowest request 0.21 s | Root cause found by testing one change at a time (below) |
| Run6 | Running. Stage 1 closed in 47 min at +48.9% (Evaluator, 6 hidden quarters), matching the Optimizer's claim | |

## 5. The finding that matters most

In stage 3 some upgrades only work together, and one upgrade can cover many deployments for one slot.

- Run5's Optimizer tried linked sets **only as a fallback** when no single upgrade fitted.
- We changed its stage 3 policy one idea at a time and played full-size quarters in the judges' simulator:

| Policy | standard | shared | staggered |
|---|---|---|---|
| Run5 as delivered | 27% | 17% | 20% |
| + shared slot valued over all its deployments | 33% | 27% | 27% |
| + linked sets ranked next to single upgrades | **63%** | **72%** | **72%** |

- On small test quarters the same change looked worth only 4-7 points. Run5 chose its design on small ones, so it never saw it.
- Ata's tuner said at the start of stage 3: bundles for one deployment are "the main new optimization feature". That is the whole gap.

What we did with it: no code carried over. We wrote general rules into the Optimizer mandate (choose linked choices as one unit; compare at full size; a hindsight estimate is not a bound; search before speed), and `handoff.py` now refuses a hand-off without `Units:`, `Carried over:` and `Rounds:`.

## 6. Scores (dev, same 13 quarters)

| Stage | Run4 | Run5 | Ata 3.13 |
|---|---|---|---|
| 1 | 51.1 | 53.0 | 47.0 |
| 2 | 55.1 | 55.9 | 50.7 |
| 3 | 0 | 24.0 | 64.3 |
| 4 | 0 | 19.4 | 60.1 |
| Weighted | 16.1 | 31.4 | **58.2** |

Risks to say out loud:
- **Ata's latency.** Slowest request 0.934 s in our benchmark; his own log has one 1,004 ms request; his FACTORY.md reports a fresh stage-4 quarter that timed out on a plan. Any request over 1 s zeroes a quarter.
- **Ours.** Lower score so far; run6 must show the fix works without help.
- These 13 quarters are now spent. The final choice should use fresh quarters for both.

## 7. Story for the video (suggestion)

1. The problem: four stages, and a policy scored on quarters nobody has seen.
2. Two designs from one team: lean four seats (Ata) against a judged five-seat line (Irem). Show one handoff in the room.
3. What broke: run4's zero, and why (the seat avoided the simulator).
4. How we found the real gap: one change at a time, full size, 21% to 69%.
5. What we changed: rules, not code; the tool checks the evidence.
6. Result: which run is submitted and why (score and latency risk).
