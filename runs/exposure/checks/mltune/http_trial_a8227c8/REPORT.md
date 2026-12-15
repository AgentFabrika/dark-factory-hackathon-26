# Stage 1 MLTune handoff evidence

Final planning policy revision: `stage-1/planning.py` unchanged from commit
`7a5416a8ecdb4eed104965292b49b72b59d4a2ae` (blob SHA
`9d523aaeb1b458eb46311605a43e63463e445437`), also unchanged in `5e7f175` and
`a8227c88a328b355551c1c7641db60ae8dddca66`.

Integrated revision tested through HTTP:
`a8227c88a328b355551c1c7641db60ae8dddca66` (also rechecked on `5e7f175` with identical
losses).

Procedure (outside delivery repo): two copies of the integrated `stage-1/` tree:
- `candidate/` unmodified integrated tree (`planning.plan_day` is the selected policy).
- `reference/` same tree with `planning.plan_day` delegating to `planning.plan_starting`.
Each run starts the real HTTP service with a fresh `DATA_DIR` and runs
`/home/lab/work/starfield-buildathon-2026/.venv/bin/python eval_http.py <url> <seed>`
(`World(make_quarter(seed), Http(url), 1).play()` + `audit(world)`).

Fresh independent validation seeds reserved before policy selection: 701, 702, 703.
All runs returned clean audits (returncode 0).

| seed | starting policy loss | selected policy loss | reduction |
|---:|---:|---:|---:|
| 701 | 61,832,910 | 35,924,231 | 41.90% |
| 702 | 43,660,380 | 25,218,098 | 42.24% |
| 703 | 65,753,004 | 36,150,629 | 45.02% |
| total | 171,246,294 | 97,292,958 | 43.19% |

Evidence file: `/home/lab/work/band-work/checks/live/mltune/http_trial_a8227c8/results.jsonl`
with per-run data dirs/logs under `.../http_trial_a8227c8/data/`.
Earlier identical run at `5e7f175`: `/home/lab/work/band-work/checks/live/mltune/http_trial/results.jsonl`
(its first line is a retained harness failure because system Python lacked httpx; rerun
with the challenge venv succeeded). Experiment notes: `../EXPERIMENTS.md`.

Unit tests on selected revision: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 tests/test_planning.py`
-> Ran 11 tests, OK. Delivery repo tree clean.

Decision: keep selected policy `weighted-net-target`; reject the more complex
expected-future variant B (higher loss on tuning seeds 2 and 3).
