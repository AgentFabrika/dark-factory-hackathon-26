# Exposure · stage 3 evaluation on fresh inputs

16 December 2026 · development room 3.3 · operator replay outside BAND

We froze revision `1ed42aaa40b12e5529a9d35bca4ee35d56a523d1` before drawing one seed per public profile. The room had already closed stage 3 and could not see these runs. Agents had access to the public simulator and some opened sample tests during development. This evaluates new inputs from a familiar generator. It cannot rule out overfitting to that generator or predict the judges' hidden scenarios.

## Results

| Profile | Baseline loss | Service loss | Raw score | Calls | Slowest call | Audit |
|---|---:|---:|---:|---:|---:|---|
| Standard | 288,820,150 | 86,757,557 | 70.0 | 9,364 | 166.66 ms | Pass |
| Shared | 298,179,721 | 143,499,770 | 51.9 | 9,290 | 836.09 ms | Pass |
| Staggered | 310,714,676 | 77,357,207 | 75.1 | 9,178 | 153.43 ms | Pass |

The three local scores average **65.7**. The shared profile had the smallest reduction in loss and the slowest response. With one seed per profile we cannot separate profile effects from seed variation. [Recorded results](results.json) include the timings and revision. The original room's earlier stage 3 measurement had no paired starting-policy losses. This later replay supplements that record without changing it.

The [service snapshot](service) contains the original runtime files only. The Git tree for `exposure/` is `7bdb1687463c4ef231f020efbe9284b80f366e9d` and the Git blob for `app.py` is `347f18230991a89339667ac1e569a4e5b8585d38`. The full stage directory in the source repository had tree ID `c05129f337da6d3964dd582c850e8560429a265c`.

[The client](judge/panel.py) used the published HTTP interface and default end-of-run audit. Each world had 90 days, 200 deployments, eight teams, 60 packages and 400 advisories before profile-specific additions. Each service and client ran in separate containers with no external network, 2 CPUs and 3 GiB each. The three pairs ran concurrently on the same host, so latency can vary. The service used temporary in-memory storage. These timings do not measure crash recovery.

[The baseline](judge/reference.py) is our implementation of the written starting policy. It tries single upgrades in priority order, then uses breadth-first search to find a smallest valid group when no single upgrade fits. We use the simulator's plan checks and loss accounting. We do not have the judges' reference losses. A tie between minimal groups could produce different outcomes. The local raw score is the percentage reduction in loss, floored at zero and rounded to one decimal per world before averaging. A failed audit scores zero. No official ceiling, suite multiplier or cross-stage weighting is applied.

## Replay locally

Use Linux, Bash and Docker. Install the HTTP client into a dedicated readable directory. The [runner](replay) starts a temporary server for each candidate. The commands below run sequentially for convenience. The original Python image ID began with `dd29372629ee`.

```bash
export HTTPX_DIR="$(mktemp -d)"
chmod 755 "$HTTPX_DIR"
python3 -m pip install --target "$HTTPX_DIR" httpx==0.28.1
./replay reference
while read -r seed profile; do
  ./replay "$seed" "$profile" </dev/null
done < cases
```

Use the [recorded inputs](cases) for reproduction only. Choose fresh inputs after freezing any future revision. Simulator files [world_1.py](../../judge/world_1.py), [world_2.py](../stage2/judge/world_2.py) and [world_3.py](judge/world_3.py) come from [organizer revision 4c87496](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1). See the [Apache 2.0 license](../../LICENSE).
