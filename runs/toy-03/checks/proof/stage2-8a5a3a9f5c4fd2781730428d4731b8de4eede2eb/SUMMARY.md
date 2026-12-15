# R3Proof independent acceptance summary — toy stage 2

Decision: **ACCEPT** at `8a5a3a9f5c4fd2781730428d4731b8de4eede2eb`.

## Revision verified
- Full SHA: `8a5a3a9f5c4fd2781730428d4731b8de4eede2eb`
- Tree: `85e314f3735d7568dc5d9ffb875a2a35aa96caa4`
- Delivery repo `/home/lab/rehearsal3/band-work/result`: HEAD matches, working tree clean.
- Fresh clean clone: `/home/lab/rehearsal3/band-work/checks/live/proof/stage2-8a5a3a9f5c4fd2781730428d4731b8de4eede2eb/clone`, HEAD and tree match, working tree clean before and after verification.
- Component hashes match BUILD/MEASURE: `stage-2/counter.py` sha256 `a5fc2f8726ce04cc85c73a6fe33f6134f5c9bbd82b89dad2a98be0a22db2b0a6` (also identical to frozen stage-1 component); `stage-2/index.html` sha256 `1063c582cae774d0a10565acd50568d9a8dfac7cf3dbb9ddaf32c6cbadef52b4`.
- Matching receipts observed: R3Core BUILD 2 and R3Tune MEASURE 2 both on `8a5a3a9f5c4fd2781730428d4731b8de4eede2eb`.

## Prescribed suite
Command run from `/home/lab/rehearsal3/starfield-buildathon-2026`:

```
.venv/bin/python -m harness run --track toy \
  --repo /home/lab/rehearsal3/band-work/checks/live/proof/stage2-8a5a3a9f5c4fd2781730428d4731b8de4eede2eb/clone \
  --stage 2 --mode isolated \
  --out /home/lab/rehearsal3/band-work/checks/live/proof/2-8a5a3a9f5c4fd2781730428d4731b8de4eede2eb
```

Result: `stage 1: pass` (8/8) and `stage 2: pass` (4/4); highest contiguous stage 2; claimed stage 2 at 100%; mode isolated; revision `8a5a3a9f5c4fd2781730428d4731b8de4eede2eb`.

## Independent checks (outside the delivery repo)
Driver: `docker_stage2_probe.py` (17/17 checks) plus `probe_ui.py`, `probe_stage2_extra.py`, `probe_fresh_page.py`, `probe_service.py`, `reset_race_probe.py`, `probe_timing.py`.

