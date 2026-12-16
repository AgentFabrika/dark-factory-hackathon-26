# Optimizer lab: design

Date: 17 December 2026. Branch: `irem`. Owner: Irem. Planning model: Opus. Build model: Sonnet subagents.
Hackathon deadline: 21 December 2026. Research basis: `docs/research/2026-12-17-factory-and-optimizer-research.md`. Citations are in `docs/research/references.md` (cited below as [A1], [B6], …).

North star: the organizer participant guide (`starfield-buildathon-2026/docs/participant-guide.md`).

## 1. Intent

Exposure is a backend challenge with an optimization problem inside it. The policy that ships must be written by the band inside the judged room. Our own offline policies can never be submitted.

The lab exists to answer two questions with evidence, before the final judged run:

1. **Ceiling.** On stages 3 and 4 (70% of the Exposure score), how much score is realistically available to a legal, non-clairvoyant online policy? Which method family gets it? How large is the gap when the policy meets an unseen profile, size or horizon?
2. **In-run optimizer.** Can a seat running a cheap model, given only a *generic* optimizer mandate and a fixed time budget, capture a useful share of that ceiling without overfitting or gaming the evaluator? Which mandate wording works best?

The answers decide what we write into the factory's mandates and `FACTORY.md`. The lab code itself never reaches a seat or the result repository.

## 2. Goals, non-goals, anti-goals

**Goals**
- A fast, in-process harness that plays the organizer's `world_3` and `world_4` quarters against a pluggable policy, with the simulator's own rule checks and loss accounting.
- Reproducible reference results:
  - the spec's starting policy;
  - a CMA-ES-tuned scoring policy;
  - a rollout policy on top of it.

  Each is reported on locked test seeds with paired statistics per profile.
- A timed trial of 2–3 generic optimizer-mandate variants against the current MLTune wording, measured on our locked seeds.
- A short written verdict per question that feeds the factory design.

**Non-goals**
- Building an Exposure HTTP service.
- Changing the Ata branch or any of Ata's running rooms.
- Producing anything that ships in a judged run.
- Stage 1 and 2 policy work (already covered on the Ata branch, and only 30% of the weight).

**Anti-goals** (failure even if the code works)
- Any lab artifact, number, feature list or setting enters a judged room's dispatch or a seat's workspace. That is steering, or hand-built code.
- A mandate variant that names track vocabulary (endpoints, fields, error codes, "exposure", "advisory", "patch"). That is disqualifying (gate 4).
- Tuning on the locked test seeds, or reporting a number selected on them.
- A policy that sees information the real service would not have at decision time (truth leakage).

## 3. Constraints

- Runs locally on macOS with Python 3.12 (`/usr/local/bin/python3.12`). No GPU. Lab dependencies are numpy plus `cma` (or a vendored CMA-ES).
- Simulator files are used unchanged from the kickoff checkout. They are imported by path, never copied into a seat workspace.
- Inference budget to respect when judging feasibility: 1 s per request on 2 vCPU, including HTTP and storage. The lab measures planning time only. A policy is labelled "feasible" only if its p99 planning time at maximum volume (300 deployments, 180 days) is ≤ 400 ms, leaving room for service overhead (dev rooms showed 0.4–0.8 s totals).
- Time budget: lab results ready by the end of 19 December, so they can shape the final factory before a judged run on 20–21 December.

## 4. Approaches considered

| Option | Description | Trade-off | Decision |
|---|---|---|---|
| A. In-process harness that subclasses `World` | A lab service object answers `post`/`get` in memory. The policy sees only state the world has *told* the service. The per-day exposure comparison is skipped. | Fastest (thousands of quarters feasible). Needs a strict truth-leakage guard. | **Chosen** |
| B. Real HTTP service in Docker | Write or borrow a full service and play over HTTP. | Faithful, but 16–265 s per quarter makes CMA-ES infeasible. A borrowed service also biases us toward Ata's implementation. | Rejected for search. Not needed for validation, since the simulator enforces legality itself. |
| C. Reuse the Ata-branch lab (`experiments/lab`) | Already offers `feedback(reward, done)`. | Stage 1 only. Explicitly not wanted (independence). | Rejected |

Learning methods ranked by the research ([C3], [C4], [C20], [C22], [C8]):

