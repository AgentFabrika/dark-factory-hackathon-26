# Exposure · longer simulations

15 December 2026 · stage 1 · independent lab

At zero-based day 89, v4+ set the end-of-run weight for six features to 1. It stayed there even when the simulation continued. We changed one rule in `service/linear.py`. Once the planner sees day 91, it removes the extra weight learned for a 90-day run. The first 90 days stay identical. The planner never sees the actual end date or future events. This rule may still be suboptimal for other durations.

## Exploratory runs

Each row in `shifts.csv` compares four policies and the baseline loss under the same conditions. Each group uses six seeds. Scores are `100 × max(0, 1 − loss / baseline loss)`, rounded to one decimal place per seed before averaging. Compare within a row because workloads differ.

| Days · deployments · advisories | v3 | v4 | v4+ | Adjusted |
|---|---:|---:|---:|---:|
| 45 · 200 · 200 | 39.27 | 39.52 | 39.70 | 39.70 |
| 90 · 100 · 200 | 37.92 | 38.05 | 38.30 | 38.30 |
| 90 · 300 · 600 | 48.67 | 50.70 | 50.83 | 50.83 |
| 180 · 200 · 400 | 62.55 | 62.55 | 62.43 | 63.55 |

The table includes the cheaper v4 fallback above 6,000 open exposures. `guard_days` counts days when it ran. `peak` is the maximum number of open exposures. We designed the adjustment after seeing these results, so use the separate evaluation below to judge it.

## Fresh seeds

`holdout.csv` covers seeds 496001–496012 with 200 deployments and 400 advisories for both durations. We compared only v4+ and the adjusted version. Each simulation passed `world_1.audit`. Each pair took identical actions for the first 90 days.

| Duration | v4+ | Adjusted | Runs with lower loss | Total loss reduction |
|---|---:|---:|---:|---:|
| 120 days | 63.00 | 63.15 | 5/6 | 0.42% |
| 180 days | 63.23 | 64.05 | 6/6 | 2.29% |
| Combined | 63.12 | 63.60 | 11/12 | 1.22% |

Loss rose from 28,596,279 to 28,675,463 on 496009. On 496007 loss fell while the rounded score stayed the same. Six seeds per duration is a small sample. The judges' hidden durations and full-score threshold remain unknown.

The three Docker runs in `http.jsonl` matched offline losses for 496002, 496001 and the older 340001 scenario. The slowest of 18,745 requests took 45.31 ms. This local service check covers only those three scenarios.

## Reproduce

Use Python 3.11 or later in this directory. Both comparisons use five workers. `holdout.py` restores the original behavior in memory by reverting the single changed line. Output order may vary.

```sh
python3 -B shifts.py > new-shifts.csv
python3 -B holdout.py > new-holdout.csv
```

For HTTP, use Docker, `python:3.12-slim` and a fresh `../judge` directory dedicated to this test. The client resets the temporary server's data. `check-http.sh` uses its own server and isolates both containers from external networks.

```sh
python3 -m pip install --target ../judge httpx==0.28.1
bash check-http.sh
```

## Sources and limits

The [BAND starter](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1) supplied `world_1.py` under Apache 2.0. See LICENSE. We made `httpx` optional for offline use. The service is based on Memory Leak `a8227c8`. Keep this research, its results and previous session memory out of the scored room.
