# Factory5 · Handoff replay

**A delayed or premature message can change the next action.** This experiment tested how a local copy of the handoff reducer behaves when messages arrive out of order. It is separate from the [stage 4 performance veto](Exposure-39.md). That veto was a valid response to a measured regression.

## Experiment

The repository's 46 handoff and next-action tests passed. We then exercised 15 additional synthetic histories with an explicit local expectation. A successful advance should have a matching build followed by independent verdicts and a supported closure. These histories stayed inside the normal time budget. Each was also replayed in reverse delivery order with the original timestamps preserved. The results were identical.

| Variant | Expected decisions | Observation |
| --- | ---: | --- |
| Existing reader and reducer | 9/15 | Correctly filtered unrelated roles, stages and revisions in ordinary flows |
| Sort again by recorded time | 9/15 | The reader already sorts these records |
| Ignore votes that predate the active build | 11/15 | Removed two premature approvals |
| Also check closure against preceding evidence | 15/15 | Rejected four unsupported closures in this set |

The first model proposal relied on an authored timestamp that the records do not carry. A second review noticed the existing sort and proposed binding votes to the active build. The operator then added a separate closure check in an offline observer. The models did not receive the synthetic histories.

## Six differences under the stricter rule

| Message history | Existing decision | Expected decision |
| --- | --- | --- |
| Both verdicts arrive before the build | CLOSE | Wait for verdicts |
| One verdict arrives before the build | CLOSE | Wait for verdicts |
| Closure arrives before either verdict | Next stage | Wait for verdicts |
| Valid approvals followed by a closure for another revision | Next stage | Close the approved revision |
| A newer build arrives before an old closure | Next stage | Wait for verdicts on the new build |
| A closure follows a failed evaluation | Next stage | Request a repair |

These are simulated histories, not observed failures of a live team. The original reducer trusts a closure from the authorized conductor. A stricter reader could also wait unnecessarily when history is partial or clocks disagree. The observer has no production role. Check incomplete history, equal timestamps, retries, recovery and every budget fallback before considering a change. No upstream code was modified.

## Follow-up counterexample

The 15/15 observer failed a separate budget check. We recorded a build with no accepted revision and advanced the clock three hours. The reducer returned `SHIP_BEST:none`. In this situation the conductor must close the latest build with a failed outcome. The observer required a matching revision in the preceding action and rejected that valid closure. The original reducer advanced after the conductor recorded it.

Keep the observer out of production. A future rule must preserve the difference between ending a stage with a recorded failure and approving a successful build. This example also shows why a higher score on the development histories alone is insufficient.
