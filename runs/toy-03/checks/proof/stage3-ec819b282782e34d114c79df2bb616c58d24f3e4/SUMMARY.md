# R3Proof independent acceptance summary — toy stage 3

Decision: **ACCEPT** at `ec819b282782e34d114c79df2bb616c58d24f3e4`.

## Revision verified
- Full SHA: `ec819b282782e34d114c79df2bb616c58d24f3e4`
- Tree: `ff41da177514e237f484ad7729e7999d0745bd87`
- Delivery repo `/home/lab/rehearsal3/band-work/result`: HEAD matches, working tree clean.
- Fresh clean clone: `/home/lab/rehearsal3/band-work/checks/live/proof/stage3-ec819b282782e34d114c79df2bb616c58d24f3e4/clone`, HEAD and tree match, working tree clean before and after verification.
- Matching receipts observed: R3Core BUILD 3 and R3Tune MEASURE 3 both on `ec819b282782e34d114c79df2bb616c58d24f3e4`; the earlier BUILD 3 at `607880e` was superseded before measurement.
- Component hashes match BUILD/MEASURE: `stage-3/counter.py` sha256 `a5fc2f8726ce04cc85c73a6fe33f6134f5c9bbd82b89dad2a98be0a22db2b0a6`; `stage-3/concurrency.py` sha256 `add74d65236441a1c963c2a1badb6035193543755099943aea674227c57b50f9`; `stage-3/index.html` sha256 `1063c582cae774d0a10565acd50568d9a8dfac7cf3dbb9ddaf32c6cbadef52b4`.

## Prescribed suite
Command run from `/home/lab/rehearsal3/starfield-buildathon-2026`:

```
.venv/bin/python -m harness run --track toy \
  --repo /home/lab/rehearsal3/band-work/checks/live/proof/stage3-ec819b282782e34d114c79df2bb616c58d24f3e4/clone \
  --stage 3 --mode isolated \
  --out /home/lab/rehearsal3/band-work/checks/live/proof/3-ec819b282782e34d114c79df2bb616c58d24f3e4
```

Result: `stage 1: pass` (8/8), `stage 2: pass` (4/4), `stage 3: pass` (2/2); highest contiguous stage 3; claimed stage 3 at 100%; mode isolated. The stage-4 probe failure is a higher-stage probe and was ignored for stage-3 acceptance.

## Independent checks (outside the delivery repo)
Driver: `docker_stage3_probe.py` (19/19 checks) plus `probe_burst.py`, `burst_selftest.py`, `probe_ui.py`, `probe_stage2_extra.py`, `probe_fresh_page.py`, `probe_service.py`, `reset_race_probe.py`, `probe_timing.py`.

