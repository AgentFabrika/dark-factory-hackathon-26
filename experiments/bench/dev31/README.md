# Exposure development run · 15 December 2026

The first integrated revision was `d2d8e2b0e6a8af34f676fcb805060ef102adf95f`. Its [stage 1 source](stage-1) has Git tree ID `f97a61f4264dc813330661431e492f220c1b612d`. Starter revision was `4c87496`. We kept these research measurements outside the room. Keep earlier products, data, decisions and experimental code away from the competition agents.

## Stage 1 closed

The owner issued a single task at 20:40:50 Melbourne time. The first version exceeded one second under load. After the fix, the [BAND summary](../results/closure-bdebe6f.json) shows the first valid BUILD at 22:03:34, MEASURE at 22:17:55, ACCEPT at 22:26:24 and CLOSE at 22:26:32, all for `bdebe6f`. The three parts of the next task arrived between 22:26:34 and 22:26:37. The first stage took 1 hour, 45 minutes and 42 seconds to close.

- The [isolated summary](../results/isolated-bdebe6f.json) shows 8/8 stage 1 tests passed. The full report stayed in the room workspace.
- [Independent checks](../results/probes-bdebe6f.json) passed 922/922 across six groups. The final suite covered 690 behavior checks, 25 stress checks, 23 persistence checks, 24 volume checks, 72 cache invalidation checks and 88 concurrency checks. Group headings are excluded.
- `verify.py` rebuilds the source tree and compares report fields, event order and measurements. Summaries include SHA-256 digests of original reports. Verifying senders and messages requires authorized access to the private room history.

## HTTP on the same 12 worlds

Each world ran for 90 days. We averaged `round(100 × max(0, 1 − loss / baseline_loss), 1)` across worlds. Baseline losses come from the `fresh_http` group in the [72-row panel](../../ascent/Exposure-72.csv). These 12 worlds are now development data. Stage 1 alone cannot determine the competition score.

| Version | Score | Total loss | Requests | Slowest request |
|---|---:|---:|---:|---:|
| [First agent](../results/exposure-a8227c8-340001.jsonl) | 51.15 | 412,415,464 | 60,755 | 35.5 ms |
| [Dev 3.1](../results/exposure-d2d8e2b-340001.jsonl) | 41.01 | 497,934,865 | 58,439 | 56.6 ms |

Both services passed 12/12 state audits using the same client and a fresh connection per request. Dev 3.1 regressed on every world. The largest drop was 13.7 points on 340009 and the smallest was 6.6 on 340003.

## Separate ranking from version selection

The [first planner](stage-1/exposure/planner.py) arrived in `eee2730`. It looked ahead 90 days when choosing a version, ranked updates by the cost of waiting until the next maintenance window and kept the first eligible version on equal risk. [Offline losses](../results/factorial-eee2730.csv) matched HTTP results for both the original policy and the earlier agent on all 12 worlds.

| Ranking horizon | Version horizon | Tie winner | Score |
|---|---:|---|---:|
| Next window | 90 days | Older | 41.01 |
| Next window | 1 day | Older | 41.00 |
| 90 days | 90 days | Older | 44.90 |
| 1 day | 1 day | Older | 47.98 |
| Next window | 90 days | Newer | 44.76 |
| 1 day | 1 day | Newer | 51.15 |

We froze the choices before testing [12 fresh worlds](../results/holdout-d2d8e2b.csv). Dev 3.1 averaged 38.48. One-day ranking with newer versions winning ties scored 49.11, winning 12/12 by 8.4 to 14.6 points. Loss matched the earlier agent on every world. This experiment isolates the planner. Network, storage and deadlines need HTTP tests. We did not send changes into the room.

## Isolate transport latency

Over a persistent connection the median of [50 health requests](../results/health-d2d8e2b.jsonl) was about 41 ms. The [single-change copy](../results/health-nodelay.jsonl) measured 0.42–0.45 ms with the same model and planner. Across [three paired worlds](../results/transport-d2d8e2b.csv), sequential time fell from 594.313 to 30.770 seconds. Both versions made 14,576 requests and produced identical losses and state audit results. The 19.3× ratio applies to this persistent-connection experiment on this host.

