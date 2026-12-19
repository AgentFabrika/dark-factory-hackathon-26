# Development environment

This directory contains the portable parts of the original setup. For the offline planner, evidence checks and factory unit tests, use the [quick start](../README.md).

## Isolated VM

- The original Ubuntu 24.04 guest ran under QEMU/KVM with 4 vCPUs, 8 GiB RAM and a 48 GiB sparse disk. Docker ran inside the guest. The host home directory and Docker socket stayed outside it. The later development VM resumed with 16 GiB RAM.
- [start](vm/start) launches an existing guest with user-level systemd. Networking is restricted by default. `setup-network` enables outbound access. Supply KVM, a user systemd manager and a prepared guest.
- [guest](vm/guest) connects by SSH to `127.0.0.1:22764`. The port, key and pinned host fingerprint belong to this setup.
- The scripts expect a verified `lab.qcow2`, `seed.img`, a `verified` marker and your SSH files under an adjacent `vm/` directory. Verify the image yourself before launch. The archive excludes VM disks, verification markers, private keys, stored sessions and network tunnels.

## Versions

| Component | Version |
|---|---|
| BAND Desktop and CLI | 0.6.3 |
| OpenCode | 1.19.6, ACP |
| Model | `opencode-go/deepseek-v4.1-flash` |
| Python | 3.12 |
| Organizer release | [starfield-buildathon-2026 · 4c87496](https://github.com/band-ai/starfield-buildathon-2026/tree/4c874963df9ac43f06327dd9367e254a2c697dd1) |

The version table and commands below reproduce the historical environment. For the new candidate use the [installation procedure](../factory/FACTORY.md#separate-integration-rehearsal) with release `eaa253c`. For the historical harness, pin the organizer repository in a clean guest and follow that revision's [guide](https://github.com/band-ai/starfield-buildathon-2026/blob/4c874963df9ac43f06327dd9367e254a2c697dd1/docs/participant-guide.md).

```bash
git clone https://github.com/band-ai/starfield-buildathon-2026.git
git -C starfield-buildathon-2026 checkout --detach 4c874963df9ac43f06327dd9367e254a2c697dd1
```

The [current BAND procedure](../factory/FACTORY.md#separate-integration-rehearsal) covers roles, room creation, permissions and kickoff. Give agents only the selected task template, four role files, `prepare.py` and `advance.py`. The [launcher](vm/launch) separates role state, limits questions and restricts sample access in new sessions. See [reviewer access and limitations](../factory/FACTORY.md#what-the-evaluator-can-see). Keep the workspace under the dedicated guest home, outside shared temporary or system directories. Run each launcher with `--test` before connecting it to BAND. Use a separate session for each agent. The operator keeps the [local ACP probe](vm/probe.py), room audit, sample reports, previous products and research results outside the agents' workspace.

The [third rehearsal launcher](../runs/toy-03/launch) used Linux Landlock to restrict file access. Role commands were `r3flow`, `r3core`, `r3tune` and `r3proof`. The historical [seat.py](../runs/toy-03/seat.py) creates real agents, enables automatic tool approval and uses the guest's model access. [restrict.py](../runs/toy-03/restrict.py) changes BAND permissions. The tests skip both scripts. Avoid reusing old session names on an existing machine.

## Interrupted model calls

The [OMP patch](omp/retry.patch) enables bounded retries on the OpenAI chat path with `PI_GATEWAY_RETRY_THINKING_LOOPS=1`. It allows at most three attempts including the first. It handles specific model loop errors and streams that finish normally after internal generation without any visible response. Once the user receives text or a tool event, retries stop. The coordinator still has to verify the handoff and publish `CLOSE`.

The patch passed `git apply --check` on clean files at the OMP revision in [BASE](omp/BASE). Other OMP changes and provider settings are excluded. Factory tests run independently of the patch.

## Sources

The specifications, helper examples and simulator retain the organizer's [Apache 2.0 license](../runs/LICENSE). Offline copies make `httpx` optional. The OMP excerpt retains its [MIT license](omp/LICENSE). External competitors' source repositories are excluded.

## Rehearsal checks

The operator keeps [evaluate.py](vm/evaluate.py) next to a copy of [advance.py](../factory/advance.py), the pinned organizer checkout in `kickoff/` with its virtual environment, and a private `results/` directory. In the guest, run `python3 -Bu evaluate.py RUN_NUMBER` with one or more numeric suffixes of `~/exposure-devRUN_NUMBER`. Use one worker. Each root needs `band-work/result/`, `requests/` and a reviewer-readable, operator-writable `proof/`. Keep the worker and its files outside agent access. Request only a committed clean HEAD with a filename of the form `N-FULL_SHA`. A receipt is terminal for that stage and revision. For an infrastructure incident, diagnose the retained private output before an operator-controlled repeat in a fresh root. Never count repeats as new builds.

The operator's local room loop imports [is_stop](vm/room_state.py) and tests `m["sender_id"] == lead_id and is_stop(m["content"])` on text messages. Sender verification belongs to the caller. The private comparison driver reads [quarter.py](vm/quarter.py) as text and passes it to the isolated runner on stdin with URL, stage, profile and seed arguments. Mount the organizer simulation modules only inside the runner. Keep its inputs out of all agent workspaces.

From the repository root run `python3 -B -m unittest -q infra.vm.test_rehearsal`. The [incident replay](../runs/traces/overnight-2026-12-18/Recovery.md) documents the separate container checks.

For five-seat decision checks, run `python3 -B -m unittest -q infra.vm.test_promotion`. Feed chronologically parsed role records to `accepted_revision`. Verify the room roster, unique owner dispatch, matching proof and frozen trees separately. Run `compare_pairs` only on two panels with the same input commitment. Its `improved` field refers to total development loss only.

For the [browser probe](vm/check_ui.py), use the guest's Chromium and Playwright environment with the pinned checkout at `~/df36-operator/kickoff` and its public simulator modules in `~/df36-operator/comparison/sim`. Run `python3 -B check_ui.py REPOSITORY FULL_SHA OUTPUT.json` on a trusted rehearsal commit inside the disposable guest. The dashboard is bound to guest loopback. The probe creates synthetic data and outputs aggregate measurements only.
