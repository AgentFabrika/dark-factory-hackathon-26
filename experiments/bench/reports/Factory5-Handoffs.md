# Factory5 handoffs · What does a closure prove?

The [record reader](https://github.com/atacolak/dark-factory/blob/50305e7b32c1c85d09b56c505896b66611114fdd/factory5/handoff.py#L217-L234) sorts messages by insertion time. The [decision function](https://github.com/atacolak/dark-factory/blob/50305e7b32c1c85d09b56c505896b66611114fdd/factory5/handoff.py#L263-L303) trusts an authorized conductor’s CLOSE. The operator tested a stricter expectation that a reader should reconstruct the evidence available at closure.

## Contributions and results

| Change | Source | Matches out of 15 |
|---|---|---:|
| Existing behavior | Factory5 | 9 |
| Sort again by recorded time | Operator approximation of a model proposal. The proposed authored time was unavailable. | 9 |
| Bind votes to the active build | Second model proposal, implemented by the operator | 11 |
| Also validate closure against preceding evidence | Operator intervention | 15 |

[Model responses](../../../runs/traces/factory5/handoffs/reviews.json) · [Expected and observed decisions](../../../runs/traces/factory5/handoffs/synthetic-results.json) · [Synthetic histories and replay](../../../runs/traces/factory5/handoffs/replay.py)

Two synthetic cases put votes before the build. Four supplied a closure too early, for the wrong revision, after a newer build or after a failed evaluation. These six disagreements measure the difference between two trust assumptions. No live incident was observed. Reversing delivery order while preserving distinct timestamps did not change the results.

## A counterexample to the apparent winner

After three hours without an accepted build the reducer returned `SHIP_BEST:none`. The [conductor instructions](https://github.com/atacolak/dark-factory/blob/50305e7b32c1c85d09b56c505896b66611114fdd/factory5/mandates/conductor.md#L43-L44) require recording failure and closing on a real revision. The original reader advanced. The strict observer discarded that valid closure, leaving the stage stuck. The model flagged the budget fallback as a risk. The operator supplied and ran this exact counterexample.

The 46 existing handoff and next-action tests passed. Leave the original reader unchanged. A recorded stage end can carry a failed outcome. Counting closures alone overstates success.

## Reproduce offline

From the repository root with the referenced commit available locally, extract only the kit into a temporary directory. The replay checks both input orders and the budget counterexample.

```sh
kit=$(mktemp -d)
git archive 50305e7b32c1c85d09b56c505896b66611114fdd factory5 | tar -x -C "$kit"
(cd "$kit/factory5" && python3 -B -m unittest tests.test_handoff tests.test_next_action)
python3 -B runs/traces/factory5/handoffs/replay.py "$kit/factory5"
```
