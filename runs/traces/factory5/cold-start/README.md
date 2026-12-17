# Exposure from an empty project

This local Factory5 attempt started without another Exposure implementation. The operator is the coordinating assistant outside the five model roles. The project owner asked for the fresh run, continuation through stage 4 and publication of the failures. After the original builder failed, the operator changed the work split and contributed application code. Treat subsequent builds as **assisted**. The [shared-code review](../exposure/decisions.json) belongs to another experiment.

[Final comparison](../../../../experiments/bench/reports/Factory5-Exposure.md) · [Stage ledger](ledger.json) · [Initial role outputs](initial-turns.json) · [Original contracts](initial-ledger.json)

## Run record

Each row records one submission. Loss sums the 90-day runs listed in its receipt. A lower value is better. Compare columns within one row. The number and type of workloads change by stage. The external and switch columns run separate reference code on the same service.

| Stage | Revision and evidence | Checks | Service | External | Switch | Verifier / Evaluator | Outcome |
|---|---|---:|---:|---:|---:|---|---|
| 1 | [cec05b61](stage-1/cec05b61.json) | — | — | — | — | — | packaging failure |
| 1 | [8305ffd6](stage-1/8305ffd6.json) | 8/8 | 40,925,170 | 63,930,983 | 63,930,983 | REJECT / PASS | FIX |
| 1 | [3aa0f85d](stage-1/3aa0f85d.json) | 8/8 | 40,925,170 | 63,930,983 | 63,930,983 | ACCEPT / PASS | passed |
| 2 | [73770dda](stage-2/73770dda.json) | 20/20 | 30,701,617 | 54,759,041 | 54,759,041 | ACCEPT / PASS | passed |
| 3 | [2c651b53](stage-3/2c651b53.json) | 26/26 | — | — | — | ACCEPT / FAIL | FIX |
| 3 | [9724c9f9](stage-3/9724c9f9.json) | 26/26 | 556,032,460 | 734,956,942 | 734,956,942 | ACCEPT / PASS | passed |
| 4 | [ee72b84c](stage-4/ee72b84c.json) | 32/32 | 777,996,979 | 983,107,752 | 983,107,752 | ACCEPT / PASS | passed |

- Stage 1 · [model turns](stage-1/turns.json) · [relay events](stage-1/relay.json) · [latest submission](stage-1/source/) · [external reference](stage-1/reference.py)
- Stage 2 · [model turns](stage-2/turns.json) · [relay events](stage-2/relay.json) · [latest submission](stage-2/source/) · [external reference](stage-2/reference.py)
- Stage 3 · [model turns](stage-3/turns.json) · [relay events](stage-3/relay.json) · [latest submission](stage-3/source/) · [external reference](stage-3/reference.py)
- Stage 4 · [model turns](stage-4/turns.json) · [relay events](stage-4/relay.json) · [latest submission](stage-4/source/) · [external reference](stage-4/reference.py)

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

