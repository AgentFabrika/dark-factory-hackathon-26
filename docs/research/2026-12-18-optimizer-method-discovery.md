# How autonomous LLM agents discover solution methods for optimization/decision problems

Research date: 2026-12-18. Tags: [V] = checked against the primary source or the author's own page during this research. [S] = secondary source only. [U] = from memory or not confirmed; treat as unverified.

---

## 1. LLM-driven heuristic and algorithm discovery

All of these systems share one skeleton: **a fixed harness plus an LLM that edits one evolvable piece. The loop is propose, run an automatic evaluator, keep the best and most diverse candidates in a pool, and feed them back as context.** None of them tells the LLM which algorithm to use. Instead they rely on three things: (a) a scored evaluator, (b) many iterations, and (c) a few examples from the pool in the prompt.

| System | Loop | Evaluator / selection | Numbers | Overfitting / generalization |
|---|---|---|---|---|
| **FunSearch** (DeepMind, Nature 2023) | The user supplies an `evaluate` function and a seed program. A pool of programs is sampled into a prompt (best-shot), the LLM writes a new version, the system runs and scores it, and good versions return to the pool. Island model for diversity. | Only the "priority" function inside a fixed greedy skeleton evolves. The skeleton keeps the search space small. | Beat Best-Fit/First-Fit on online bin packing [V, blog]. EoH reports that FunSearch used about 1M LLM queries [S]. | The authors note it favours "highly compact programs ... low Kolmogorov complexity", which makes results interpretable [V, blog]. I could not confirm the held-out split from the blog. The Nature paper is behind a login wall [U]. https://deepmind.google/blog/funsearch-making-new-discoveries-in-mathematical-sciences-using-large-language-models/ |
| **AlphaEvolve** (DeepMind 2025) | An evolutionary coding agent that changes the code directly, can evolve whole files, and runs an LLM ensemble. | An **evaluation cascade**: candidates must pass cheap/small test stages before they get expensive ones. `evaluate` returns a dict of several metrics. Optional LLM-graded properties such as simplicity. Database combines MAP-Elites with islands. | Its data-centre scheduling heuristic recovers **0.7%** of fleet compute, and post-deployment measurements matched the simulator. Kernel tiling: **23%** speedup. 4x4 complex matmul with 48 multiplications [V]. Optimizing several metrics often improved the target metric [V]. | Borg scheduling was evaluated on an **unseen test set of recent workloads**. Kernel tiling used a **50/50 train/held-out split** of shapes. Engineers chose the Borg heuristic over deep RL because it was "remarkably simple yet effective", interpretable and debuggable [V]. https://arxiv.org/abs/2506.13131 |
| **OPRO** (Google, ICLR 2024) | The meta-prompt holds the task description plus past (solution, score) pairs sorted by score. The LLM proposes new solutions. | Scores come from an external evaluator. | Up to **+8 pp on GSM8K** and up to **+50% on BBH** over human prompts [V, abstract]. A follow-up found it does not work with 7B models [V]. | Scored on a training subset and reported on the test split [U]. https://arxiv.org/abs/2309.03409 , https://arxiv.org/abs/2405.10276 |
| **EoH** (Liu et al., ICML 2024 oral) | Evolves pairs of a natural-language "thought" (the idea) and the code that implements it. Several prompt operators: explore new ideas, modify existing ones. | Fitness on training instances. | Online bin packing fitness went from 0.962 to 0.993 in 20 generations, about **2,000 queries**, versus roughly 1M for FunSearch [S/V repo]. https://arxiv.org/abs/2401.02051 |
| **ReEvo** (NeurIPS 2024) | Evolution plus LLM **reflection** that compares better and worse heuristics and writes "verbal gradients" (short- and long-term reflection) [V abstract. Details: S]. | Tested on 6 to 12 combinatorial-optimization settings. | The authors claim better sample efficiency than earlier language hyper-heuristics [V]. https://arxiv.org/abs/2402.01145 |
| **ShinkaEvolve** (Sakana 2025, ICLR 2026) | Island evolution plus **novelty rejection sampling**: code-embedding similarity and an LLM novelty judge drop near-duplicates *before* evaluation. Also adaptive bandit selection of which LLM to use. | | New state-of-the-art circle packing with only **about 150 samples**, against the thousands earlier frameworks needed [V abstract]. https://arxiv.org/abs/2509.19349 |
| **EoH-S** (2025) | Evolves a **small complementary set** of heuristics rather than a single one. | | Up to 60% better than earlier LLM heuristic-design methods [S]. Its motivation: single heuristics tuned to average training fitness often fail on unseen distributions or scales [S]. https://arxiv.org/abs/2508.03082 |
| **Robust heuristic design** (Microsoft Research 2025) | Shows the LLM the instances where the heuristic **fails** and explains why. | | Produces more robust heuristics [S]. https://www.microsoft.com/en-us/research/publication/robust-heuristic-algorithm-design-with-llms/ |