1. Burst oracle self-test (`burst_selftest.py`): a synthetic locked reference passed 72/72 burst checks; a deliberately racy read-sleep-write reference failed 36/72 with duplicate values and lost increments, so the checker detects lost updates before it is used on the product.
2. Core stage-3 bursts (`probe_burst.py`, 144/144): 24 bursts x 20 pre-connected clients released by a barrier = 480 increments. Modes: reset-before-each-burst and back-to-back, three bursts per seed, seeds 0, 7, 123456 and 1000000. Every burst had 20/20 HTTP 200 responses, no transport errors or 5xx, JSON integer values exactly the contiguous window (for example 8..27 from seed 7; 1000001..1000020 from seed 1000000), no duplicates or gaps, and the final GET matched exactly (20, 27, 123476, 1000020; cumulative 60, 67, 123516, 1000060). Max burst response time 7ms.
3. Packaging / RUN.md: executed `docker build -t toy-counter-stage3 stage-3 && docker run --rm -e PORT=8080 -p 8080:8080 toy-counter-stage3` verbatim from the clone root; healthy in 0.627s with no manual steps; page showed 0 (9/9 checks). Dockerfile is `python:3.12-slim` and copies `counter.py concurrency.py server.py index.html`; no third-party dependencies.
4. Constrained runtime: fresh container with `--cpus 2 --memory 3g`; inspect confirmed `NanoCpus=2000000000`, `Memory=3221225472`; healthy on default container port 8080 in 0.202s (limit 60s).
5. Stage-1/2 regression on the stage-3 image: browser UI `probe_ui.py` 78/78 (exact single testids, digits-only value, seeds 0/7/123456/1000000, clicks 7->8->9, external change/reset reflected, two-tab sharing, boundaries 1000000->1000001, no external requests); rapid-click/delayed-load `probe_stage2_extra.py` 32/32; stage-1 API `probe_service.py` 29/29; reset-vs-increment linearizability `reset_race_probe.py` 20/20.
6. Restart recovery: seeded a running container to 999, removed it, started a fresh constrained container from the same image; page and counter showed 0 (9/9 checks), consistent with memory-only design.
7. PORT: default container port 8080 works; `PORT=28123` override honored (counter 0, increment 1, page 0).
8. Offline: `--network none` constrained container healthy on loopback in 0.177s; inside-container checks 9/9 (health, `GET /` HTML with one exact element testid each and no external references, counter 0, increment 1, reset 7 -> 204 empty, read 7, page renders server value 7). Browser probes aborted every non-local request and observed none.
9. Raw page assets: `GET /` 200 `text/html`; no `http:`/`https:`/protocol-relative `src` or `href`; no `<script src>`; one `counter-value` element and one `increment-button` element; inline CSS/JS; only a `data:` favicon.
10. Timing under 2 CPU / 3 GiB: sequential GET /counter p50 0.438ms / p99 0.645ms / max 0.733ms; GET / page p50 0.479ms / max 0.567ms; sequential increment p50 0.456ms / p99 0.589ms / max 0.850ms; resets p50 0.428ms / max 0.443ms; 100 concurrent increments (20 threads x 5) p50 4.61ms / p95 8.51ms / p99 9.87ms / max 10.60ms, wall 0.042s, final 200.

## Instrumentation failures and fixes (mine, not product defects)
- No product defect was observed and no instrumentation failure affected the final stage-3 results. The burst oracle was self-tested against a locked and a deliberately racy reference before product use; self-test evidence is preserved in `stage3-prep/`.

## Coverage gaps / limitations
- Stage 3 only; higher stages were not required or tested.
- Memory-only state resets on restart by design; no persistence or multi-instance testing.
- Localhost timing under 2 CPU / 3 GiB; no long soak or hostile input beyond the stated contract.
- Bursts use 20 fresh simultaneous TCP connections per burst, not persistent connections or multiple hosts.
- Docker base `python:3.12-slim` was locally cached.

## Artifacts
- Prescribed suite: `/home/lab/rehearsal3/band-work/checks/live/proof/3-ec819b282782e34d114c79df2bb616c58d24f3e4/{report.json,stage-1.log,stage-1.counts.json,stage-2.log,stage-2.counts.json,stage-3.log,stage-3.counts.json,stage-4.log,harness.stdout.txt}`
- Independent results: `/home/lab/rehearsal3/band-work/checks/live/proof/stage3-ec819b282782e34d114c79df2bb616c58d24f3e4/independent/{driver.json,driver.log,runmd.log,probe-burst.json,probe-burst.log,probe-ui.json,probe-extra.json,probe-service.json,reset-race.json,timing.json,fresh-page.json,restart-fresh-page.json,port-override-page.json,html-check.json,offline-network-none.log}`
- Oracle self-test: `/home/lab/rehearsal3/band-work/checks/live/proof/stage3-prep/{burst-selftest.json,burst-selftest.log}`
- Scripts: `/home/lab/rehearsal3/band-work/checks/live/proof/{docker_stage3_probe.py,probe_burst.py,burst_selftest.py,probe_ui.py,probe_stage2_extra.py,probe_fresh_page.py,probe_service.py,reset_race_probe.py,probe_timing.py}`
- Fresh clone: `/home/lab/rehearsal3/band-work/checks/live/proof/stage3-ec819b282782e34d114c79df2bb616c58d24f3e4/clone`
