# Exposure · stage 1 · v4+

15 December 2026. This independent lab runs offline from the competition room. Keep its code and findings separate. The room's agents must build the product submitted to the judges.

## Results

| 90-day scenarios | v3 | v4 | v4+ | Optimistic score bound |
|---|---:|---:|---:|---:|
| 12 fresh HTTP runs | 56.17 | 57.83 | 58.03 | 71.55 |
| 24 fresh simulations | 54.08 | 55.73 | 55.85 | 69.66 |
| All 36 fresh scenarios | 54.78 | 56.43 | 56.57 | 70.29 |
| Previous 36 scenarios | 54.95 | 56.69 | 56.74 | 70.48 |

v4+ beat v3 on all 72 scenarios. Across the fresh 36, it gained 1.79 points on average and reduced total loss by 4.00%. The approximate 95% paired bootstrap interval was 1.57 to 2.02 points across 5,000 samples. Against v4 it gained just 0.14 points, with 25 wins, 4 losses and 7 ties. On the previous set the gain was 0.06. Only the fresh set counts as an independent test.

For each scenario, compute `100 × max(0, 1 − candidate loss / baseline loss)`, round to one decimal place, then average across scenarios. Hidden scenarios, score caps and official results remain unknown.

## How the planner works

1. v3 prioritizes updates using maintenance availability and remaining risk.
2. v4 searches for priority weights that minimize loss over 90 days. It starts with 26 variables and expands to 45 with interactions. Features cover the next window, overdue fixes, partial upgrades, package prevalence and opportunities left near the end.
3. v4+ adds a vote from a small ensemble of decision trees trained offline. A teacher with access to future events compares the benefit of an immediate update with the estimated price of today's capacity. The classifier predicts that comparison from current observations alone. The running service uses no seed, future events, teacher labels or network access.
4. For advisories with multiple affected intervals, v3 logic checks older candidate versions too. For single intervals the planner evaluates the newest version. This heuristic offers no guarantee of a global optimum.

The teacher generated 3,300,829 decisions across 128 training quarters. Sampling every fifth row from the first 64 quarters gave the selected classifier 329,432 rows. A larger model trained on 1,100,320 rows showed no development advantage. This is supervised learning from the teacher.

Weight search used 80 training scenarios and 16 separate monitoring scenarios. Two rounds of 65 generations, each with 36 candidates on 18 scenarios, produced 84,240 fast evaluations. The C++ accelerator approximates some start dates during version changes. We measured final results in an independent Python simulation. On 14 separate development scenarios, v3 scored 53.29, seven-day capacity allocation 54.85, the small classifier alone 54.01, v4 55.21 and v4+ 55.28. A diagnostic policy with future knowledge scored 62.75. That figure is a measured score, not a mathematical bound.

## Evidence and limits

- `Exposure-72.csv` contains both sets. `report.py` checks raw measurements and pairings. `final.json` contains the last 12 HTTP runs, six dense requests and the published stage 1 sample tests. `http.json` covers earlier versions. `audit.txt` records independent checks on the additional 24 simulations.
- Separate server and client containers ran without external networking under 2 vCPU and 3 GiB limits. Final v4+ handled 59,927 measured calls, passed 12/12 world audits and 8/8 published sample tests. Its slowest ordinary call took 69.4 ms. These checks exclude hidden tests, full stage certification, transitions, peak concurrency and judging.
- The first dense plan took 1,214 ms in decision logic alone. The final version falls back to v4 above 6,000 open exposures and reuses identical inputs within a request. The 72 regular scenarios peaked at 3,158 exposures and never triggered the fallback. HTTP stress tests used 300 deployments, 600 advisories and 180,000 exposures. Three requests each for one and 30 packages took 311.0–417.7 ms. Repeated risk patterns limit how far we can generalize these timings.
- To bound loss, assign each day a nonnegative capacity price. With full future knowledge, solve the cheapest version path for each deployment and package. Subtract the total price of available slots. Resetting exposure age at external changes, counting only guaranteed overdue penalties and relaxing mandatory slot use keep the bound optimistic. We took the best bound across 450 price updates. This score ceiling applies only to synthetic stage 1 quarters with single affected intervals. We checked 150 small pricing examples by exhaustive enumeration and reproduced the integer loss bounds for the previous 36 scenarios.

## Reproduce

Use Python 3.12 in this directory. Checking saved results and replaying one quarter need only the standard library. The later commands compile and test the C++ solver.

```sh
python report.py
python -c 'import hybrid,run;print(run.play(340001,hybrid.plan_day,full=True)[-1][-1])'
python stress.py
g++ -O3 -std=c++17 bound.cpp -o bound
python verify_bound.py
python bound.py {340001..340036} >testbounds.txt
python test_panel.py >panel.txt
python audit.py >audit.txt
python check_guard.py >guard.txt
```

`plus/` contains the selected service and `service/` contains the lighter v4. HTTP replay loads synthetic state. Use separate temporary containers.

```sh
docker build -t exposure-ascent plus
docker build -t exposure-replay -f - . <<'END'
FROM python:3.12-slim
WORKDIR /judge
RUN pip install --no-cache-dir httpx==0.28.1
COPY replay.py dense_http.py world_1.py ./
USER 10001:10001
END
id=$(docker run -d --network none --read-only --cap-drop ALL --security-opt no-new-privileges --cpus 2 --memory 3g --tmpfs /data:uid=10001,gid=10001,size=256m --tmpfs /tmp:size=64m exposure-ascent)
trap 'docker rm -f "$id" >/dev/null' EXIT
sleep 2
docker run --rm --network "container:$id" --read-only --cap-drop ALL exposure-replay python -B replay.py {340001..340012}
docker run --rm --network "container:$id" --read-only --cap-drop ALL exposure-replay python -B dense_http.py
```

## Training and search

Use a working copy. Training rewrites model files and search history. Allow about 2 GB of disk and 8 GB RAM. Compilers and rounding can affect the search. `frozen.py` preserves the measured v4 weights.

```sh
python -m pip install numpy==2.3.5 scipy==1.17.0 scikit-learn==1.8.0
g++ -O3 -std=c++17 bound.cpp -o bound
python teacher.py 128
OPENBLAS_NUM_THREADS=1 python sample.py 128
python train.py 64 5 small edge ratio value class
python train.py 128 3 big class value edge
python evo_data.py 96
g++ -O3 -march=native -ffast-math -fopenmp -std=c++17 rollout.cpp -o rollout
python search.py
python search.py expanded
python table.py val*.txt oracle.txt
```

## Sources

The [BAND starter](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1) supplied `stage-1.md` and `world_1.py` under Apache 2.0. See LICENSE. HTTP imports are optional for local runs. The service uses Memory Leak `a8227c8` with experimental decision logic developed separately.