1. Packaging / RUN.md: executed `docker build -t toy-counter-stage2 stage-2 && docker run --rm -e PORT=8080 -p 8080:8080 toy-counter-stage2` verbatim from the clone root; healthy in 0.619s with no manual steps; page showed 0 (9/9 checks). Dockerfile is `python:3.12-slim`, copies only `counter.py server.py index.html`, no third-party dependencies.
2. Constrained runtime: fresh container with `--cpus 2 --memory 3g`; inspect confirmed `NanoCpus=2000000000`, `Memory=3221225472`; healthy on default container port 8080 in 0.202s (limit 60s).
3. Browser UI (`probe_ui.py`, 78/78): exactly one visible `counter-value` and one `increment-button` (button element); value text digits only; load performs `GET /counter`; seeds/loads 0, 7, 123456, 1000000; single clicks return and display 8 then 9 with server 9; click after an external increment/reset displays the returned new value (not stale loaded+1); reload after external increment/reset shows current server value; two independent pages share the server on load/reload and each other's increments; repeated resets reflected after reload; boundary 0 -> 1 and 1000000 -> 1000001 (and 1000002); no external/CDN requests and no failed requests during the whole run.
4. Claimed early-click improvement (`probe_stage2_extra.py`, 32/32): with the real page and real server, the initial `GET /counter` response held while a stale snapshot was captured, a click started `POST /counter/increment` while the load GET was still pending (0.033s, returned 8), displayed 8, and the late stale load value 7 did not overwrite it; two early clicks behaved the same (0.059s, 2 POSTs, final display/server 32, stale 30 ignored). Three synchronous rapid clicks from 7 produced exactly three POSTs, displayed 10, server 10, then a further click returned and displayed 11.
5. Stage-1 API retained on the stage-2 image (`probe_service.py`, 29/29): health JSON; initial 0; read non-mutation; increments empty body and `{}`; reset 7 -> 204 empty and synchronous read; 7 -> 8 -> 9; repeated resets 0/1000000/123456; increment past 1000000 -> 1000001; 64 concurrent increments return distinct contiguous 101..164 and final 164; reset 5 plus 20 increments -> 6..25 and final 25; reset 777 synchronous; final reset 0.
6. Concurrent reset-vs-increment linearizability (`reset_race_probe.py`, 20/20): four rounds x 48 racing increments plus one reset; observations valid as one reset linearization each round (mixed split points), final GET matched; follow-up reset synchronous; reset within 10s.
7. Restart recovery: seeded a running container to 999, removed it, started a fresh constrained container from the same image; page showed 0 (9/9 checks), consistent with memory-only design.
8. PORT: default container port 8080 works; `PORT=28123` override honored (counter 0, increment 1, page 0).
9. Offline: `--network none` constrained container healthy on loopback in 0.181s; inside-container checks 9/9 (health, `GET /` HTML with one exact element testid each and no external references, counter 0, increment 1, reset 7 -> 204 empty, read 7, page renders server value 7). Browser probes additionally aborted every non-local request and observed none.
10. Raw page assets: `GET /` 200 `text/html`; no `http:`/`https:`/protocol-relative `src` or `href`; no `<script src>`; one `counter-value` element and one `increment-button` element; only a `data:` favicon. Page CSS/JS are inline.
11. Timing under 2 CPU / 3 GiB: sequential GET /counter p50 0.454ms / p99 0.534ms / max 0.561ms; GET / page p50 0.449ms / max 0.535ms; sequential increment p50 0.449ms / p99 0.506ms / max 0.530ms; resets p50 0.464ms / max 0.513ms; 20 threads x 5 increments (100 requests) p50 2.364ms / p95 1044.0ms / p99 1251.7ms / max 1253.0ms (within the 5s normal-request limit), wall 1.272s, final 200.

## Instrumentation failures and fixes (mine, not product defects)
- First driver run: the stage-1 API probe ran after browser probes had left the shared counter at 32, so its initial-0 checks failed. Fixed by resetting to 0 immediately before that probe; preserved as `independent-instrumentation-fail1/`.
- First raw-HTML check counted `data-testid` occurrences including the JS selector strings, so it reported 2 elements. Fixed to count element markup only; preserved in the same failure directory.
- No product defect was observed.

## Coverage gaps / limitations
- Stage 2 only; higher stages and any later features were not required or tested.
- Memory-only state resets on restart by design; no persistence or multi-instance testing.
- Localhost timing under 2 CPU / 3 GiB; no long soak, hostile input beyond the stated contract, or real WAN shaping. The delayed-load early-click test used browser request interception to hold the initial GET, not container network shaping.
- The ~1.25s high-concurrency tail (20 threads x 5) was not root-caused, but every request stayed within the 5s limit.
- Docker base `python:3.12-slim` was locally cached.

## Artifacts
- Prescribed suite: `/home/lab/rehearsal3/band-work/checks/live/proof/2-8a5a3a9f5c4fd2781730428d4731b8de4eede2eb/{report.json,stage-1.log,stage-1.counts.json,stage-2.log,stage-2.counts.json,harness.stdout.txt}`
- Independent results: `/home/lab/rehearsal3/band-work/checks/live/proof/stage2-8a5a3a9f5c4fd2781730428d4731b8de4eede2eb/independent/{driver.json,driver.log,driver.stdout.txt,runmd.log,probe-ui.json,probe-extra.json,probe-service.json,reset-race.json,timing.json,fresh-page.json,restart-fresh-page.json,port-override-page.json,html-check.json,offline-network-none.log}`
- Instrumentation failure history: `/home/lab/rehearsal3/band-work/checks/live/proof/stage2-8a5a3a9f5c4fd2781730428d4731b8de4eede2eb/independent-instrumentation-fail1/`
- Scripts: `/home/lab/rehearsal3/band-work/checks/live/proof/{docker_stage2_probe.py,probe_ui.py,probe_stage2_extra.py,probe_fresh_page.py,probe_service.py,reset_race_probe.py,probe_timing.py}`
- Fresh clone: `/home/lab/rehearsal3/band-work/checks/live/proof/stage2-8a5a3a9f5c4fd2781730428d4731b8de4eede2eb/clone`
