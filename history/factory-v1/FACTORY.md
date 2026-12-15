# Memory Leak • How to run the factory

This packet preserves the setup for our Exposure run at dispatch. It contains the four exact seat instructions and the single task we sent. The product, final room export, verified results and full accounting belong to the completed run. The instructions below are for a new run in a different room.

## Who decides what

| Seat | Work | Evidence that changes the next decision |
| --- | --- | --- |
| MLFlow | Coordinates work. Reads only the current requirements and sends the entire task and specification to all three peers. | Confirms delivery. Accepts a revision only after receiving measurements and MLProof’s decision on the integrated commit. |
| MLCore | Owns the product, its user experience and integration. Agrees a narrow interface with MLTune, copies forward the prior accepted stage and makes scoped commits. | Posts the combined commit hash, tests and known uncertainty to MLProof and MLFlow. |
| MLTune | Owns a measurable decision component and an independent implementation of the reference behavior. | Compares alternatives on matching inputs, retains failed cases and reports where the selected option regresses. |
| MLProof | Writes down observable requirements before reading the product. Starts verification from a clean clone and keeps evidence outside the repository. | Returns an acceptance on the exact commit, or gives the authors a reproducer and required versus observed behavior. |

The reviewer can prepare checks while the authors work. The two authors own separate files and share one working tree. Path-scoped commits reduce accidental overlap. A reviewer cloning the final revision catches dependencies on untracked files. The price is that a shared tree can still contain partially integrated changes. An author's local result does not close a stage.

## Reproduce the environment

1. Start a disposable Linux VM with no shared home directory, SSH agent, host Docker socket or attached work credentials. We used Ubuntu 24.04.5, 4 virtual CPUs, 8 GiB RAM, a 48 GiB disk and a separate Docker daemon (29.1.3). Keep the guest away from private networks. The product runs in the harness's isolated Docker network.
2. Install Git, Python 3.12 with venv support, Docker, BAND Desktop and the BAND CLI (0.6.3 in this run) plus OpenCode 1.19.6. Authenticate BAND as the room owner. Provide OpenCode with the model named in the mandates. Our host forwarded only that model through a temporary loopback gateway and kept the upstream credential outside the VM. Use your own authorized access. Never put a key into Git, chat or a recording.
3. Use the working path below, or replace the root in the dispatch. Save this packet under a separate path. Run the following as an ordinary VM user in the extracted packet directory on a new VM.

```bash
set -eu
packet=$PWD
root=$HOME/work
mkdir -p "$root/band-work/checks/live"
cd "$root"
git clone https://github.com/band-ai/starfield-buildathon-2026.git
cd starfield-buildathon-2026
git checkout --detach 4c874963df9ac43f06327dd9367e254a2c697dd1
python3.12 -m venv .venv
.venv/bin/python -m pip install -r harness/requirements.txt
.venv/bin/python -m playwright install chromium
docker info >/dev/null
cd "$root/band-work"
mkdir result
cd result
git init -b main
mkdir stage-1
cp -r "$packet/mandates" .
git add mandates
git -c user.name="Factory setup" -c user.email=setup@example.invalid commit -m "Configure seats"
```

4. In BAND Desktop, create four fresh local OpenCode identities whose display names match the table and whose handles are the lowercase names. Give each its matching mandate as the entire owner instruction. Use the absolute result directory as the workspace. Configure the same model as in each file, the seat name as Git author and its lowercase handle followed by `@example.invalid` as author email. Disable shared memory, extra skills, public sharing, outside contacts, account management and impersonation. Verify that no ancestor or default agent instructions supply additional rules. The source packet and this guide are for the operator.
5. In this isolated VM only, select `approve-all` for these seat runtimes before opening the room. This grants the model broad access within the guest. Keep the user-level defaults unchanged. Check the effective per-room configuration as seats wake. A runtime tool grant and product acceptance are separate decisions.
6. Create one new private Desktop room with the four seats and the owner. Verify all four handles. Capture only this room for the demonstration. Replace the owner prefix in DISPATCH.txt with your own and adapt paths if needed. Send it once with an actual direct mention to MLFlow. Do not import a prior conversation. Let the room work without further operator messages, approvals or hints.

## What to measure

For each comparison use the same sequence of simulated inputs for the reference and candidate. Keep separate inputs for a fresh validation. A comparison requires a valid replay and an audit of the resulting state. Report paired loss, worst regression and response time. Treat a timeout, an inconsistent record or an invalid action as a failed trial. Keep experiments outside the result directory. The organizers run other scenarios. A local improvement is an estimate.

The reviewer runs one suite at a time in isolated mode at the integrated revision and exercises behavior outside the visible examples. A defect goes back to the responsible author. A correction gets a new commit and new evidence. Keep all attempts. The coordinator freezes a stage only after independent acceptance and opens the next specification only then. A repeated failure of the same defect has a ceiling of three focused repair cycles. An unresolved blocker ends the run.

## Evidence at handoff

Our initial rehearsal generated eight tool permission requests. Repeating the counter exercise in a fresh repository with scoped automatic tool approvals took 7 minutes 40 seconds, produced no approval notices and passed eight published checks plus 128 independent assertions. Those figures apply only to the rehearsal. We added the second author for the competition because the real objective also needs a measured policy comparison.

The competition run started on 15 December 2026 at 04:07:47 UTC. The first joint assignment named all three recipients at 04:08:54 UTC. We compared the text with the original task and current specification and confirmed both were present. All four fresh OpenCode sessions started with the requested model. BAND also interpreted the literal example `@mentions` in our task as a possible recipient and warned about that word. The coordinator sent numbered parts and repeated part one. The delivery log already showed all three real handles. For a future run, write “direct mentions” in prose and reserve the at sign for real handles. The packet preserves what was actually sent.

For final accounting, use the first and last agent events in the full room export. Record per-seat model, elapsed time, input, output, cached and reasoning tokens from the corresponding OpenCode sessions. Resolve spend from the provider account. A zero displayed by the local client is insufficient evidence of zero spend. Generate the required usage file with the event CLI even though it does not count OpenCode sessions.

After the run, preserve each accepted commit and match it to the independent reports. Download the complete room from BAND, check for sensitive data, and follow the [official submission instructions](https://github.com/band-ai/starfield-buildathon-2026/blob/main/docs/participant-guide.md) before any publication. Keep the Git history intact.
