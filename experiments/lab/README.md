# Exposure Lab · Memory Leak

Open [index.html](index.html) in a browser to explore three recorded 90-day runs offline. You only need Python to run a new experiment.

## Run a comparison

Open a terminal in this folder with Python 3.10 or later. On Windows, replace `python3` with `py`. The lab needs no extra packages, accounts, API keys, Docker or GPU.

```sh
python3 run.py
python3 run.py --mine 11 12 13
python3 run.py --full --mine 801 802 803 --csv results.csv
```

The first command runs three small worlds for 20 days each. The second adds your custom policy. The third runs three 90-day worlds with 200 deployments and saves daily results. Choose a new filename each time. Reusing a seed repeats the external events. The actions you take still change the state of each deployment.

## Choose today's updates

You have a limited number of slots. Only deployments with a maintenance window today can receive an update. Every exposure left open at the end of the day adds to your loss. Start with deployment importance times severity. Multiply by 10 for active exploitation and by another 5 for an overdue fix. Aim for the lowest total loss.

- **baseline** picks the heaviest individual exposure and the lowest eligible version that fixes it.
- **planner** adds up the risks each update removes, subtracts any new risks and ranks updates by today's net benefit.
- **custom** starts with the same rule as the planner. Edit `CustomPolicy.plan` in [custom_policy.py](custom_policy.py). How would you compare a deployment you can update again tomorrow with one that must wait six days?

`snapshot` contains what you know at the start of the day. Return a list of updates in the form `{"deployment_id": "...", "package": "...", "version": "..."}`. You must fill a slot if you can still make a legal update. An invalid plan stops the simulation. See sections 1, 10, 11 and 14 of the [specification](stage-1.md).

## Try a learning policy

The default policies use fixed rules. To train a policy, treat a day as one step, the plan as the action, and negative daily loss as the reward. Without discounting, total reward equals negative total loss. The offline runner calls `feedback(reward, done)` after each day.

The CLI creates a new `CustomPolicy` for each scenario. To keep learned parameters across episodes, reuse an instance in your own training script. Clear episode-specific state on the last day.

```python
from custom_policy import CustomPolicy
from run import play

policy = CustomPolicy()
for seed in range(101, 111):
    rows = play(seed, policy.plan, feedback=policy.feedback)
    print(seed, rows[-1][-1])
```

Disable learning and random exploration during evaluation. Compare both fixed policies on the same seeds, keeping evaluation seeds out of training and rule selection. [sample.csv](sample.csv) contains development seeds 701–703. To reproduce the chart data, run `python3 run.py --full 701 702 703 --csv replay.csv`. The viewer embeds a fixed copy of the data.

## How this relates to BAND

MLFlow assigns work, MLCore integrates the service, MLTune measures the policy and MLProof checks the same revision independently. Read their [role instructions](mandates/). The lab runs offline. Keep suggestions, code and results out of the live competition room.

The official harness tests the service externally. This lab uses the stage 1 simulator and `world_1.audit` to check the reported state. HTTP, persistence, concurrency and official scoring require separate checks.

## Sources

- [BAND / Starfield Buildathon](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1) supplied `stage-1.md` and `world_1.py` under Apache 2.0. See LICENSE. The local copy makes the `httpx` import optional.
- `planning.py` and `versions.py` come from Memory Leak revision `3ef4fe1ef7dbf4fbf737f62cc5480d3f0ae06ce8`. `offline_service.py` adapts MLTune's experiment adapter to the local planner.
