# Exposure · development room 3.3 · stage 2

16 December 2026. We tested revision `ea10a55` outside the room before the first handoff. The [service snapshot](service) contains only the seven Python files needed to run the server. [Results](results.json) include Git object IDs, full revisions and raw measurements. We sent no findings or solutions to the room. These measurements establish neither stage acceptance nor a competition score.

## Separate isolated reports

The [two-room summary](isolated.json) records full revisions, stages and test counts. Room 3.3 passed 8 earlier checks and 12 new ones at `ac6db54`. Room 3.4 passed 8 stage 1 checks at `a06fe2a`. Both rooms had only posted `BUILD` for those revisions when we captured this snapshot. Later decisions may be absent.

## What we measured

- **Decision quality.** The [local runner](judge/panel.py) implements the published ordering, maintenance and shared-capacity rules for the baseline. It uses the simulator's reported state. The candidate runs over HTTP and goes through the published `World.play()` and `audit()`. For each scenario, calculate the percentage reduction in loss, clamp it at zero and round to one decimal place. Average those scores.
- **Elapsed time.** Measure from the start of day one after reset through the final audit. Exclude baseline computation. Server and client ran on the same host in separate containers without external networking, each limited to 2 CPUs and 2 GiB. The judges' machines may differ.
- **Dashboard.** The [browser test](judge/browser.cjs) uses synthetic data and needs no real session credentials. Its last check applies a temporary browser-only style. The service and snapshot stay unchanged.

## Results

On seed `735201`, both versions made 6,167 calls, incurred 19,024,797 loss and scored 69.6. The original server took 265.72 seconds. Setting only `disable_nagle_algorithm = True` in the Python request handler brought that to 16.51 seconds. Repeats took 16.84 and 16.16 seconds. The first pair showed a 16.1× speedup, about 40 ms saved per request. This comparison covers one revision and one world.

The original six-world run exceeded its 450-second overall budget after 77 days of world two. We kept the incomplete run unscored. Only the first world has paired results. An overall timeout does not establish that any individual request timed out.

The modified copy completed 6 × 90 days and 36,173 calls on seeds 735201–735206. All six audits passed. It averaged 60.68 points and 15.67 seconds per world. Stage 1 uses different ecosystem and capacity rules, so compare within this set.

## Browser checks

Chromium replayed the first 12 days of seed `735207`. We tested invalid login, successful login, refresh and another invalid login. Five summary values and 50 records in each of five views matched the API. We saw no external requests or JavaScript errors. The original rows lacked column headings. Short data fit the page.

| Viewport | Overflow with valid 64-character names and IDs | Overflow with temporary wrapping |
|---|---:|---:|
| 1,366 px | 0 px | 0 px |
| 768 px | 482 px | 0 px |
| 390 px | 860 px | 0 px |
| 360 px | 890 px | 0 px |

We repeated the measurements at `ac6db54`. Only the login field type changed between revisions. The temporary style wrapped long strings and placed the first two fields on separate lines on narrow screens. Status stayed visible at all four widths. Further review would be needed to establish overall readability or final product quality.

## Replay

Use Linux, Docker, Python 3.12 and dedicated read-only dependency directories. `world_1.py` and `world_2.py` come from organizer revision `4c87496`. See the [license](../../LICENSE). Clients share the service's network namespace and use local test data only. Keep them away from active rooms in the guest.

```sh
export HTTPX_DIR="$(mktemp -d)"
chmod 755 "$HTTPX_DIR"
python3 -m pip install --target "$HTTPX_DIR" 'httpx==0.28.1'
export PY_IMAGE=python:3.12-slim
./replay original 735201
./replay nodelay 735201 735202 735203 735204 735205 735206
# Use matching Playwright and playwright-core versions with Chromium 1223 and Node.
export CHROME_IMAGE=mcr.microsoft.com/playwright:v1.60.0-noble
pw_tmp="$(mktemp -d)"
npm install --prefix "$pw_tmp" --no-save --package-lock=false playwright-core@1.60.0
export PW_CORE="$pw_tmp/node_modules/playwright-core"
./replay browser 735207
```

Image tags can change. The measured local image IDs were `dd29372629ee` for Python and `83192064c751` for Playwright. Allow enough time to replay the original panel, for example `TIMEOUT=2400 ./replay original 735201 735202 735203 735204 735205 735206`. The default budget is 450 seconds.
