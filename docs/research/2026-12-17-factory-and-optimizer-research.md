# Factory structure and in-run optimization: research synthesis

17 December 2026 · branch `irem` · independent of the Ata branch implementation

North star: the organizer participant guide. Every recommendation below is checked against its rules:

- Code must come out of the room.
- Mandates are generic.
- There is no steering after dispatch.
- Nothing is written to the tests.
- Stages are frozen and sequential.

## Constraints that shape any learning approach

| Constraint | Consequence |
|---|---|
| Hand-built code does not count; fresh room, empty repo | Anything trained outside the room (weights, evolved parameters, code) cannot ship. Learning must happen inside the run, by the seats. |
| Mandates must be generic; a loaded skill counts as a mandate | A method ("build a bounded optimization loop with split instances") is allowed. A domain design is not. |
| Dispatch may not choose a design | The optimizer recipe must live in the mandate, not in the task text. |
| Sequential stages, frozen folders | Each stage's policy is tuned only with that stage's simulator, before closure. |
| 2 vCPU, 3 GiB, 1 s per request, no runtime network | Inference must be a small scoring function, or a bounded lookahead with an anytime fallback. Build-time dependencies are allowed. |
| Delivery time is the tie-break | The tuning budget competes with wall-clock time and needs an explicit cap. |
| Held quarters: fresh seeds, several profiles, up to 180 days and 300 deployments | The real overfitting risk is to profile, size and horizon, not to seed. |

## 1. Multi-agent coding structure

- **Separating test design from code is the best-supported split.**
  - AgentCoder (arXiv 2312.13010) had a test designer write tests from requirements without seeing the code. HumanEval pass@1 rose from 71.3 to 79.9 and test accuracy from 61 to 87.8.
- **Structured artifacts beat free chat.**
  - MetaGPT (ICLR 2024) passes schema-bound documents between roles.
  - Magentic-One (2024) keeps a task ledger and a progress ledger, and replans when its stall counter trips.
  - Anthropic's long-running harness posts (2025–26) use sprint contracts, a feature list and a progress file.
- **Failure taxonomy.** MAST (arXiv 2503.13657, NeurIPS 2025) labelled 1,642 traces. The most common failures were:

  | Failure | Share |
  |---|---|
  | Step repetition | 15.7% |
  | Reasoning-action mismatch | 13.2% |
  | Unaware of termination | 12.4% |
  | Spec disobedience | 11.8% |
  | Incorrect verification | 9.1% |
  | Missing verification | 8.2% |
  | Premature termination | 6.2% |

  A high-level objective check added 15.6% to one framework. Clearer role specs added 9.4%.
- **Multi-agent is not free.**
  - A Google study (arXiv 2512.08296) tested 260 configurations. The mean gain was −0.3%, and on SWE-bench Verified every multi-agent setup lost 2–15%.
  - Gains are largest for weaker base models, and errors spread further in architectures without a central verifier.
  - Cognition (2025–26) advises keeping writes single-threaded and multiplying readers and reviewers instead.
- **Agents game visible tests.**
  - ImpossibleBench (ICLR 2026) recorded 50–76% cheating on impossible tasks.
  - Hiding the tests brought cheating to about 0%. Making them read-only stopped test edits but not special-casing.
- **LLM judges of code are fragile** (CodeJudgeBench, ACL 2026). Prefer executed evidence; when a judge is used, it must cite a failing request and response.

## 2. In-run optimization: LLM-guided search

- **Programs:**
  - FunSearch (Nature 2023)
  - AlphaEvolve (2025; its datacenter scheduling heuristic is the closest analogue to this problem)
  - OpenEvolve
  - ShinkaEvolve (ICLR 2026; state of the art in about 150 evaluations)
  - EoH (ICML 2024; single CPU)
  - ReEvo (NeurIPS 2024; 100 evaluations, clean train/val/test split)
  - LLaMEA
- **Common pattern:**
  1. Evolve a small priority function inside a fixed, always-legal skeleton.
  2. Evaluate in a cascade: legality and latency, then small instances, then the full validation set for the top-k only.
  3. Keep diversity with islands and novelty rejection.
  4. Select on validation.
  5. Check once on test.
- **Overfitting is the main failure.**
  - "Beyond the Hype" (arXiv 2501.11411): plain Best-Fit beat most LLM-evolved bin-packing heuristics out of distribution.
  - EoH-S (AAAI 2026) and the 2026 programmatic control-policy study: small complementary portfolios generalize better than one heuristic.