The [rejected source](https://github.com/atacolak/dark-factory/tree/da6811d/runs/traces/factory5/cold-start/stage-1/source) is preserved in the archive history. The operator supplied the stage 1 external reference. The optimizer supplied the switch and candidate logic. Both references use the same service. Timings and hashes belong to the individual builds. The score is a single workload. Read the ledger for the actual verdicts.

[Latest stage 1 source](stage-1/source/) · [First five contracts and assignments](initial-ledger.json)

## Stage 2

The [conductor](stage-2/turns.json) proposed passing the whole fleet to the planner. The operator began the implementation split after stage 1 closed, in parallel with contract generation. The shipped interface uses eligible exposures and their ordered targets. The operator wrote the projection, API changes, matching by ecosystem, freezes, yanks and migration. That projection supplies both reference paths, so agreement cannot establish that the projection itself is correct.

- The builder produced the [dashboard](stage-2/model/dashboard.py.txt) and [version keys](stage-2/model/versions.py.txt). The operator suggested the character weights for Crane and removed a loop that discarded the zero component before the end marker. A following tilde must sort before the end of that component.
- The [optimizer](stage-2/model/policy.py.txt) grouped eligible upgrades by shared slot. It ranked each group by total risk removed, exploited count, exposure count, then relative release position. The operator replaced repeated scans with memoization and a priority queue. A [comparison](stage-2/policy-comparison.json) of 500 generated option lists in both modes produced the same ordered upgrades in 1,000 comparisons. The evaluator independently wrote the [other reference](stage-2/reference.py).
- The [receipt](stage-2/73770dda.json) records the separate stage 1 export and stage 2 import, including replay of a refusal after token rotation. The [browser checks](stage-2/dashboard-check.json) used controlled HTTP responses in Chromium at four widths. They supplement the isolated suite.

## Stage 3

The operator supplied the shared selector, dependency checks, slot accounting, history replay, migration floor and the rule for breaking ties between feasible bundles. The builder supplied graph traversal for the top-level packages. The evaluator implemented the [reference walk](stage-3/reference.py). Both planning paths rely on the selector for legality. The [role outputs](stage-3/turns.json) give the scope of review.

The first [candidate](stage-3/2c651b53.json) ([original source](https://github.com/atacolak/dark-factory/tree/c4c7042/runs/traces/factory5/cold-start/stage-3/source)) passed 26 checks. Its optimizer counted equal version text across unrelated packages when estimating reuse. It multiplied the exposure's weight by a factor based on those matches, other exposures on the same deployment and urgency. The selector still charged slots by the actual package. This discrepancy affects ranking. It does not prove the cause of any particular loss difference.

The separate dense plan took 1.023 seconds. The operator stopped the first measurement launch before a complete quarter or evaluation and restarted the same revision with this maximum included in the decision. The repeated BUILD line in the relay extract is a resume. The ledger contains one submission. From stage 3 onward the evaluation packet includes this additional latency check.

Four requests to `GET /exposures` timed out in the first panel. All three arms failed on shared workloads and the external reference also failed on staggered. There is no valid total for this revision. On the completed standard workload alone, the original candidate lost 199,018,230 against 132,216,263. The verifier accepted the API checks while the evaluator failed the submission.

The [repair](stage-3/9724c9f9.json) changed two things together. The operator replaced the optimizer's [ranking](stage-3/model/policy.py.txt) with a version of the previous stage's grouping by release, kept the optimizer's sweep for remaining work, and replaced replay of each entire mutation with a history of package versions and advisory changes. A read walks both histories backward to find the start of continuous coverage. The aggregate comparison cannot separate the effects of these edits. The same panel was reused for the repair. It measures recovery on known workloads.

## Stage 4

The operator carried forward stage 3, implemented amendments, withdrawal, acceptance intervals, import restrictions, late-scan replay and retrospective views. The [builder](stage-4/model/cutoff.py.txt) wrote the event selection function for the cutoff requested by the operator. The operator explicitly asked for a cutoff at the first later day, stable effective-time ordering and retrospective exploit flags. Those semantics came from the specification.

The [optimizer's decision](stage-4/turns.json) was to reuse the repaired stage 3 planner. Eligibility is computed upstream. The service suppresses accepted exposures and treats scans as the sole record of what was installed. The [stage 3](stage-3/source/planner.py) and [stage 4](stage-4/source/planner.py) planners are byte-identical. The evaluator wrote a fresh [reference walk](stage-4/reference.py) using the same operator-supplied selector.

The [first stage 4 receipt](stage-4/ee72b84c.json) includes the transfer between actual adjacent implementations, a three-package dependency case, late scans received out of order, retrospective exploitation, changing deadlines, acceptance expiry, refusal after withdrawal and a limit on scan age. The verifier received the isolated counts, a source excerpt and descriptions of the additional passing probes. The text relay executed them.

## Reading later records

The four turn files contain 17 task excerpts under `operator_instruction_lines`. Each contains the exact selected lines from the initial task input. The full request digests cover additional context such as the specification, interface and generation preamble. Repeated specification text and source attachments are omitted.

The log retains the revision that each role evaluated. A BUILD entry in the assisted portion means the relay submitted an integrated revision on the builder’s channel. For these passed stages the relay requires matching approvals and complete measurements. Message timestamps can differ from model completion times. A request digest identifies the original input without exposing it. Checks, test cases and simulator inputs stay outside author prompts.

## What the files prove

The [builder fragments](stage-1/model/) are the model's original output, including the unused storage proposal. Compare them with the [assembled service](stage-1/source/app.py). The optimizer's [planner](stage-1/source/planner.py) chose targets by aggregating the weight of open exposures each release closed. It scanned release intervals with difference arrays and ranked the best upgrade per deployment and package. The separate [reference](stage-1/reference.py) visits exposures individually. These choices explain how the policies differ. One quarter cannot isolate which choice caused the gain.

The [relay extract](stage-1/relay.json) preserves build, check, score and incomplete-generation lines. Each run name ends with the zero-based submission number. The two review requests for a single build can finish at different times. Only final decisions in the ledger count as votes.

Run `python3 -B verify.py` at the repository root. It checks the archived model fragments against their output digests, reconstructs the source tree ID and verifies the three measured runtime hashes against the archived files. The switch arm appends a call with `reference=True`. The verifier also checks input commitments, audit outcomes and matching votes for passed stages. It does not run the private simulations.


## Additional operator checks

The receipts label these separately. One probe rotates the feed token and retries a success and a refusal. Another sends 50 simultaneous requests for the same plan. A third exports, resets and imports before replaying the saved responses. The volume exercise uses two CPUs and 3 GiB, 20 teams, 300 deployments with 30 packages each, 100 packages, 3,000 releases, 600 advisories, and days 0–179. It creates 54,000 open exposures and requests 1,000 upgrades. Its 3,903 requests are sequential. This covers one dense configuration and excludes simultaneous peak traffic. The recorded p50, p99 and maximum are seconds. The separate volume probe first entered the evaluator packet at stage 3. The other probes entered the verifier packet at stage 4.
