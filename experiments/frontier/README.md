# Exposure · stage 1 · 15 December 2026

This independent research package runs outside BAND. Keep the planner out of the live competition room. The agents in that room must write the submitted product. All results here are local measurements.

## Findings

Each scenario used 90 days, 200 deployments, 60 packages and 400 advisories. We compared each policy with the section 14 baseline on the same scenario. The score is `100 × max(0, 1 − candidate loss / baseline loss)`, rounded to one decimal place. Each scenario has equal weight. Hidden scenarios, the judges' ceiling and the overall competition score remain unknown.

| Seeds and method | Previous | Simple | Selected | Optimistic upper bound |
|---|---:|---:|---:|---:|
| 93501–93512 · HTTP | 51.20 | 54.57 | 54.54 | 70.23 |
| 108201–108224 · local | 52.08 | 54.78 | 55.15 | 70.60 |
| All 36 | 51.78 | 54.71 | 54.95 | 70.48 |

The selected policy beat the previous version on all 36 scenarios. Total loss fell 6.60%. The mean paired gain was 3.17 points with an approximate 95% bootstrap interval of 2.81 to 3.53. That interval describes resampling from the same generator only.

## Which decisions mattered?

The previous planner subtracted newly introduced risk from risk removed for each deployment and package. The new planner also estimates the cost of spending two maintenance slots on the same package. If Monday's partial fix might be followed by a full fix on Tuesday, another package may deserve Monday's slot. The policy cannot see tomorrow's releases. It uses remaining risk, past advisory frequency and the next maintenance window. Partial fixes become more valuable as the wait grows. Weekend-only deployments and overdue work get higher priority. The planner still fills every legally usable slot.

We measured 102 named configurations over five rounds on 12 development scenarios, including baselines and repeated controls. The best training score was 52.175. We froze `forecast0.6-10`. On shared development scenarios, the previous version scored 48.65. Weekend priority alone scored 49.24, overdue weighting alone 49.25, both together 49.70 and a fixed discount for partial fixes on top of both 51.72. A popularity bonus scored 44.64, using only the next maintenance day 46.55 and a conditional probability model 48.42. The best variant pricing maintenance over the next 21 days scored 51.73. See `training.csv`.

`plan.py` holds the selected configuration, `simple.py` the fixed discount and `advanced.py` the decision logic. The simple version led by 0.025 points on the first 12 scenarios. We froze both policies before running the next 24. The extra complexity added only 0.24 points across all 36. Most of the gain came from handling partial fixes and maintenance priority.

## Reproduce

Use Python 3.12 or later and Bash in this directory. The standard library is enough for offline experiments.

```sh
python -c 'import run,plan;print(run.play(93501,plan.plan_day,full=True)[-1][-1])'
python results.py
# Optional full search
python race.py >train.txt
python round2.py >train2.txt
python opt.py >train3.txt
python more.py >train4.txt
python adaptive.py >train5.txt
python evaluate.py >evaluation.txt
python extra.py >extra.txt
python audit.py >audit.txt
```

The first command prints `38029719`. Training uses accelerated replay in `fast.py`. The selected policy matched independent `world_1` and audit losses exactly on the extra 24 scenarios. On the main 12, real HTTP results matched the fast simulator for the baseline, previous, simple and selected policies. Full concurrency, restart and integrity testing remains outside this experiment.

### Local HTTP replay

We mounted the source in `service/` read-only. The Dockerfile builds an equivalent image. Connect only to a temporary server from a second terminal or the isolated client below. Each quarter resets server state.

