# 3.11 · autonomous delivery from an empty checkout

[Live evidence](../../../runs/traces/offline-311-2026-12-19/progress.md) · [Why 3.5 needed help](../../../runs/traces/offline-311-2026-12-19/resume-35.md) · [Delta from 3.10](relay.patch)

One local controller runs the four roles outside BAND. The operator supplies the public stage brief, isolation, role ownership, budgets, the repair policy and the checks for advancement. Flow defines the interface. Core and Tune own the service and planner. Proof designs the independent tests. No earlier implementation or agent workspace is mounted. The original trial deadline is shared with the retired 3.10 run.

## Changes to the experiment

- **Before author work.** Flow and Proof start together. Proof submits a single HTTP probe for a nontrivial behavior. The controller checks that a small regular Python file exists in the expected location, compiles without executing it and pins its digest in the receipt. It waits for both deliveries before starting the authors. The later independent review has the full acceptance workload. Preflight alone establishes neither coverage nor correctness.
- **After a failed delivery.** Within the original three-attempt ceiling the relay can continue from the role's own files following output truncation, a controller timeout or a missing initial probe. A timeout remains a failed delivery even if a partial response looks complete. The relay checks the deadline and retains the same assignment. A second failure permits the last attempt only for these recoverable reasons. An actual negative verdict goes to the existing repair policy. A crashed controller cannot restart itself.
- **Choice of algorithm.** Tune chooses the policy. The operator no longer prescribes grouping with deferral as the shipped algorithm. Integration, independent review and paired comparison remain mandatory. Measurement asks for a simple reference and sensitivity to shared costs, dependencies and future opportunities. These evaluation hints should be considered when interpreting any discovery.
- **Decision.** Only matching BUILD, MEASURE, isolated success, ACCEPT and CLOSE can freeze a revision. Earlier frozen trees must remain equal. No post-start human reminders. Only four freezes can open the UI check and matched twelve-quarter comparison. A complete improvement can trigger the second sealed panel. No automatic promotion.

## Reproduce the controller offline

Run from the repository root on Linux with Python 3.12 and GNU patch. This builds the archived controller in a temporary directory. The synthetic checks make no provider calls.

```bash
set -eu
root=$PWD
base=$root/infra/vm
dest=$(mktemp -d)/controller
mkdir "$dest"
cp "$base"/offline39/*.py "$base"/offline39/launch "$dest/"
cp "$base"/offline310/*.py "$dest/"
cd "$dest"
for f in recovery.py test_recovery.py; do printf '\n' >>"$f"; done
patch --batch --fuzz=0 -s -p1 <"$base/offline310/relay.patch"
sha256sum -c "$base/offline310/SHA256SUMS"
cp "$base"/offline311/test_delivery.py .
patch --batch --fuzz=0 -s -p1 <"$base/offline311/relay.patch"
sha256sum -c "$base/offline311/SHA256SUMS"
export PYTHONPATH="$root/factory:$base"
python3 -B gates.py
python3 -B -m unittest -q test_cycle test_recovery test_delivery
```

[Delivery tests](test_delivery.py) inject 3.10's sequence of cutoff and timeout, a changed or absent probe, and a failed precheck. They exercise continuation, preservation of failure and the author barrier. These are controller tests. They cannot predict product quality or demonstrate recovery from a host memory failure.
