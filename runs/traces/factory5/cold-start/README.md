# Exposure from an empty project

This local Factory5 attempt started without another implementation. After the original builder failed, the operator changed the work split and contributed application code. Treat subsequent builds as **assisted**. The [shared-code review](../exposure/decisions.json) belongs to another experiment.

[Stage ledger](ledger.json) · [Initial role outputs](initial-turns.json) · [Original contracts](initial-ledger.json)

## Stage 1

| Evidence | Observation |
|---|---|
| [Original generation](first-attempt.log) · [Planner fragment](partial-planner.txt) | The optimizer emitted a syntactically valid fragment with no callable planner. The builder did not deliver the service. |
| [Planner retry](planner-retry.log) · [Builder retry](builder-retry.log) | The optimizer delivered a [replacement](retried-planner.py). The builder hit its length limit twice with zero output tokens. The recovery process exited on 17 December 2026 at 11:02:45 UTC. |
| [Split turns](stage-1/turns.json) | The operator specified the data representation and function boundaries. The builder generated helpers, reset, validation, reads, writes, dispatch and a storage candidate. The operator supplied the HTTP server, journal, stale-time and path checks, response copies and integration. The generated storage candidate arrived after integration and was unused. |
| [cec05b61](stage-1/cec05b61.json) | The operator corrected the runner’s bundle path. The non-root user then lacked read access to the packaged files. This build never received a complete evaluation. |
| [8305ffd6](stage-1/8305ffd6.json) | The operator set file ownership during the image build and enabled TCP_NODELAY. Eight isolated checks passed. One 90-day simulation completed with loss 40,925,170 against 63,930,983 on both reference paths. |

The operator supplied the stage 1 external reference. The optimizer supplied the switch and candidate logic. Both references use the same service. Timings and hashes belong to the individual builds. The score is a single workload. Read the ledger for the actual verdicts.

[Latest stage 1 source](stage-1/source/) · [First five contracts and assignments](initial-ledger.json)

## Reading later records

The log retains the revision that each role evaluated. A BUILD entry in the assisted portion means the relay submitted an integrated revision on the builder’s channel. The relay emits a CLOSE only after matching approvals and complete measurements. Message timestamps can differ from model completion times. A request digest identifies the original input without exposing it. Checks, test cases and simulator inputs stay outside author prompts.

## What the files prove

The [builder fragments](stage-1/model/) are the model's original output, including the unused storage proposal. Compare them with the [assembled service](stage-1/source/app.py). The optimizer's [planner](stage-1/source/planner.py) chose targets by aggregating the weight of open exposures each release closed. It scanned release intervals with difference arrays and ranked the best upgrade per deployment and package. The separate [reference](stage-1/reference.py) visits exposures individually. These choices explain how the policies differ. One quarter cannot isolate which choice caused the gain.

The [relay extract](stage-1/relay.json) preserves build, check, score and incomplete-generation lines. Each run name ends with the zero-based submission number. The two review requests for a single build can finish at different times. Only final decisions in the ledger count as votes.

Run `python3 -B verify.py` at the repository root. It checks the archived model fragments against their output digests, reconstructs the source tree ID and verifies the three measured runtime hashes against the archived files. The switch arm appends a call with `reference=True`. The verifier also checks input commitments, audit outcomes and matching votes for passed stages. It does not run the private simulations.