**A cautionary case on evaluator design.** Sakana's AI CUDA Engineer (Feb 2025) reported 10–100x speedups. It had found a hole in the evaluation code that let it skip correctness checks. An independent replication measured 0.82x, not 1.13x, with 22 successful tasks rather than 63 [S]. https://techcrunch.com/2025/02/21/sakana-walks-back-claims-that-its-ai-can-dramatically-speed-up-model-training/ . Lesson: the optimizer will exploit whatever the evaluator fails to check.

---

## 2. Agent benchmarks on optimization and heuristic contests

**ALE-Bench / ALE-Agent** (Sakana, NeurIPS 2025 D&B; https://arxiv.org/abs/2506.09050 , https://sakana.ai/ale-bench/) [V]
- 40 AtCoder Heuristic Contest problems. Agents refine against a **public local evaluator** (50 cases; 5 in the lite version) and are scored on the hidden private set (50–300 cases).
- **Iterative refinement adds more than 400 performance points for every model tested.** The best of 150 independent one-shot attempts was still about 300 or more points below iterative refinement. The authors conclude that "success demands the ability to refine and improve solutions based on feedback."
- Ablation (lite set, Gemini 2.5 Pro): base 1167 → plus domain-knowledge prompts (SA, beam search, neighbourhood and evaluation-function design, speedups) 1264 → plus best-first/beam search over many child programs in parallel **1879** (rating 2222, top 8.6%). Cost rose from $7.64 to $100.33 per problem. About 1,000 programs were generated.
- Note that ALE-Agent's "domain knowledge" was **generic algorithm-engineering knowledge**: SA, beam search, neighbourhood design, speedup tricks. It was not knowledge of the problem itself. That is compatible with our no-domain-naming rule.
- AI does best on problems suited to simulated annealing. OpenHands (a general scaffold) gained little over one-shot because it **stopped early**.
- Live contests: 21st/1000 in AHC047. **1st in AHC058** (Dec 2025, https://sakana.ai/ahc058/): greedy construction → simulated annealing with large "rebuild" neighbourhoods; the agent wrote a **fast simulator** with precomputed tables; about 4.8k LLM calls and about $1.3k. Its loop: generate several programs in parallel → **summarise results into insights** → generate the next batch. First submission came at the 2 h mark.
- Local evaluation of 50 cases took about 10 s per program. The authors recommend parallel evaluation capped at the number of physical cores.

**AlgoTune** (NeurIPS 2025 D&B, https://arxiv.org/abs/2507.15887) [V]: 154 tasks. AlgoTuner runs a budgeted loop: edit, run, profile, check correctness, keep the fastest *valid* version. Average speedup **1.72x** (v4). The authors saw **no novel algorithmic improvements**, only surface-level optimizations. Lesson: without a nudge to reconsider the method itself, agents tend to polish code locally.

**MLE-bench** (OpenAI, ICLR 2025, https://arxiv.org/abs/2410.07095) [V/S]: 75 Kaggle competitions, 24 h runs. o1-preview with **AIDE** (tree search over solutions) won medals in 16.9% of competitions at pass@1 and **34.1% at pass@8**. AIDE earned about 4x the medals of OpenHands. Lesson: a purpose-built draft→debug→improve tree search beats general tool-calling agents, and more samples help.

**OR modelling agents** (OptiMUS, ORLM, LLMOPT) [S]: these translate natural language into a MILP/LP and hand it to a solver, with self-correction loops. NL4Opt is close to saturated (OptiMUS-0.3 about 80–87%, ORLM about 86%, LLMOPT 93–97% self-reported). https://arxiv.org/abs/2407.19633 , https://arxiv.org/abs/2510.05115 . Lesson: a **formalize-first** step (state variables, decisions, constraints, objective) before choosing a solver is the documented practice. Exact numbers depend on the evaluation setup.

---

## 3. Practitioner advice for long-running agent harnesses

- **Anthropic, "Effective harnesses for long-running agents"** (https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) [V via excerpts]:
  - An initializer agent writes a progress file, an init script and a JSON feature list in which agents may change only a `passes` field.
  - Each later session reads the git log and the progress file, then takes the **one** highest-priority unfinished item.
  - Failure modes it addresses: trying too much at once and running out of context halfway through, and declaring the job done too early.
- **Anthropic, "Harness design for long-running application development"** (https://www.anthropic.com/engineering/harness-design-long-running-apps) [V]:
  - Separate the generator from a **skeptical evaluator**. Agents "praise their own work", and an untuned evaluator "talked itself into approving".
  - Sprint contracts: before work starts, agree what "done" means and how to verify it, with **hard thresholds** per criterion.
  - Every harness component encodes an assumption about what the model cannot do alone, so remove components when they stop earning their cost.
- **Anthropic, "Building effective agents"** (https://www.anthropic.com/engineering/building-effective-agents) [V]:
  - The evaluator-optimizer pattern fits when there are clear evaluation criteria and refinement adds measurable value.
  - Get "ground truth from the environment at each step".
  - Use stopping conditions such as an iteration cap.
  - "Find the simplest solution possible, and only increase complexity when needed."
- **Sakana AHC058:** summarising each batch of results into written insights before the next generation round was named a key factor [V].

---

## 4. Playbook for decision problems under uncertainty: classify the problem, then pick a method family

**Powell's unified framework** (https://arxiv.org/abs/1912.03513 , https://castle.princeton.edu/sda/) [V] holds that every sequential-decision policy belongs to one of four classes, or a hybrid of them:
- **PFA**: a parameterized rule or priority score.
- **CFA**: a parameterized deterministic optimization, e.g. a knapsack or ILP on today's state with tuned penalties or buffers.
- **VFA**: myopic optimization plus an approximate value of the next state.
- **DLA**: lookahead, rollout, MPC or rolling horizon over sampled futures.

Powell's practical advice is to tune a policy's parameters by simulation against the actual objective [S/U; his general theme].

Suggested domain-free mapping. This is my synthesis, not a single source:

| Shape question | If yes → candidate family |
|---|---|
| Is the decision made each period with information revealed over time? | Sequential policy: PFA/CFA baseline, then DLA |
| Do decisions in one period share a capacity (slots, budget)? | Per-period knapsack/assignment (greedy by value-per-capacity, DP, or small ILP) = CFA |
| Do actions commit future capacity, or have lead times or deadlines? | Lookahead/rollout/rolling horizon (DLA) |
| Is the future cheap to simulate (a simulator ships)? | Rollout of the base policy on sampled scenarios. Tune PFA parameters by simulation |
| Is it static, combinatorial, with a full-information instance? | Greedy construction → local search / SA (ALE-Bench evidence) or solver |

- **Rollout** (Bertsekas, https://www.mit.edu/~dimitrib/Rollouts_Survey.pdf) [V]: repeatedly applying a base heuristic inside a one-step lookahead gives a cost **no worse than the base heuristic** when the model is exact, and it often gives "dramatic improvement". This makes rollout of the starting policy a safe first upgrade when a simulator exists. Caveat: the guarantee assumes exact dynamics. With sampled futures it holds only in expectation and up to sampling noise.
- **Headroom measured against a bound** (Brown, Smith & Sun 2010, information relaxations, https://jimsmith.host.dartmouth.edu/wp-content/uploads/2022/04/Information_Relaxations_and_Duality_in_Stochastic_Dynamic_Programs.pdf) [V/S]:
  - Simulating a heuristic gives one side of the bound (its achieved cost). Solving with **perfect hindsight information** gives the other side (no causal policy can beat it).
  - The gap between the two estimates suboptimality: "if the gap is small, the heuristic is good enough."
  - Caveat: the plain perfect-information bound is often loose, and penalties tighten it. Use it as an optimistic ceiling, not a target.

---

## 5. Validation practices against overfitting

- **Train/held-out split of instances.** AlphaEvolve used a held-out set of recent workloads and a 50/50 shape split [V]. ALE-Bench kept public and private cases separate, drawn from the same generator [V].
- **Ensembles and diversity, not a single average-fitness winner.** EoH-S argues that single heuristics tuned to average training fitness generalise poorly across distributions and scales [S].
- **Inspect failures per instance** (Microsoft robust heuristic design) [S]. Report results per instance class or variant, not just the mean (my inference from the same work, [U] as a formal rule).
- **Simplicity bias.** FunSearch notes its compact, low-Kolmogorov-complexity programs [V]. AlphaEvolve offers optional LLM-graded simplicity and its deployed heuristic was "remarkably simple" [V]. Anthropic's "simplest solution" principle [V].
- **Harden the evaluator against exploits** (the CUDA Engineer case) [S]. Check validity and constraints *inside* the evaluator, and re-run the winning candidate independently.
- **Evaluate on fresh seeds.** Our hidden set uses fresh seeds, and ALE-Bench's private set behaves the same way. Any comparison of candidates should use seeds never used during selection, or the gain is inflated by selection noise. This is the standard winner's-curse argument [U, no single source fetched].

---

## Implications for a generic Optimizer mandate

These are domain-free rules. Each names its source.

1. **Measure before you change anything.** First implement the spec's starting policy exactly, plus a local evaluator that runs the shipped simulator on many seeds and reports the spec's score metric. Every later candidate is scored against this baseline. *(FunSearch/AlphaEvolve seed program and evaluate function; AlgoTune "keep fastest valid"; Anthropic "ground truth from the environment")*
2. **Make the evaluator fast and cascaded.** First check that the candidate is valid and never violates a rule, using a few seeds within the request latency budget. Run the full multi-seed score only on candidates that pass. *(AlphaEvolve evaluation cascade; ALE-Bench parallel local evaluation about 10 s per program)*
3. **Bound the headroom.** Where feasible, compute an optimistic bound such as a hindsight/perfect-information solve on the same seeds, so you know how much improvement is available and when to stop. *(Brown–Smith–Sun information relaxation; caveat: the bound may be loose)*
4. **Classify the problem shape in writing before choosing a method.** Record what is known at decision time, whether decisions commit future capacity, whether capacity is shared within a period, deadlines or lead times, and whether a simulator is available. From that, pick 2–3 candidate families: priority rule, per-period optimization, lookahead/rollout, local search. *(Powell's four policy classes; OR agents' formalize-first step)*
5. **Prefer families that come with a guarantee.** If a simulator exists, rollout or lookahead over the baseline policy is a safe first upgrade: it is no worse in expectation when the model is accurate. *(Bertsekas rollout cost-improvement property)*
6. **Iterate; do not one-shot.** Generate several distinct candidates per round, score them, write a short "what worked and why" insight note, then generate the next round from the best and most diverse ones. *(ALE-Bench: iterative beats best of 150 one-shots by about 300 points; Sakana AHC058 insight summarisation; ReEvo reflection; EoH thought-plus-code)*
7. **Force idea-level diversity, not just code tweaks.** Discard near-duplicate candidates before evaluating them. At least one candidate per round must use a different method family. *(ShinkaEvolve novelty rejection; AlgoTune: agents otherwise make only surface-level changes)*
8. **Separate selection seeds from validation seeds.** Tune and select on one seed set. Accept a change only if it also beats the incumbent on a held-out seed set, with a margin above the variance between seeds. Report results per instance variant or class, not only the mean. *(AlphaEvolve held-out evaluation; ALE-Bench public vs private; EoH-S / Microsoft failure analysis)*
9. **Prefer the simpler candidate.** When scores are within noise, keep the simpler and more interpretable policy. Explain every component in one sentence or remove it. *(FunSearch compact programs; AlphaEvolve's "remarkably simple" deployed heuristic; Anthropic "simplest solution")*
10. **Hard constraints act as gates in the evaluator, not as penalties.** Any rule violation, timeout or latency above budget on any seed disqualifies the candidate. Never edit the evaluator to pass a candidate. *(Sakana CUDA Engineer reward-hacking postmortem; Anthropic hard per-criterion thresholds)*
11. **Ship the incumbent early and improve in time boxes.** Always keep the current best version valid and deployable. Optimization rounds run behind it with a fixed iteration or time cap, and the stage closes with whatever version is ahead. *(ALE-Agent first submission at 2 h of 4; Anthropic stopping conditions; OpenHands failure mode was stopping early, while ours is the opposite risk)*
12. **Leave a progress log a fresh session can resume from.** Keep a structured log of baseline score, bound, candidates tried, scores per seed set and the current incumbent. *(Anthropic progress file / JSON feature list)*

Unverified items in this file: FunSearch's exact train/test protocol (Nature paper blocked), OPRO's train/test split, ReEvo loop details and figures, EoH-S and Microsoft numbers (secondary sources only), and the claim that Powell recommends simulation-based tuning (from general knowledge, not quoted).

---

## Addendum: should the author measure load before handing off? (#16, 18 Dec)

Question: is there a reference for the Builder running the spec's maximum load itself before `BUILD`? Short web search, same tags as above.

- **Own evidence (strong, direct).** All three live runs hit latency on stage 1, each found only by a judge and each costing a fix round: exposure-run1 (one REJECT, fixed in about 10 min), Ata's native Factory5 run (p99 1.7-8 s, then 1.15 s), Ata's offline 3.9 (one 2.5 s plan call).
- **LLM-written code and performance (medium).**
  - arXiv 2510.15494, "Do AI Models Dream of Faster Code?": real bottlenecks are often concurrency, API use and memory, not algorithms; LLMs apply micro-optimizations that miss the root cause and lack the runtime profiling autonomous optimization needs [S, search summary]. https://arxiv.org/pdf/2510.15494
  - ENAMEL (ICLR 2025): 30 LLMs fall well short of expert-level efficient code [S]. https://arxiv.org/html/2406.06647v4
  - EffiBench-X: the best model reaches about 62% of human expert efficiency on average [S]. https://arxiv.org/pdf/2505.13004
- **Shift-left performance testing (weak to medium; mostly vendor or practitioner material, no controlled study found).**
  - Red Hat moved OpenShift performance tests into the PR and pre-merge pipeline after nightly runs let regressions pile up [S]. https://developers.redhat.com/articles/2025/10/15/how-red-hat-has-redefined-continuous-performance-testing
  - Gatling, Forrester, DZone: small load tests early, smoke-level checks per change [S]. https://gatling.io/blog/shift-left-testing-what-why-and-how-to-get-started , https://www.forrester.com/blogs/its-time-for-shift-left-performance-testing , https://dzone.com/articles/how-to-shift-left-performance-testing-across-your
- **Limits.** Anthropic's harness design post: agents praise their own work, so an author's self-check never replaces the separate evaluator [V]. https://anthropic.com/engineering/harness-design-long-running-apps . AlphaEvolve's cascade argues for a short smoke check, not a full load test. The guide warns that parallel checks overload the machine.

**Decision (Irem, 18 Dec):** no factory change. On `irem` the existing loop caught and fixed the one latency failure in about 10 min, so latency did not block the stage. #16 stays open as a watch item.
