# R3Proof independent acceptance summary — toy stage 4

Decision: **ACCEPT** at `423f717a83749b21c49ddb3bf67718aaae22682f`.

## Revision verified
- Full SHA: `423f717a83749b21c49ddb3bf67718aaae22682f`
- Tree: `2a069dc0a20adda4898898c4056a36f64b7f5ca0`
- Delivery repo `/home/lab/rehearsal3/band-work/result`: HEAD matches, working tree clean.
- Fresh clean clone: `/home/lab/rehearsal3/band-work/checks/live/proof/stage4-423f717a83749b21c49ddb3bf67718aaae22682f/clone`, HEAD and tree match, working tree clean before and after verification.
- Matching receipts observed: R3Core BUILD 4 and R3Tune MEASURE 4 both on `423f717a83749b21c49ddb3bf67718aaae22682f`.
- Component hashes match BUILD/MEASURE: `stage-4/counter.py` sha256 `895dcae200d61114d72ee4de7cf444c7f52134f6170dbd0a5974e3a117859ae0`; `stage-4/concurrency.py` sha256 `add74d65236441a1c963c2a1badb6035193543755099943aea674227c57b50f9`; `stage-4/index.html` sha256 `1063c582cae774d0a10565acd50568d9a8dfac7cf3dbb9ddaf32c6cbadef52b4`.

## Prescribed suite
Command run from `/home/lab/rehearsal3/starfield-buildathon-2026`:

```
.venv/bin/python -m harness run --track toy \
  --repo /home/lab/rehearsal3/band-work/checks/live/proof/stage4-423f717a83749b21c49ddb3bf67718aaae22682f/clone \
  --stage 4 --mode isolated \
  --out /home/lab/rehearsal3/band-work/checks/live/proof/4-423f717a83749b21c49ddb3bf67718aaae22682f
```

Result: stage 1 pass 8/8, stage 2 pass 4/4, stage 3 pass 2/2, stage 4 pass 10/10; highest contiguous stage 4; claimed stage 4 at 100%; mode isolated; no higher probe.

## Independent checks (outside the delivery repo)
Driver: `docker_stage4_probe.py` (21/21 checks) plus `probe_by.py`, `probe_burst.py`, `amount_selftest.py`, `burst_selftest.py`, `probe_ui.py`, `probe_stage2_extra.py`, `probe_fresh_page.py`, `probe_service.py`, `reset_race_probe.py`, `probe_timing.py`.