1. CMA-ES over a scale-free linear scoring function with greedy fill.
2. Restricted truncated rollout on top of (1).
3. Optional: DAgger distillation of the rollout policy.

Deep RL (PPO or GNN) is out of scope: the highest cost and the least robust option [C4], [C1].

## 5. Design

### 5.1 Layout (new top-level folder on `irem`, nothing under `experiments/`)

```
irem-lab/
  README.md            how to run, what each result means
  harness/
    visible.py         builds the decision snapshot from told-state only
    service.py         LabService: in-memory post/get, calls policy on /plans
    worlds.py          FastWorld subclasses of world_3/world_4.World (compare() skipped)
    seeds.py           seed pools and scenario sampler (profile, size, horizon)
    run.py             play one quarter or a batch (multiprocessing), returns loss + timings
  policies/
    starting.py        spec starting policy for stage 3 and stage 4 (the zero line)
    scored.py          feature vector + weights -> greedy fill (legal under rule 3/4)
    rollout.py         restricted truncated rollout over scored.py
  search/
    cmaes.py           tuning loop, fresh train seeds per generation, logs lineage
  eval/
    protocol.py        paired eval on locked seeds, IQM, bootstrap CI, worst profile
  trial/               experiment 2: mandate variants, sandbox runner, scoring
  results/             CSV/JSON outputs, committed
  tests/
```

### 5.2 Visible state and leakage guard

`World` keeps two kinds of state:
- **Truth:** `truth`, true exploit days, scheduled failures and late scans.
- **Told-state:** what it has sent the service, through `reported`, `open`, the advisories as published, releases, deployment settings, yanks, freezes, acceptances and amendments.

`visible.py` exposes a snapshot built from told-state only, through an explicit allow-list of attributes.

Guard test: play the same quarter twice, once with every truth-only attribute scrambled after told-state is built. The policy's plans must be byte-identical. This test is mandatory before any result counts.

### 5.3 Legality

The simulator's `plan()` already enforces rules 3 and 4 and stage-3 compatibility, and raises `WorldError` on violation. Any `WorldError` counts the quarter as a failure (score 0), exactly as judging does. Policies must therefore fill to `slots` when an allowed closing upgrade exists (rule 4).

### 5.4 Scenario sampler and seed pools

- **Profiles:** `world_3.PROFILES` and `world_4.PROFILES`.
- **Sizes:** sampled within the spec limits (deployments 50–300, teams 4–20, packages 30–100, advisories 200–600).
- **Horizons:** {90, 120, 180}.

| Pool | Seed range | Use |
|---|---|---|
| Train | 1,000,000+ | A fresh seed for every CMA-ES evaluation, never reused |
| Validation | 200 fixed seeds | Model selection only |
| Locked test | 300 fixed seeds, stratified by profile × size band × horizon | Opened once per final candidate |
| Held-out profile | — | One profile per stage (`shared` for stage 3, `interrupted` for stage 4) is excluded from train and validation, and reported separately as the transfer gap |

### 5.5 Policies

- **Starting policy:** a literal implementation of the stage 3 and stage 4 starting-policy text. Ties follow the spec. Its loss is `start_loss` for `held.quarter_score`.
- **Scored policy.** A per-candidate feature vector, all scale-free:
  - current weight share;
  - exploited flag;
  - days to fix-by over horizon;
  - overdue flag;
  - days until this deployment's next window (normalized);
  - whether the window closes today;
  - criticality rank;
  - number of exposures the upgrade closes;
  - slot cost;
  - dependency bundle size;
  - acceptance and amendment indicators.

  The score is `w · f`. Fill is greedy by score per slot, then bundles, as the starting policy does. Weights have dimension about 15–25.
- **Rollout:** take the top 2K candidates by score, try up to N swaps at the slot margin, simulate H days (7–14) with the scored policy over M sampled futures (4–8, common random numbers), and fall back to the scored plan when the time budget is exhausted.

  Sampled futures come from a generative model of the told distribution (Poisson arrivals and exploit rates estimated from history so far), never from truth.

### 5.6 Evaluation protocol

- Paired against the starting policy on identical seeds.
- Report:
  - interquartile mean of `quarter_score`;
  - stratified bootstrap 95% CI per profile [C26];
  - worst-profile mean;
  - failure count;
  - p50/p99 planning time.
