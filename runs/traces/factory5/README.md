# Factory5 run records · 17 December 2026

The operator in these reports is the coordinating assistant. These are local DeepSeek V4.1 Flash experiments with a text relay. The relay ran commands, transferred files and executed checks. Each row below answers a different question. The nine BAND rooms in the [parent archive](../README.md) are separate.

| Run | Start here | What happened |
|---|---|---|
| Cachet, two stages | [Runner log](cachet/run.log) · [Stage 1](cachet/stage-1-ledger.json) · [Stage 2](cachet/stage-2-ledger.json) · [Per-episode replay](cachet/replay.csv) | The optimizer improved the first stage. In stage 2 it implemented the reference walk. The evaluator accepted equal cost. |
| Exposure from an empty project | [Progress and builds](cold-start/) · [Ledger](cold-start/ledger.json) · [First attempts](cold-start/first-attempt.log) · [Builder retry](cold-start/builder-retry.log) · [Planner output](cold-start/retried-planner.py) | The initial recovery stopped before a build. The assisted continuation passed all four stages. The first stage 3 build timed out. [Read the final comparison](../../../experiments/bench/reports/Factory5-Exposure.md). |
| Exposure on prebuilt code | [Stage decisions](exposure/decisions.json) · [Five roles](exposure/five-role-records.json) · [Four roles](exposure/four-role-records.json) · [Instructions](exposure/relay-instructions.txt) · [Paired replay](exposure/paired-replay.csv) | The relay supplied the same code and different decision criteria. The five-role review requested a repair at stage 4. |
| Synthetic message order | [Proposals](handoffs/reviews.json) · [Outcomes](handoffs/synthetic-results.json) | Fifteen constructed histories test a stricter local expectation. They do not count incidents in a live room. |

[Cachet analysis](../../../experiments/bench/reports/Factory5-Cachet.md) · [Exposure analysis](../../../experiments/bench/reports/Exposure-39.md) · [Handoff analysis](../../../experiments/bench/reports/Factory5-Handoffs.md)

## Reading the evidence

- The ledgers decode the original message bodies into JSON. Times record submission to the relay. On resume a cached response can appear later than its original generation. Turn files retain completion times, model names, input and raw receipt digests, and final responses or source hashes. Source hashes include the final newline.
- Logs retain operational events. Stack traces, local paths, credentials, personal messages, internal reasoning and private test inputs are excluded. ISO timestamps with +00:00 are UTC. Bare clock times in Cachet and the shared Exposure run use Melbourne time (UTC+11). The cold-start ledger and recovery actions use UTC. The initial model timing lines use Melbourne time.
- Build IDs refer to the individual result repositories. A contract describes an intention. Check the measurement files for executed work. The field closed_at in the shared-run summary records when a decision was saved, even for FIX.
- The [Factory5 source snapshot](https://github.com/atacolak/dark-factory/tree/50305e7b32c1c85d09b56c505896b66611114fdd/factory5) supplies the handoff logic and Cachet specification. The local relay changes execution and model assignments. These records cannot establish native BAND behavior.

[Follow-up · 18 December · native BAND room with five fresh sessions](native-2026-12-18/README.md)