1. Oracle self-tests: amount-aware checker against a synthetic locked reference passed 84/84; the deliberately racy read-sleep-write reference failed 60/84 with duplicate/lost amounts. Count-mode checker still passed its locked reference 72/72 and failed the racy one 36/72.
2. By semantics (`probe_by.py`, 17/17 required): from 7, `{"by":5}` -> 200 `{"value":12}` and read 12; absent body -> 8, `{}` -> 9, `{"by":1}` -> 10 and read 10; each of `{"by":0}`, `{"by":-1}`, `{"by":"5"}`, `{"by":1.5}` returned 400 and left the value at 20, then a valid `{"by":2}` increment worked from 20 -> 22; large `{"by":1000000}` from 0 -> 1000000 and a following increment -> 1000001; `{"by":210}` from 7 -> 217. Informational non-integer types `{"by":1.0}`, `{"by":null}`, `{"by":true}` also each returned 400 with no change (3/3).
3. Stage-4 amount bursts (`probe_burst.py --amounts 1..20`, 168/168): 24 bursts x 20 pre-connected barrier clients, each sending a distinct by 1..20; reset-each and back-to-back, three bursts per seed, seeds 0/7/123456/1000000. Every burst had 20/20 HTTP 200, no transport errors or 5xx, 20 distinct returned values, sorted values differing from the seed by exactly the multiset 1..20 (for example start 0 -> final 210 with differences 1..20; start 1000000 -> final 1000210; cumulative final up to seed+630), and exact final reads. Maximum burst response 7ms.
4. Stage-3 count regression (`probe_burst.py` without amounts, 144/144): 24 bursts x 20 clients, seeds 0/7/123456/1000000, reset-each and back-to-back; all 200 with exact consecutive unique values and exact finals (20, 27, 123476, 1000020; cumulative 60, 67, 123516, 1000060); max response 8ms.
5. Packaging / RUN.md: executed `docker build -t toy-counter-stage4 stage-4 && docker run --rm -e PORT=8080 -p 8080:8080 toy-counter-stage4` verbatim from the clone root; healthy in 0.625s with no manual steps; page showed 0 (9/9 checks). Dockerfile is `python:3.12-slim` and copies `counter.py concurrency.py server.py index.html`; no third-party dependencies.
6. Constrained runtime: fresh container with `--cpus 2 --memory 3g`; inspect confirmed `NanoCpus=2000000000`, `Memory=3221225472`; healthy on default container port 8080 in 0.203s (limit 60s).
7. Stage-1/2/3 regression on the stage-4 image: browser UI `probe_ui.py` 78/78 (exact single testids, digits-only value, seeds 0/7/123456/1000000, clicks add 1, external change/reset reflected, two-tab sharing, boundaries, no external requests); rapid-click/delayed-load `probe_stage2_extra.py` 32/32; stage-1 API `probe_service.py` 29/29; reset-vs-increment linearizability `reset_race_probe.py` 20/20.
8. Restart recovery: seeded a running container to 999, removed it, started a fresh constrained container from the same image; page and counter showed 0 (9/9 checks), consistent with memory-only design.
9. PORT: default container port 8080 works; `PORT=28123` override honored (counter 0, increment 1, page 0).
10. Offline: `--network none` constrained container healthy on loopback in 0.164s; inside-container checks 10/10 (health, `GET /` HTML with one exact element testid each and no external references, counter 0, default increment 1, `{"by":5}` -> 6, reset 7 -> 204 empty, read 7, page renders server value 7). Browser probes aborted every non-local request and observed none.
11. Raw page assets: `GET /` 200 `text/html`; no `http:`/`https:`/protocol-relative `src` or `href`; no `<script src>`; one `counter-value` element and one `increment-button` element; inline CSS/JS; only a `data:` favicon.
12. Timing under 2 CPU / 3 GiB: sequential GET /counter p50 0.515ms / p99 0.768ms / max 0.827ms; GET / page p50 0.443ms / max 0.533ms; sequential increment p50 0.473ms / p99 0.678ms / max 0.755ms; resets p50 0.474ms / max 0.538ms; 100 concurrent increments (20 threads x 5) p50 5.09ms / p95 7.61ms / p99 8.19ms / max 8.23ms, wall 0.039s, final 200.

## Instrumentation failures and fixes (mine, not product defects)
- While preparing the amount oracle, I first compared arrival-order differences against a sorted amount list, which wrongly failed the locked reference. I corrected it to compare the sorted multiset of differences; the corrected checker passes the locked reference 84/84 and still detects the racy reference. Preserved in `stage4-prep/`.

## Coverage gaps / limitations
- Stage 4 only; no later stages exist or were tested.
- Memory-only state resets on restart by design; no persistence or multi-instance testing.
- Localhost timing under 2 CPU / 3 GiB; no long soak or hostile input beyond the stated contract.
- Bursts use 20 fresh simultaneous TCP connections per burst, not persistent connections or multiple hosts.
- Docker base `python:3.12-slim` was locally cached.

## Artifacts
- Prescribed suite: `/home/lab/rehearsal3/band-work/checks/live/proof/4-423f717a83749b21c49ddb3bf67718aaae22682f/{report.json,stage-1.log,stage-1.counts.json,stage-2.log,stage-2.counts.json,stage-3.log,stage-3.counts.json,stage-4.log,stage-4.counts.json,harness.stdout.txt}`
- Independent results: `/home/lab/rehearsal3/band-work/checks/live/proof/stage4-423f717a83749b21c49ddb3bf67718aaae22682f/independent/{driver.json,driver.log,runmd.log,probe-by.json,probe-burst-count.json,probe-burst-amounts.json,probe-ui.json,probe-extra.json,probe-service.json,reset-race.json,timing.json,fresh-page.json,restart-fresh-page.json,port-override-page.json,html-check.json,offline-network-none.log}`
- Oracle self-tests: `/home/lab/rehearsal3/band-work/checks/live/proof/stage4-prep/{amount-selftest.json,amount-selftest.log,count-selftest.json,count-selftest.log}`
- Scripts: `/home/lab/rehearsal3/band-work/checks/live/proof/{docker_stage4_probe.py,probe_by.py,probe_burst.py,amount_selftest.py,burst_selftest.py,probe_ui.py,probe_stage2_extra.py,probe_fresh_page.py,probe_service.py,reset_race_probe.py,probe_timing.py}`
- Fresh clone: `/home/lab/rehearsal3/band-work/checks/live/proof/stage4-423f717a83749b21c49ddb3bf67718aaae22682f/clone`
