# Development bench: estimated Exposure scores

Raw output of `tools/compare/score.py score` for four builds of the service, on the same 13 development quarters: 3 each for stages 1 and 2, 3 for stage 3 (one per profile: standard, shared, staggered), 4 for stage 4 (adding interrupted). The seeds were drawn by the team before scoring and are not in this repository; the judges' held quarters are different.

- `dev-run8-N.json`: this repository's `stage-N/` (run8, the submitted run). Scored 21 December 2026.
- `dev-ata313-N.json`: the team's alternative four-seat factory, version 3.13. Scored 21 December 2026, right after run8, on the same machine.
- `dev-run4-N.json`, `dev-run5-N.json`: earlier runs of this factory (development runs, not submitted). Scored 20 December 2026.

Method: each stage folder built as a container and run with `--cpus 2 --memory 3g`, one at a time. `start_loss` comes from one shared build of the stage's starting policy. Quarter score = `100 × (start_loss − loss) / start_loss`, 0 if the quarter broke a rule, answered after 1 s or misreported; stage score = mean of its quarters. The organizers' cap and the scaling by check pass rate are not applied. Slowest-request times vary by about 0.4 s between scoring sessions on the same machine.
