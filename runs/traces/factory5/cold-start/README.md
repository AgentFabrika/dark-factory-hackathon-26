# Exposure from an empty project

This local Factory5 attempt started without another implementation. After the original builder failed, the operator changed the work split and contributed application code. Treat subsequent builds as **assisted**. The [shared-code review](../exposure/decisions.json) belongs to another experiment.

[Stage ledger](ledger.json) · [Initial role outputs](initial-turns.json) · [Original contracts](initial-ledger.json)

## Run record

Each row records one submission. Loss sums the 90-day runs listed in its receipt. A lower value is better. Compare columns within one row. The number and type of workloads change by stage. The external and switch columns run separate reference code on the same service.

| Stage | Revision and evidence | Checks | Service | External | Switch | Verifier / Evaluator | Outcome |
|---|---|---:|---:|---:|---:|---|---|
| 1 | [cec05b61](stage-1/cec05b61.json) | — | — | — | — | — | packaging failure |
| 1 | [8305ffd6](stage-1/8305ffd6.json) | 8/8 | 40,925,170 | 63,930,983 | 63,930,983 | REJECT / PASS | FIX |
| 1 | [3aa0f85d](stage-1/3aa0f85d.json) | 8/8 | 40,925,170 | 63,930,983 | 63,930,983 | ACCEPT / PASS | passed |

- Stage 1 · [model turns](stage-1/turns.json) · [relay events](stage-1/relay.json) · [latest submission](stage-1/source/) · [external reference](stage-1/reference.py)

## Stage 1

| Evidence | Observation |
|---|---|
| [Original generation](first-attempt.log) · [Planner fragment](partial-planner.txt) | The optimizer emitted a syntactically valid fragment with no callable planner. The builder did not deliver the service. |
| [Planner retry](planner-retry.log) · [Builder retry](builder-retry.log) | The optimizer delivered a [replacement](retried-planner.py). The builder hit its length limit twice with zero output tokens. The recovery process exited on 17 December 2026 at 11:02:45 UTC. |
| [Split turns](stage-1/turns.json) | The operator specified the data representation and function boundaries. The builder generated helpers, reset, validation, reads, writes, dispatch and a storage candidate. The operator supplied the HTTP server, journal, stale-time and path checks, response copies and integration. The generated storage candidate arrived after integration and was unused. |
| [cec05b61](stage-1/cec05b61.json) | The operator corrected the runner’s bundle path. The non-root user then lacked read access to the packaged files. This build never received a complete evaluation. |
| [8305ffd6](stage-1/8305ffd6.json) | The operator set file ownership during the image build and enabled TCP_NODELAY. Eight isolated checks passed. One 90-day simulation completed with loss 40,925,170 against 63,930,983 on both reference paths. |
| [3aa0f85d](stage-1/3aa0f85d.json) | The verifier caught a missing path ID check in the operator's assembly. The operator restored the model's original check. Both roles approved the new revision after fresh measurements. |

The full-source reviewer exhausted its output budget once, then returned a rejection on retry. For the repair, the verifier saw isolated counts and an excerpt of dispatch and storage. Later reviews also use stage-specific excerpts. Reviews are limited to the supplied evidence. The operator executed checks and recorded the correction directly. There was no separate BAND repair message.

The operator supplied the stage 1 external reference. The optimizer supplied the switch and candidate logic. Both references use the same service. Timings and hashes belong to the individual builds. The score is a single workload. Read the ledger for the actual verdicts.

[Latest stage 1 source](stage-1/source/) · [First five contracts and assignments](initial-ledger.json)

## Reading later records

The log retains the revision that each role evaluated. A BUILD entry in the assisted portion means the relay submitted an integrated revision on the builder’s channel. The relay emits a CLOSE only after matching approvals and complete measurements. Message timestamps can differ from model completion times. A request digest identifies the original input without exposing it. Checks, test cases and simulator inputs stay outside author prompts.

## What the files prove

The [builder fragments](stage-1/model/) are the model's original output, including the unused storage proposal. Compare them with the [assembled service](stage-1/source/app.py). The optimizer's [planner](stage-1/source/planner.py) chose targets by aggregating the weight of open exposures each release closed. It scanned release intervals with difference arrays and ranked the best upgrade per deployment and package. The separate [reference](stage-1/reference.py) visits exposures individually. These choices explain how the policies differ. One quarter cannot isolate which choice caused the gain.

The [relay extract](stage-1/relay.json) preserves build, check, score and incomplete-generation lines. Each run name ends with the zero-based submission number. The two review requests for a single build can finish at different times. Only final decisions in the ledger count as votes.

Run `python3 -B verify.py` at the repository root. It checks the archived model fragments against their output digests, reconstructs the source tree ID and verifies the three measured runtime hashes against the archived files. The switch arm appends a call with `reference=True`. The verifier also checks input commitments, audit outcomes and matching votes for passed stages. It does not run the private simulations.


## Additional operator checks

The receipts label these separately. One probe rotates the feed token and retries a success and a refusal. Another sends 50 simultaneous requests for the same plan. A third exports, resets and imports before replaying the saved responses. The volume exercise uses two CPUs and 3 GiB, 20 teams, 300 deployments with 30 packages each, 100 packages, 3,000 releases, 600 advisories, and days 0–179. It creates 54,000 open exposures and requests 1,000 upgrades. Its 3,903 requests are sequential. This covers one dense configuration and excludes simultaneous peak traffic. The recorded p50, p99 and maximum are seconds. The model votes were based on their own review packets.