## Reproduce

Start at the repository root with Python 3.12. The first Python command reads saved records. The next two run offline simulations. The temporary tie-breaking change disappears when the process exits.

```bash
cd experiments/bench
python3 -B compare_exposure.py results/exposure-d2d8e2b-340001.jsonl
python3 -B dev31/diagnose.py {340001..340012}
python3 -B dev31/diagnose.py --holdout {761291..761302}
```

The HTTP test needs Docker, Bash and GNU timeout. The [runner](http-trial) records the measured image ID. You can use a compatible image tag on another host. Each world starts a fresh server. The client and application run read-only without external access and share only local networking.

```bash
# Run from experiments/bench
tmp=$(mktemp -d)
cp -R judge "$tmp/judge"
python3 -m pip install --target "$tmp/judge" httpx==0.28.1
export JUDGE_DIR="$tmp/judge" PYTHON_IMAGE=python:3.12-slim
bash dev31/http-trial --probe
for s in {340001..340012}; do bash dev31/http-trial "$s"; done > "$tmp/trials.jsonl"
python3 -B compare_exposure.py "$tmp/trials.jsonl"

cp -R dev31/stage-1 "$tmp/fast"
sed -i '/^class Handler(BaseHTTPRequestHandler):/a\    disable_nagle_algorithm = True' "$tmp/fast/exposure/server.py"
APP_DIR="$tmp/fast" bash dev31/http-trial --probe
for s in 340001 340003 340009; do
  time CLOSE=0 bash dev31/http-trial "$s"
  time CLOSE=0 APP_DIR="$tmp/fast" bash dev31/http-trial "$s"
done
```

Missing or duplicate worlds stop the comparison. The comparator assigns zero to a failed world, missing audit or late response and exits with an error. Remove the temporary directory after collecting results.

## Fix after review · bdebe6f

The original isolated suite passed 8/8. At full volume the reviewer saw 21 of 50 concurrent summary requests exceed one second. The developer made the [change](bdebe6f.patch) inside the room. Previously each summary built a dictionary for every open exposure and every page sorted the list again. The new service caches summaries and sorted results, then invalidates both on state changes. All 29 product tests passed, including the agent's new test.

Outside the room we compared both versions under the same resource limits. The [load test](burst.py) creates 20 teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories and 54,000 open exposures. It runs three batches of 50 summary reads, then three batches of 25 summary and 25 list reads. The final 50 mixed reads follow a write advancing to day 179. Checks cover risk, overdue counts, list consistency and initial state after reset.

| Group | [Before](../results/burst-d2d8e2b.jsonl) · ≥1 s | [After](../results/burst-bdebe6f.jsonl) · ≥1 s | Slowest before → after |
|---|---:|---:|---:|
| Summary | 74/150 | 0/150 | 1,965.8 → 13.1 ms |
| Mixed | 22/150 | 0/150 | 1,120.5 → 19.6 ms |
| After write | 7/50 | 0/50 | 1,144.1 → 33.6 ms |

Replaying [12 HTTP worlds](../results/exposure-bdebe6f-340001.jsonl) preserved every loss and request count. The mean score stayed at 41.01. These measurements cover high-volume reads. Other distributions and write-heavy workloads need separate tests.

Rebuild the second tree in a temporary directory. The patch has no context lines, so check the Git tree ID before and after applying it. The resulting revision is `bdebe6f939d089fe8199e8f655bd9b698479bff3`.

```bash
# Run from experiments/bench
(
  set -eu
  work=$(mktemp -d)
  cp -R dev31/stage-1 "$work/"
  git -C "$work" init -q
  git -C "$work" add stage-1
  test "$(git -C "$work" write-tree --prefix=stage-1/)" = f97a61f4264dc813330661431e492f220c1b612d
  git -C "$work" apply --index --unidiff-zero "$PWD/dev31/bdebe6f.patch"
  test "$(git -C "$work" write-tree --prefix=stage-1/)" = 80a6e23cd0bdbe304e9d30498ffdd9eaac986d0e
  export PYTHON_IMAGE=python:3.12-slim
  bash dev31/http-trial --burst
  APP_DIR="$work/stage-1" bash dev31/http-trial --burst
)
```
