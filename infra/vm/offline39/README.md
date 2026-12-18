# Offline rehearsal 3.9

This is the local adapter for the [empty-start experiment](../../../runs/traces/offline-39-2026-12-18/). The archive includes the controller revision after the output-cutoff change. It ships the generated Linux launcher directly. The first experiment derived it from the existing 3.6 launcher. The archive also extracts the measurement function from the private comparison driver.

## Checks without a provider

From the repository root on Linux with Python 3.12 and Git, run the following. They use temporary synthetic products and no network. Test receipts cannot count toward the experiment.

```bash
python3 -B infra/vm/offline39/gates.py
python3 -B infra/vm/offline39/test_cycle.py
```

The tests cover repair, four successive closures, restart, rejection despite a coordinator vote, protection of previous stages, symlinks, incomplete reports and the bounded cutoff rule.

## Installation used in the rehearsal

Use only inside a disposable guest with a preconfigured local provider, no personal data or host sockets, and the [pinned organizer checkout](../../README.md). Landlock provides filesystem restrictions. It does not enforce network isolation. The roles have shell access. Do not run the provider on an ordinary workstation.

The guest operator directory contains the files in this folder in a dedicated subdirectory. Its parent holds the repository's `factory/advance.py`, `infra/vm/evaluate.py`, `quarter.py`, `promotion.py`, `check_ui.py`, the pinned `kickoff/` checkout with its virtual environment, `results/` and a private `comparison/` directory. The measured 3.5 reference checkout, twelve original reference rows, reserved inputs, browser installation, model account and VM are deliberately excluded. The scorer requires the original commitment. The archive alone cannot reproduce a private panel.

The one-time preparation creates a blank Git history, four isolated directories and a copy of the Python environment. The operator sets `until` to an absolute Unix time in the controller directory before running `cycle.py`. In this trial the budget was 16 hours. The first planner and independent check turns started before the controller attached. Per-turn locks prevent duplicate execution. `snapshot.py` projects progress without message bodies, agent identities or private samples. A controller restart reuses existing receipts and the same deadline. Check active tasks and pending work before a restart. The operator retains failed attempts as well as successful receipts. A report hash ties each decision to its unredacted local source.

The product is agent-authored. The relay copies each author's assigned files and commits them under the corresponding local role. A separate check uses a detached revision. Only after all four stages close does the scorer use reserved workloads. The checker and comparison driver never send the private inputs back to a role.