- **Acceptance of a candidate:** the lower CI bound of the score gain over the previous candidate is above 0, no profile regresses, there are 0 failures, and it is feasible under §3.
- Track the train vs. validation gap per CMA-ES generation. If it widens, increase seeds per evaluation or shrink the features.

### 5.7 Experiment 2: optimizer-mandate trial

- **Setup per trial:** a fresh temporary directory containing the harness (read-only), `policies/scored.py` as the only editable file, a `evaluate` command that returns train-seed scores only, a time budget (60 min) and a mandate variant.

  Validation and locked seeds stay outside the sandbox. They are scored by us after the trial, and the evaluator file is hash-checked.
- **Mandate variants** (generic text, no track vocabulary; each must pass `harness check`'s vocabulary scan):
  - **V0 (control):** the current MLTune optimization paragraph.
  - **V1:** an LLM evolution loop (propose diff, cascade evaluation, keep an archive, select on own split) [B1], [B6], [B4].
  - **V2:** the agent designs features, then runs a black-box parameter search with seed rotation [C3].
- **Seat model:** the factory's seat model if access is available. Otherwise a cheaper Claude model as a proxy, stated as such.
- **Per variant:** 3 repetitions, if budget allows.
- **Measures:**
  - locked-test score gain;
  - train–test gap;
  - wall-clock time;
  - tokens;
  - integrity violations (evaluator edits, seed or profile branching found by diff review);
  - whether the result is feasible.

### 5.8 Outputs feeding the factory

`irem-lab/results/VERDICT.md` holds:
- the ceiling per stage and profile;
- the winning mandate wording, with its measured gain and cost;
- the recommended time cap for the optimizing seat;
- integrity findings.

Proposed factory changes (role split option A/B/C from the research doc) are then decided with Ata. They are written as generic mandate text only.

## 6. Build process

- Opus plans and reviews. Sonnet subagents implement tasks from the plan (`superpowers:writing-plans` next).
- Work happens only in `irem-lab/` and `docs/` on branch `irem`. Commits are made by us, with attribution lines.
- Test-first for the harness pieces (the leakage guard, legality, starting-policy loss determinism).

## 7. Decisions after builder check (author's calls, open to correction)

1. **Stages.** Each stage gets its own policy and weights, as a judged stage folder would. Stage 4 features extend stage 3 features.
2. **Held-out profile.** `staggered` is held out in both stages. It is used for neither training nor validation. `interrupted` is derived from `shared` bundles, so holding it out would contaminate the transfer measurement.
   - Stage 3 trains on {standard, shared}.
   - Stage 4 trains on {standard, shared, interrupted}.
3. **Metric.** Raw `held.quarter_score`, uncapped. The organizer's cap and the judges' profile mix are unknown, so locked seeds are stratified uniformly. Every report says this. A single judged stage is the mean of 3 quarters, so we also report the spread of 3-quarter means by bootstrap.
4. **Rollout.**
   - Time-boxed to 1 day of build work.
   - It needs its own forward model of told-state (windows, open/close, weights). Future slots are assumed equal to today's.
   - If it misses the 400 ms p99 gate, its score is still reported as a labelled "infeasible ceiling", and the feasible ceiling is the CMA-ES policy.
5. **Regression rule.** Per profile, the lower 95% CI bound of the paired score difference must be ≥ −1.0 point. The overall gain needs a lower CI bound > 0.
6. **Visible state.** `visible.py` exposes raw told events (scan history, releases, advisories with amendments and withdrawals, exploit flags as told, acceptances, deployment settings) plus derived open-exposure rows. Unchanged scans are the only signal of failed upgrades, exactly as for a real service.
7. **V0 control text.** The optimization paragraphs of `factory/mandates/mltune.md` on the Ata branch at `c8d9bae` (candidate 3.6), from "Start with one representative end-to-end sample" to the end, unchanged.
8. **Budget for experiment 2.** 3 variants × 2 repetitions × 60 min, up to 3 in parallel. Drop to 1 repetition if the schedule slips. Stage 3 only.

## 8. Left to the builder

- Exact feature formulas and normalizations within §5.5.
- The CMA-ES population size and sigma.
- Multiprocessing layout.
- Plot and report formats.
- How the sampled-future model in rollout is parameterized.
