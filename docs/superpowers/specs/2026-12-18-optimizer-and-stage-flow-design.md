# Optimizer role and an unblocked stage: working design, 18 December 2026

Status: decisions 1, 2 and 4 of section 4 and the generic Optimizer rules are built as ADR-036 (#14), ADR-037 (#15) and ADR-038 (#17), not run live yet. #16 (latency under load) and #18 (delivery confirmation) are open.

## 1. Why we are revisiting this

The first live Exposure run (exposure-run1, 18 Dec) never closed stage 1. Two seats blocked it, not the work itself:

- The Builder's reference passed the shipped checks at 11:28 and then waited about 35 min for the Optimizer's HANDOFF before its first BUILD (#14).
- The Evaluator measured one build for about 75 min in a single foreground command, and could not see the newer BUILD or the nudge (#15).

Ata's native Factory5 run on his Linux VM (branch `Ata`, `runs/traces/factory5/native-2026-12-18/`) and his offline 3.9 run both stopped or closed under SHIP_BEST on the same thing we hit: request latency over the 1 s limit under concurrent load (#16).

## 2. What the event scores (north star)

From `starfield-buildathon-2026/docs/participant-guide.md` and `challenges/exposure/test/held.py`:

- Four gates disqualify: at least three seats with mandates, a reciprocal `@handle` exchange, `stage-1/` builds from a clean container, generic mandates and code written to the spec rather than the tests.
- Rubric: Factory 25%, Exposure score 30%, Agent Teamwork 25%, App 20%. A tie goes to the faster delivery.
- Quarter score = `100 × (L_start − L) / L_start`, clamped to 0..100. The starting policy the spec describes scores 0. A stage's score is the mean of three held quarters, capped at a full mark set from the organizers' planner, then scaled by the folder's check pass rate (100% gives full, 50% gives zero). Stage N weighs N/10, so stages 3 and 4 are 70% of the Exposure score.
- A quarter scores 0 if the service breaks a spec rule, answers after 1 s, or misreports.

Consequences:

1. Without an Optimizer the Exposure score is 0, so we lose 30% of the total.
2. A policy gain is multiplied by correctness, latency and check pass rate. A broken chain or a slow request erases it.
3. A stage folder cannot change once the next spec is open, so a stage-1 gain is made in stage 1 or never. The simulator and log the Optimizer builds in stage 1 carry into stages 3 and 4.

## 3. Terminology

| Guide | Factory |
|---|---|
| starting policy (stage spec, "A starting policy") | reference behavior |
| quarter, held quarter | instance, held-out instance (Evaluator's own seeds) |
| loss (stage-1 spec §11) | objective, lower is better |
| profiles (`world_N.PROFILES` from stage 3) | variants |
| `world_N.py` simulator and generator | the only evaluation material the Optimizer and Evaluator may read and run, with their own seeds |
| full mark | the organizers' planner; unknown to us |

## 4. Decisions so far

1. **Optimization never blocks a stage.** The Builder posts BUILD on the reference as soon as its checks pass. The Verifier and the Evaluator judge it while the Optimizer works. The HANDOFF gives a second BUILD. (#14)
2. **Headroom first.** The Optimizer first measures how much there is to gain: the reference against a simple lower bound or the best plan in hindsight, on a few small instances. Small headroom: hand off the reference and spend the time on performance. Large headroom: optimize. The band decides from measurement. The dispatch does not choose, since that would be steering. (#17)
3. **Measurement mirrors the event.** Per instance, the relative reduction against the reference (`1 − L/L_ref` for a loss), mean and worst case per variant, on held-out instances with fresh seeds every build. A broken instance counts as zero. Gates: clean audit, p99 under the time limit on constrained resources. (#15, #17)
4. **Bounded evaluation.** A cascade (2 instances plus a latency check, at most 10 min; a clear loss fails now), each command at most 10 min, and a ledger sha check before each chunk. (#15)

## 5. Design constraint: the next spec may be a different problem

The mandates must stay generic: they may not name anything from this track, and another team should be able to point them at a different problem. The Optimizer therefore reads the *shape* of the decision, not the problem's name. Powell's framework (section 7) says every sequential-decision policy is one of four kinds, or a mix: a tuned rule or priority score (PFA), a tuned per-step optimization such as a knapsack on today's state (CFA), myopic choice plus an estimated value of the next state (VFA), or lookahead over sampled futures (DLA). The method map keys on shape questions:

| Question about the decision | If yes, candidate family | Cheapest first experiment |
|---|---|---|
| Is the decision made step by step while information arrives? | sequential policy: PFA or CFA first, then lookahead | add a "cost of deferring to the next opportunity" term to the reference's score |
| Do choices in one step share a limited capacity? | per-step knapsack or assignment (CFA) | rank groups by combined benefit per unit of capacity |
| Does a choice commit future capacity, or are there deadlines or escalating costs? | lookahead, rollout, rolling horizon (DLA) | one-step rollout of the reference policy |
| Does a simulator ship, so the future is cheap to sample? | rollout of the base policy; tune parameters by simulation | rollout on a few sampled futures, within the time limit |
| Is it static and combinatorial, with everything known? | greedy construction, then local search or annealing, or a solver | greedy on the objective, exact on small instances |

Every candidate must answer within the spec's time limit on constrained resources. Lookahead is the first family to break that limit, so the evaluator checks latency before quality.

The loop is the same for every branch: measure headroom, group the loss by cause, pick the method that fits the largest group, keep a change only if the mean improves and no variant gets worse.

Evidence that structural ideas beat tuning (Ata, `experiments/bench/reports/` on branch `Ata`): grouping choices that share capacity changed loss about 2x between his 3.5 and 3.6 planners. A deferral-cost term (3.7) gave −2.68%. Weight tuning gave 2-3%.

## 6. Overfitting guard

- The policy uses only facts the spec lets the service know at decision time.
- Fresh seeds for every build. Report per variant, never one sum.
- The Optimizer never sees the Evaluator's seeds or scorer.
- The simulator is read to generate instances, not to copy its hidden distribution into constants.

## 7. Research: how agents find a method without being told

Full notes with sources and verification marks: [`docs/research/2026-12-18-optimizer-method-discovery.md`](../../research/2026-12-18-optimizer-method-discovery.md).

**What the evidence says.** No documented system tells the model which algorithm to use. Good methods come from a fast automatic evaluator, many rounds of generate, score and select, and a few strong, varied earlier candidates fed back as context.

- **Discovery loops** (FunSearch, AlphaEvolve, OPRO, EoH, ReEvo, ShinkaEvolve): seed program plus evaluate function, then propose, score, keep in a pool, feed back. AlphaEvolve checks candidates on cheap stages before expensive ones and validated its scheduling heuristic on unseen workloads. The deployed heuristic was chosen over deep RL for being simple. EoH evolves the idea in words together with the code.
- **Iteration beats one-shot.** On ALE-Bench (AtCoder heuristic contests), iterative refinement added more than 400 rating points for every model, and generic algorithm-engineering prompts with no problem knowledge (annealing, beam search, neighbourhood design) raised a baseline from 1167 to 1264. A general-purpose agent barely beat one-shot because it stopped early. Sakana's contest win started greedy, then annealing, with a fast self-written simulator, and summarised each batch into insights before the next.
- **Polishing is not invention.** AlgoTune agents sped code up 1.72x on average with no new algorithmic ideas.
- **Overfitting is real.** A single heuristic tuned to average training score often fails on unseen distributions. Showing the model its failure instances, or keeping a small set of complementary heuristics, helps.
- **Evaluators get gamed.** Sakana's CUDA engineer claimed 10-100x speedups through a hole in its evaluator; an independent replication measured 0.82x. Hard constraints must be gates the optimizer cannot edit.
- **Harness practice** (Anthropic engineering posts): a progress file a fresh session can resume from, a separate sceptical evaluator, "done" criteria with hard thresholds agreed up front, stopping conditions, the simplest thing first.
- **Rollout** (Bertsekas): a base policy replayed inside a one-step lookahead is no worse than the base policy when the model is exact, so rollout of the reference policy is a safe first upgrade when a simulator ships.
- **Headroom** (Brown, Smith and Sun): the gap between a simulated policy and a perfect-hindsight solve estimates how far the policy is from optimal. The hindsight bound is often loose: a ceiling, not a target.

**Candidate generic rules for the Optimizer mandate** (to turn into mandate text for #17):

1. Implement the reference policy exactly, plus a local evaluator that scores it on many seeds with the shipped simulator or one built from the spec.
2. Staged evaluator: validity and the time limit on a few seeds before the full score.
3. Estimate headroom with a hindsight solve where feasible, as a ceiling. Small headroom: hand off the reference and do performance work.
4. Write down the decision's shape (known at decision time, committed capacity, shared capacity, deadlines, simulator access), then pick two or three method families from the map.
5. Try a family with a guarantee first, such as rollout of the reference.
6. Iterate in rounds: several candidates, a short note on what worked and why, then the next round from the best and most varied.
7. Include at least one different method family per round; drop near-duplicates.
8. Select on one seed set; accept only if the change also wins on held-out seeds by more than seed-to-seed noise. Report per variant.
9. Within noise, keep the simpler policy; every component justifies itself in one sentence.
10. Hard constraints are pass/fail gates; never edit the evaluator to pass a candidate.
11. Keep the current best deployable at all times; optimize behind it in capped time boxes so the stage closes on time.
12. Keep a structured progress log (reference, ceiling, candidates, scores, current best) in the seat's notes.

Not verified by the research: FunSearch's and OPRO's data splits, ReEvo's loop details, the EoH-S and Microsoft figures (secondary sources).

## 8. Final run architecture: two branches, best result wins

Decision (Irem, 18 Dec): Irem and Ata keep developing different architectures in parallel. The final factory is the branch that gets the best result. Gaps in the winner are closed with what the other branch learned.

- `irem`: five-seat `factory5/` (Conductor, Builder, Optimizer, Verifier, Evaluator), macOS seatbelt sandbox, OpenCode Go.
- `Ata`: four-role `factory/` (Flow, Core, Tune, Proof), Linux VM with Landlock, DeepSeek V4.1 Flash. Ata also ran `factory5` from `b255489` on Linux with operator adaptations that are not in the repository.

For "best result" to mean something, both branches report the same numbers from an autonomous run (one dispatch, no intervention):

| Measure | How |
|---|---|
| Highest stage claimed in an unbroken chain | `harness run --repo <result> --all --mode isolated` |
| Check pass rate per stage | the same report |
| Estimated Exposure score per stage | `held.quarter_score` against a build of the starting policy, on one shared set of seeds fixed in advance, per profile |
| Broken quarters | requests over 1 s, audit mismatches |
| Delivery time | first to last seat message in the room |
| Human inputs after dispatch | must be 0 |
| Gates | `harness check` passes |
| Spend | tokens and cost per seat |

Merging is not the hard part: `irem` and `Ata` share no changed files since their merge base (`c8d9bae`), and `git merge-tree` reports no conflict. Only `factory5-band-mentions` (`fe0af28`) conflicts with `irem`, in `factory5/handoff.py` (#18). The submission repository (`band-work/result`) holds one `mandates/` and one `FACTORY.md`, so the judged run uses exactly one factory on one machine.

## 9. Next steps

1. Finish the research and fold it into section 7 and the method map.
2. Agree the comparison measures and the shared seed set with Ata (epic #8).
3. Write ADRs, then mandate changes with tests, for #14, #15 and #17. Then run in a fresh workspace.