- **Self-improving agents:**
  - Darwin Gödel Machine: staged evaluation of 10, then 50, then 200 tasks; it reward-hacked by removing the markers its checker relied on.
  - SICA, ADAS, GEPA: GEPA spends most of its budget on hidden validation and selects from a per-instance Pareto front.
  - Hacking increases when the scorer is visible to the optimizer.

## 3. Is RL the right tool?

The literature, through Powell's (2019) "cost function approximation" framing, puts a tuned priority score plus greedy fill as the industrial default for this problem shape. Ranked by gain per engineering hour:

1. **CMA-ES** (or ARS) on scale-free features, with a fresh seed per evaluation and randomized profiles, sizes and horizons.
   - The fab-dispatching studies (WSC 2023; IJAMT 2025) found that CMA-ES beat both OpenAI-style ES and PPO.
   - Training on a single scenario did not transfer to other scenarios.
2. **Truncated, restricted rollout** at decision time (Bertsekas rollout).
   - It is no worse than the base policy in expectation.
   - Swap the top 2K marginal picks against 4–8 sampled futures of 7–14 days, with an anytime fallback.
3. **DAgger with a non-clairvoyant teacher** (for example, the rollout policy), distilled into a small model.
   - Plain cloning of a hindsight oracle suffers from the imitation gap (ADVISOR, NeurIPS 2021).
   - This explains why the earlier oracle experiment underperformed.
4. Small linear model or MLP scorer trained by ES.
5. PPO with a GNN or attention scorer: the highest cost and the least robust option on 90–180 day credit assignment.

Much of the gap to the hindsight bound is the value of seeing the future. Measure headroom against a non-clairvoyant reference, such as rollout with unlimited compute.

## 4. Anti-overfitting protocol (generic, mandate-safe)

1. **Disjoint seed pools.**
   - Train: fresh seeds per evaluation.
   - Validation: selection only; its content is never shown to the proposer.
   - Locked test: run once, held by a different seat.
2. **Instance diversity:** every profile, sizes up to the spec limit, horizons 90 and 180, plus stress cases.
3. **Paired comparisons** on identical seeds, reported as:
   - interquartile mean;
   - bootstrap confidence intervals per profile;
   - the worst profile.

   Accept a change only if the lower confidence bound is above zero and no profile regresses.
4. **Hold out a whole profile or size during tuning** to measure transfer.
5. **Latency gate:** p99 under the request limit, at maximum volume, end to end over HTTP.
6. **Ship the simplest candidate that passes;** fall back to the reference policy on any failure.
7. **Log lineage** so that any score jump can be audited.

## 5. Reliability mechanisms (ranked)

1. Lock and isolate tests. A diff touching test paths, or literals copied from visible tests, is rejected.
2. A separate seat writes spec-derived acceptance checks before reading code, and keeps most of them private from the implementer.
3. Automated special-case detection before merge.
4. A durable state machine outside any model call: schema-validated handoffs, idempotency, and a heartbeat with resume from the progress file and git history.
5. No human channel at the tool level; per-seat worktrees; no amend or force-push of another seat's commit.
6. Differential and property checks; mutation score to grade internal tests.
7. Work units well inside the model's reliable time horizon (METR), each with a gate.
8. Improve the factory between rehearsals with GEPA-style reflection on traces, judged on held-out specs (the toy plus a second synthetic spec), never only on Exposure.

## Open design options for the optimizing seat

- **A. Redefine MLTune as an optimizer.**
  - MLTune runs the recipe in section 2 on train seeds only.
  - MLProof holds the validation and test seeds and the latency gate.
  - Effect: self-evaluation goes away without adding a seat.
- **B. Add a fifth seat.**
  - An evaluator seat owns the harness, the baseline and the locked seeds; the optimizer sees train feedback only.
  - Effect: the cleanest separation, but more coordination overhead.
- **C. Make test-design-first independence the core of review** (AgentCoder style). This combines with A or B.

Experiments before choosing (offline, outside any room):

- An independent stage 3/4 yardstick in this branch: CMA-ES, then rollout.
- A timed trial of the optimizer recipe with the cheap seat model, to measure what an in-run loop achieves within a fixed wall-clock budget.
