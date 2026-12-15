# Memory Leak · rehearsal v2

This is an isolated rehearsal kit for a new room. It has no credentials or previous room binding. It does not publish or submit an entry. Keep the performance experiment separate from all seats.

## What broke

The first run's integrated build and measurement were available before the reviewer accepted a8227c8. The coordinator lost its turn before posting the close. Restoring the provider session alone did not finish that step. A live process, an empty queue and an accepted build each answer different questions.

## How the new handoff works

MLCore signs BUILD with the integrated revision. MLTune signs MEASURE for that revision and MLProof makes the independent ACCEPT or REJECT decision. These are ordinary room messages attributed by BAND sender ID. A name or quoted message has no authority. The tool checks record shape and attribution. The agents still have to evaluate the substantive evidence. An author cannot accept its own change.

MLFlow is the only coordinator. After both authors have reported, it can wait inside one foreground command for up to 600 seconds. A valid acceptance can then finish the handoff without a second inference. The command compares all three revisions, clean Git HEAD, previous folder trees and isolated report. It demands full passing suites for this rehearsal. Higher probes are separate. Only after the room shows the close does it read the next specification. It copies the full original task and current specification in numbered chunks with a common SHA-256. Each chunk addresses all three seats.

The room records the decisions. Git records the work. The isolated report records the tests. A per-room file lock serializes attempts. A pending file contains only an outgoing digest. A process death after delivery is reconciled from the next read. A death before delivery can leave an unresolved intent. BAND send has no documented idempotency key in the installed CLI. When delivery is uncertain, do not delete the intent or guess. Inspect the room. If the original cannot be confirmed, stop the rehearsal and keep the evidence. Earlier delivered chunks are never blindly resent.

If a review arrives after the bounded wait, the reviewer mentions both MLFlow and MLCore. MLCore supplies a single independent freeze confirmation if a required transition is missing. On wake MLFlow re-reads the receipts. If no seat wakes after a total outage there is no background service to force a transition. No observer, outside model, manual hint or hidden prompt is used to continue the run.

## Local check

Run `python3 -B -m unittest -v` here using Linux, Python 3.11+ and Git. The tests use disposable Git history and a simulated BAND transport. The regression fixture uses a reduced report and the observed 309-second gap. The old room did not have typed V2 messages. Replaying that timing is a counterfactual test. It does not claim a closure in the original room.

## Separate integration rehearsal

1. Use a disposable isolated Linux VM. Install BAND Desktop and CLI, OpenCode, a private model connection, Git, Python and the organizer's isolated harness. The original environment used BAND 0.6.3, OpenCode 1.19.6 and kickoff 4c874963df9ac43f06327dd9367e254a2c697dd1. Keep user credentials, home mounts, host Docker sockets and private network access out of agent workspaces. Set permissions before dispatch. Keep recording, cost metering and operator controls separate.
2. Extract this directory at /home/lab/work/factory. Put a clean organizer checkout at /home/lab/work/starfield-buildathon-2026. In /home/lab/work/band-work/result initialize a fresh Git repository and commit only the four mandates in mandates/. Create /home/lab/work/band-work/checks/live/proof outside Git. The tool reads the original task from TASK.txt. Keep this packet read-only for the seats. Leave control and proof directories writable.
3. In BAND create a fresh private room with one human and four new OpenCode seats named MLFlow, MLCore, MLTune and MLProof. Bind each to the empty result checkout and its exact mandate. Set separate Git author identities. Disable shared prior context. MLFlow must have access to its own status, room text history and peer messaging. Never give one agent another's session. Check real permissions and mention rendering in a rehearsal before relying on them.
4. From this directory run `python3 prepare.py ROOM_UUID --sessions FLOW_SCOPE CORE_SCOPE TUNE_SCOPE PROOF_SCOPE` with the actual new scopes in that order. This checks the empty room, seat bindings and installed mandates. It creates local room.json and dispatch.txt. Keep them private. Only a human operator starting the new rehearsal would send dispatch.txt once with a real direct mention. Do not send it into an existing run.
5. The command `python3 advance.py room.json` only inspects the next action. Within the fresh room, the attached MLFlow seat alone invokes the same tool with `--deliver`. On the integrated handoff that seat adds `--watch 600`. After each close a new assignment proceeds in the same invocation. There are no other writers to this transition. Treat a refusal, timeout, unexpected recipient or wrong revision as unresolved. Never represent a partial transmission as success.
6. Before any judged use, validate actual BAND delivery and recovery in a separate practice room. Confirm the event's current guidance for declaring a coordinator tool and include its full behavior and operational instructions in the disclosed factory materials. Keep all product work in the hands of the seats. A new judged run requires its own clean room, fresh result repository, independent acceptance, measured costs and evidence.

The gateway loop retry patch installed in the experiment environment is separate from this kit. It retries a bounded number of pre-output stalls and never replays an emitted tool. This kit depends on no gateway patch to run its offline tests.
