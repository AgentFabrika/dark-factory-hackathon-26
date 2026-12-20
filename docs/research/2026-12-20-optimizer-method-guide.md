# Optimizer: why run5 stage 3 gained little, and how to approach the next run

Date: 2026-12-20. Scope: run5 stages 1-3, Ata's 3.13 planner, and a web search. Status: proposal, no mandate changed.
Tags: **[code]** read in the code or logs, **[search]** seen in search results only, full paper not read, **[untested]** our hypothesis.

## Summary

Run5's Optimizer closed stage 3 at +18.8% on average (Evaluator, 30 quarters). Ata's 3.13 scored 64.3 on our development quarters. Different quarters, but a large gap.

1. **It dropped its own best idea.** Stage 2 valued one shared upgrade by its total benefit over all deployments. Stage 3 went back to ranking single exposures. [code]
2. **It searched for about 15 minutes.** Roughly 16:36-16:51, on two small seeds. Most of the time left until the 17:10 hand-off went into speed. [code, file times and log]
3. **Its headroom figure was wrong.** The "hindsight" plan was another greedy, not an upper bound. The final policy had beaten that figure in stages 1 and 2. [code]
4. **Small instances misled it.** Stage 2 gained 20% on small instances and 56% on full-size ones. Stage 3 was designed on the small ones. [code]

The mandate already says to start from the last winning module and to judge on full-size instances. The seat followed neither fully. The fix therefore needs evidence that others can check, not only more advice.

## The decision problem in Exposure

| Question | Answer from the spec |
|---|---|
| What is chosen? | Each day, a set of (deployment, package, version) upgrades |
| What is limited? | Slots per day; one package version takes one slot on any number of deployments (stage 2+, not `plain`) |
| What is coupled? | Upgrades sharing a slot; upgrades of one deployment linked by requirements (stage 3+) |
| What does waiting cost? | Weight per day until the next window, x10 once exploited, x5 once overdue |
| What is unknown? | Future advisories, exploits, releases, freezes; failed upgrades (stage 4) |
| What is scored? | Total weight of open exposures over all days |

In general terms: **each period, pick bundles under a budget, where bundles share costs, some choices are only valid together, and delay has a rising price.**

Each part has a known relative:

| Part | Known problem | Usual approach |
|---|---|---|
| Shared slots | Set-union knapsack, budgeted maximum coverage | Greedy by added value per added cost, then local search [search: [1], [2]] |
| Requirements | Package dependency solving | Enumerate valid sets, or MaxSAT / pseudo-Boolean solvers [search: [3], [4]] |
| Rising cost of delay | Weighted tardiness scheduling | Priority by expected delay cost per unit of resource [search: [5]] |
| Unknown future | Sequential decisions | Rule, per-period optimization, value estimate, or lookahead [search: [6]] |

No paper found combines all four. [search]

## Three choices that define any such policy

| Choice | Run5 stage 3 | Ata 3.13 stage 3 |
|---|---|---|
| **Unit:** what is picked at once? | One exposure; a linked set only when no single upgrade fits | A valid set of linked upgrades for one deployment |
| **Value:** what is it worth? | Today's weight of that exposure, plus an overdue bonus | Weight saved until the next window, minus weight the new version opens |
| **Selection:** how is the budget spent? | One pass in weight order; a shared slot is reused only after it was opened | Three greedy variants (value, value per slot, bundle bonus); keeps the best plan |

Ata's separate 3.5/3.6 study points the same way: the planner that groups moves by slot made 5.07 upgrades per slot against 3.72, with lower loss. That study did not isolate grouping as the cause.

Which of the three matters most for us is **[untested]**. See "Test before run6".

## A general method for the Optimizer

1. **Describe the decision** with the six questions above, from the spec alone.
2. **Carry over.** List every idea kept in the last stage. Keep each one, or show on full-size instances that removing it helps.
3. **Diagnose** one full-size run of the starting policy: which cause holds the most loss, and is the limit used up every period?
4. **Start from the coupled greedy:** build valid bundles, value each by the cost of waiting until the next chance, pick by added value per added unit of the limit.
5. **Branch by the diagnosis:**