```sh
docker build -t exposure-lab-v3 service
docker build -t exposure-judge-v3 -f - . <<'END'
FROM python:3.12-slim
WORKDIR /judge
RUN pip install --no-cache-dir httpx==0.28.1
COPY replay.py world_1.py ./
USER 10001:10001
END
id=$(docker run -d --network none --read-only --cap-drop ALL --security-opt no-new-privileges --cpus 2 --memory 3g --tmpfs /data:uid=10001,gid=10001,size=256m --tmpfs /tmp:size=64m exposure-lab-v3)
trap 'docker rm -f "$id" >/dev/null' EXIT
sleep 2
docker run --rm --network "container:$id" --read-only --cap-drop ALL --security-opt no-new-privileges exposure-judge-v3 python -B replay.py {93501..93512}
```

## How to read the upper bound

`bound.py` and `bound.cpp` are evaluation tools. The online planner cannot access them. The solver sees the entire future and may exceed daily capacity at a nonnegative price per slot. It uses dynamic programming to solve each deployment and package independently until an external version change. Staying on the same version costs no slot. Moving to a higher version available on a maintenance day costs that day's price. Both choices incur end-of-day loss.

A legal plan spends at most the total price of available slots. Subtracting that total from the cheapest priced solution therefore gives a lower bound on optimal loss. We keep the largest lower bound across 450 pricing iterations. Prices need not converge. Lower loss means a higher score, so this bounds the score from above.

For a single affected interval and forward-only upgrades, if both endpoint versions are affected, every intermediate version is affected too. We charge the guaranteed overdue penalty only in this case. We relax other overdue penalties and the requirement to fill slots. We checked the C++ cost bound against exhaustive enumeration on 150 small cases. **70.48** bounds the average for these 36 scenarios only. A legal policy may never reach it.

```sh
g++ -O3 -std=c++17 bound.cpp -o bound
python verify_bound.py
python bound.py {93501..93512} >bounds.txt
python bound.py {108201..108224} >bounds-extra.txt
python results.py
```

## Sources

- [BAND / Starfield starter](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1) supplied `stage-1.md` and `world_1.py`. See LICENSE for Apache 2.0. The offline copy makes `httpx` optional.
- The experimental planners use a copy of Memory Leak stage 1 at `a8227c8`. `offline_service.py` is the local adapter.
- `repos.json` records external revisions and `http.json` stores measurements. Third-party product code is excluded. All projects used the same Python image with separate storage. Host load may affect timeouts. Failed quarters have no ranking.

## Local comparisons

We screened ten additional public stage 1 services on seeds 81201–81203. Nightshift scored 48.57, DarkForge 48.47, denyrich 41.50, four 38.37, SFDF 0.00 and AuditLine 0.00. The first world produced a WorldError for bos, lile, muse and noesis. On retry, muse and lile timed out, bos returned an HTTP error and the cause for noesis remained unclear. We left those runs unscored.

We then compared the two strongest new candidates and Duola on 12 different 90-day scenarios over HTTP. DarkForge averaged 49.93, Nightshift 49.47 and Duola 48.47. The selected planner averaged 54.54 and beat each on 12/12 scenarios. Every service had its own state, 2 vCPUs, 3 GiB RAM and no external network. Some runs shared a host in parallel. The selected planner's slowest ordinary HTTP request took 39.2 ms. These runs did not measure peak load or concurrency.

The following figures are the teams' own published claims.

- [DarkForge](https://github.com/miltung/darkforge-exposure/blob/d5ad529911b42d0703e19ce75c8d5932f95d7f2a/FACTORY.md) reports a 79.46% reduction in aggregate loss over 450 days at stage 2.
- [Duola](https://github.com/duolaAmengweb3/duolafactory-exposure-2026/blob/d4fd69bc6a18f2ace89f0c7c15c867705b204f1c/FACTORY.md) reports 57.8, 77.6, 70.9 and 57.5 across four stage 4 profiles.
- [Four-Seat](https://github.com/alphonshhhomenicmtu/starfield-dark-factory-exposure-2026/blob/d7fd4ffeebd661b9423516c6fc7e9b7515bb9970/README.md) reports 30–33.5% at stage 1 and 77.7–83.4% at stage 3.

This lab uses only stage 1 materials. We did not reproduce those cross-stage claims or access live judging data.
