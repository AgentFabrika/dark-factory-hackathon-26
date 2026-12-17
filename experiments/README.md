# Planner experiments

Compare policies one simulated world at a time. Keep the initial state, daily capacity and external events fixed. Lower total loss is better. Deferring an update affects both today's cost and tomorrow's choices.

## What each directory contains

| Directory | Question | Evidence |
|---|---|---|
| [lab](lab) | How does the first service choose updates? How can I test a different policy? | [Daily examples](lab/sample.csv) · [First 12 comparisons](lab/Exposure-12.csv) |
| [study](study) | How much does waiting for maintenance cost? | [Second policy](study/second.py) |
| [frontier](frontier/README.md) | What happens when a partial fix uses another slot later? | [12 HTTP and 24 local scenarios](frontier/Exposure-36.csv) |
| [ascent](ascent/README.md) | How much do v4 weight search and the v4+ classifier help? Includes a C++ accelerator and an optimistic bound. | [36 previous and 36 fresh scenarios](ascent/Exposure-72.csv) |
| [horizon](horizon/README.md) | How sensitive is the policy to workload and duration? What if we remove the end-of-run adjustment after day 90? | [24 development scenarios](horizon/shifts.csv) · [12 held-out scenarios](horizon/holdout.csv) |
| [bench](bench) | How do services compare over HTTP in separate local containers? | [Measurements including failures](bench/results) · [External revisions](frontier/repos.json) |
| [Dev 3.1](bench/dev31/README.md) | How did two services compare in a fresh room and on 12 new simulated worlds? | [Decisions](bench/results/factorial-eee2730.csv) · [Timing](bench/results/transport-d2d8e2b.csv) |
| [Dev 3.3](bench/dev33/README.md) | Which changes survived independent review? | [Stage 1 handoff](bench/dev33/closure.json) · [Stage 2 replay](bench/dev33/stage2/README.md) |
| [Exposure 3.5 and 3.6](bench/reports/Exposure-35-36.md) | How did the unattended build perform against the previous service? | Twelve paired 90-day quarters, deadline failures and shared maintenance slots |
| [Exposure 3.7 and 3.8](bench/reports/Exposure-37-38.md) | Does waiting for the next maintenance window change which updates should come first? | Six paired 90-day quarters and an independent evaluation |
| [Cachet](bench/reports/Factory5-Cachet.md) | Why did stage 2 save nothing? | [Two ledgers and 36 replay rows](../runs/traces/factory5/cachet/) |
| [Factory5 from an empty project](bench/reports/Factory5-Exposure.md) | What did the five roles deliver, and where did the operator intervene? | [All four stages, seven submissions and the failed attempts](../runs/traces/factory5/cold-start/) |
| [Exposure 3.9](bench/reports/Exposure-39.md) | Why did reviewers disagree on the same code? | [Role outputs, instructions and matched losses](../runs/traces/factory5/exposure/) |
| [Factory5 handoffs](bench/reports/Factory5-Handoffs.md) | When is it valid to close on a failed build? | [15 synthetic histories and a budget counterexample](../runs/traces/factory5/handoffs/) |

## Test an idea

```bash
cd experiments/lab
python3 -B run.py --mine 11 12 13
python3 -B run.py --full --mine 801 802 803 --csv /tmp/exposure-trial.csv
```

[CustomPolicy.plan](lab/custom_policy.py) sees only the current morning's snapshot. The [runner](lab/run.py) creates a fresh instance for each scenario. `feedback(reward, done)` supplies negative daily loss and a flag for the end of the episode. You can use this interface for online learning. The archived v4+ used evolutionary search and supervised learning from a teacher policy.

1. **Change one decision rule.** Keep training and evaluation seeds separate. Flag invalid or incomplete responses.
2. **Measure cost.** Move from small examples to 90-day worlds and dense inputs. The first dense v4+ plan took 1,214 ms. Switching to a cheaper policy above 6,000 open exposures brought six HTTP measurements with 180,000 records down to 311–418 ms. [Stress results](ascent/final.json)
3. **Test fresh worlds.** On 36 fresh scenarios v4+ beat v4 by just 0.14 points on average, with 25 wins, 4 losses and 7 ties. Most of the gain over v3 came from v4's priority search.
4. **Vary duration.** The [long-run test](horizon/holdout.py) verifies identical actions for the first 90 days. After that the change reduced loss in 11 of 12 scenarios. Loss rose on seed 496009.

## Interpret the scores

The [optimistic solver](ascent/bound.cpp) can see future events. It solves version paths separately for each deployment and package, using prices to account for daily capacity. This relaxation puts a lower bound on loss and an upper bound on the score a legal planner can earn. **70.29** is that bound on the same 36 synthetic scenarios. No online policy here achieved it.

The [Ascent report](ascent/report.py) checks raw measurements and rewrites `Exposure-72.csv`. The [Horizon analysis](ascent/combine.py) combines development inputs with the high-load fallback and updates `horizon/shifts.csv`. The intermediate `ascent/Exposure-Shifts.csv` omits part of the final policy. Use a working copy for reproduction.

We ran external projects on matching local scenarios. Coverage varies by project. Treat errors and missing values as missing data. These local comparisons have no official standing. The early `bench` runners expect the original local Docker image ID and separate project checkouts. For a portable HTTP example, see [check-http.sh](horizon/check-http.sh) and the [setup instructions](horizon/README.md).