| If the loss comes from | Try next |
|---|---|
| A poor pick within one period | Swap-based local search, or an exact solver on small pieces |
| Good picks at the wrong time | Better cost-of-waiting estimate, or lookahead over a few periods |
| Unknown future events | Rollout of the current policy over sampled futures |
| Choices made invalid by rules | Larger bundles, better repair step |

6. **Screen cheaply, decide at full size.** Same seeds for every candidate, drop the worst half, then confirm the survivors on fresh full-size seeds of every variant.
7. **Only then make it faster.** Speed work must not change decisions.

Headroom: call it a bound only if the hindsight plan is optimal. A hindsight greedy is just another candidate. Even a true perfect-information bound is often loose [search: [7]]. A low figure should never end the search.

## Can it run in parallel?

| Level | Advice | Reason |
|---|---|---|
| Simulations of several seeds | **Yes, 3-4 processes at low priority** | The Mac has 8 cores and quarters are independent |
| Several candidate ideas | **Yes: draft three different ones, then refine the best** | Adaptive wide-then-deep search beat plain repeated sampling at equal budget [search: [8]] |
| Speed measurements | **No, one at a time on a quiet machine** | Shared load already caused outliers above 1 s in run5 |
| Several Optimizer seats | **Not yet** | More cost and coordination; Ata reached 64.3 with one |

`TASK.md` item 6 says to run one check at a time. It needs an exception for in-process simulations, and the Evaluator's latency probes need a quiet machine.

## Proposed mandate changes (generic, for run6)

- **Carry-over rule.** "List each idea your last module kept. Dropping one needs a full-size comparison."
- **Coupling rule.** "If choices share a cost or are valid only together, the first candidate must value and pick them together."
- **Headroom rule.** "A hindsight plan that is not optimal is a candidate, not a bound. Never stop on it."
- **Size rule.** "Small instances catch errors. Choose between candidates on full-size ones, every variant."
- **Order rule.** "Search first, speed second. Keep at least half the box for search."
- **Longer box.** 45 to 75 minutes. Stage 3 used 2 of its 3 hours.
- **Checkable HANDOFF.** Add `Carried over:`, `Coupling:` and full-size results for every variant. The Conductor returns a HANDOFF that lacks them. Run5's stage 3 HANDOFF gave a full-size comparison for one variant of three.

None of these names the track or its simulator, so they hold for another problem.

## Test before run6

After run5 ends, change one thing at a time in its stage 3 policy, on full-size quarters of all three variants:

1. Unchanged.
2. Add group value per slot, as in our own stage 2.
3. Add net value until the next window.
4. Add linked sets as first-class options.

If 2-4 do not close most of the gap, the diagnosis is wrong and the mandate should not be changed on it. Use the result to choose mandate rules only. Do not paste the winning policy into the factory: the next run must find it by itself.

## Sources

1. Set-union knapsack: https://arxiv.org/pdf/2202.05698 , https://www.arxiv.org/pdf/1903.04966
2. Iterated two-phase local search for it: https://leria-info.univ-angers.fr/%7Ejinkao.hao/papers/WeiHaoFGCS2019.pdf
3. Linux upgradeability with Boolean optimization: https://arxiv.org/pdf/1007.1021
4. Dependency management with Max-SMT: https://arxiv.org/pdf/2203.13737
5. Priority rules for weighted tardiness: https://pubsonline.informs.org/doi/fpi/10.1287/mnsc.33.8.1035
6. Four policy classes (Powell): https://castle.princeton.edu/sda/
7. Information relaxations: https://jimsmith.host.dartmouth.edu/wp-content/uploads/2022/04/Information_Relaxations_and_Duality_in_Stochastic_Dynamic_Programs.pdf
8. Wider or Deeper (AB-MCTS): https://arxiv.org/abs/2503.04412
9. Heuristics that fail at other scales (EoH-S): https://arxiv.org/html/2508.03082v1
10. Earlier notes: `docs/research/2026-12-18-optimizer-method-discovery.md`
