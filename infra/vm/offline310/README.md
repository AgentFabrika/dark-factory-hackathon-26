# Offline 3.10 · repair from evidence

[Run evidence](../../../runs/traces/offline-310-2026-12-19/) · [Controller changes](relay.patch) · [Repair policy](recovery.py)

The starting point is the [archived 3.9 controller](../offline39/). The operator changed the repair loop and the assignments. The model, four roles, per-turn delivery checks, empty product, isolated receipts, stage order and frozen-tree checks carry over. The experiment uses a 16-hour deadline. The relay runs in the development guest outside BAND.

## What a rejection changes

1. The relay records the rejected commit, unmet checks, available timing counters and the coordinator's corrective assignment. It puts the feedback before the next implementation request. Core and Tune each receive the same evidence. Proof prepares tests independently and must replay earlier failures and try a different variation.
2. The first rejection gets a targeted repair. After two consecutive attempts without improvement against the best evidence so far, the next assignment asks for a different method. Four consecutive attempts without improvement end the stage. A second rejection of the same Git revision also stops it. The overall deadline still applies. These thresholds are operator choices under evaluation.
3. Progress requires preserving previously passed checks. A new passing check counts. With the same replay script digest and request count, fewer wrong calls, fewer missed deadlines or a peak reduction of at least 10% while over budget can count. A rise in wrong or late calls in a matched replay prevents progress credit. A rollback to a previously reached level cannot replenish attempts.
4. The diagnostic replay is optional evidence. The relay reads a numeric line from a completed measurement command in Tune's own turn. It checks command identity, time window, exit status and file modification time. The agent owns the workload. An unchanged file hash and request count cannot guarantee identical runtime state. Missing telemetry earns no speed credit. The record does not prove the new method was implemented. Check the subsequent Git diff and independent results.
5. Only the same revision with BUILD, MEASURE, an isolated pass, ACCEPT and CLOSE can freeze. A faster rejected build remains rejected. The relay checks ancestry and stage trees. It never supplies a prior implementation or reserved inputs to a role.

After four closures the existing scorer checks the stage 2 UI and the twelve matched 90-day cases. Only an improved, complete candidate moves to the fresh comparison. The operator reviews failures, profile regressions and the UI separately. There is no automatic promotion or submission.

## Reconstruct and test the controller

From the repository root, use Python 3.12 and GNU patch. The temporary directory below contains only the controller and test code. No provider is called. The checks use synthetic products in temporary Git checkouts.

```bash
set -eu
root=$PWD
dest=$(mktemp -d)/controller
mkdir "$dest"
cp infra/vm/offline39/*.py infra/vm/offline39/launch "$dest/"
cp infra/vm/offline310/*.py "$dest/"
cd "$dest"
# Restore the extra final LF present in each deployed module.
for f in recovery.py test_recovery.py; do printf '\n' >>"$f"; done
patch --batch --fuzz=0 -p1 <"$root/infra/vm/offline310/relay.patch"
sha256sum -c "$root/infra/vm/offline310/SHA256SUMS"
export PYTHONPATH="$root/factory:$root/infra/vm"
python3 -B gates.py
python3 -B -m unittest -q test_cycle test_recovery
```

The checksums cover the exact twelve controller files installed in the guest. The production prerequisites and isolation limitations are documented in the [base controller](../offline39/README.md). Private inputs, provider state, guest checkouts and conversation bodies are excluded.
