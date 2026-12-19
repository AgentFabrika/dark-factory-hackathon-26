# Memory Leak · 3.12 four-seat BAND rehearsal

This is an isolated rehearsal kit for a new room. It has no credentials or previous room binding. It does not publish or submit an entry. Keep the performance experiment separate from all seats.

## How to evaluate this candidate

[Offline 3.11](../runs/traces/offline-311-2026-12-19/progress.md) used a relay outside BAND. It ended at BUILD `df9f20c` with no completed measurement or closure on any revision. The next run starts empty. It inherits process controls only. The application, algorithm, tests, failures and decisions must originate in the fresh room.

[İrem’s second run](https://github.com/atacolak/dark-factory/blob/bb3189dcad5685eafa86dfdfcc0cbf0dabc58d80/docs/handoff/2026-12-18-run2-handoff.md) reached a runnable reference in 15 minutes after assignment, down from 51. Its optimizer handoff took 29 minutes after its contract, down from 44. The verifier found a state update that was never invoked. The stage stayed open. Time the first runnable reference separately here. Our integrated BUILD includes both authors, so comparing it directly with a reference-only BUILD would mislead.

The five-seat design separates optimizer and evaluator. Here MLTune does both on a shared machine. MLProof must derive a separate check before reading code, run it against the pinned revision and verify the quantitative claim independently. That reduces dependence on an author's own measurements, with no guarantee of equivalent coverage. The number of seats remains an experimental variable.

This is an opt-in change to the four-seat kit based on the [five-seat mandate format](https://github.com/atacolak/dark-factory/blob/irem/docs/superpowers/specs/2026-12-17-mandate-format.md). [Issue 19](../experiments/bench/reports/Comparison-19.md) proposes a measurement procedure for two different factories. Neither branch requires the other's roles. Never replace mandates in a running room or import records, historical code or private cases into a seat.

- All four files follow the same section order. Ten identical rules come first after the role summary. Each received record has an action and a response. The role tool remains responsible for sender, revision, delivery and closure checks. Effort defaults to the harness setting in this proposal. Confirm the actual model and setting before binding a new seat.
- MLCore starts the reference and makes one real boundary call while MLTune works separately on the interface. A BASELINE receipt identifies a clean packaged revision for early checks. It records the author's claim. Confirm runtime evidence separately. A second or late BASELINE is refused. Only an integrated BUILD can open review for acceptance.
- MLTune checks feasibility and time limits before comparing methods. It estimates attainable improvement where practical and rechecks HEAD between short batches. MLProof exercises a fresh comparison on independently chosen cases. It still shares a machine with the authors. A mandate alone cannot isolate a dataset.
- The reviewer's negative decision can precede measurement. A positive one still requires the same BUILD, MEASURE and isolated report. A post retry with different evidence now fails without sending again. An unresolved delivery stays unresolved.

### Measure the critical path

Time from the last assignment part to BASELINE (15-minute target) and to integrated BUILD separately. Time the optimizer from agreement on the interface to handoff. MLTune hands off after two rounds with no gain or 45 minutes, whichever comes first. It starts with two pairs per variant, caps exploratory batches at ten minutes and checks for a newer revision between batches. Required checks still run in full. The two-repair or two-hour stage budget tells the seats when to report a blocker. These are instructions to the team. A stalled process can outlast them.

BAND may park a fresh host before its first mention. Check its launcher, checkout, model and approval policy. When status masks the model, inspect settings for that exact host session. A parked session must have no existing provider context. Reusing a dormant identity for a new room requires practice mode. The competition packaging guard still applies.

### What stops a bad handoff

- At setup the operator checks the fresh starter, actual seat bindings, private room membership and the Docker view of the selected harness. Changing mounts under a running team can strand a review.
- MLProof sends a small independent check first. BUILD pins its SHA-256 and requires a clean committed package with source, Dockerfile and RUN.md. A digest proves identity only. The reviewer still has to execute the check and explain the result.
- MLTune measures the integrated revision in bounded batches with the same inputs on both sides. Report actual single-request latency and both paired totals. A valid but worse loss remains measurable. An incomplete comparison cannot become MEASURE. A confirmed product fault goes directly to the authors as REPAIR. A failed tool goes to the coordinator as a blocker.
- REPAIR or REJECT rules out that revision. The next attempt requires a new BUILD and fresh decisions. CLOSE requires the latest integrated SHA, valid MEASURE, MLProof ACCEPT, matching isolated report and intact Git history. No elapsed time or reminder can substitute for a decision.
- Only MLFlow runs the foreground watch. Peers receive every decision and can wake the coordinator. There is no automatic recovery from a dead machine or lost unconfirmed delivery.

### Evidence and limits

Against the archive at `acc127b`, retrying changed BUILD, MEASURE, ACCEPT and REJECT evidence returned RECORDED for each in the simulated transport. The candidate refuses all four. The tests cover replay of an unchanged receipt, altered evidence and truncated history. They do not show that a real room lost evidence. The old and candidate mandates both passed the organizer's static mandate checks for Exposure and Toy at kickoff `4c87496`. The four new structure tests enforce local conventions only.

The longer role instructions increase the context per seat. This is a potential context cost. No model spend, latency reduction or product improvement has been measured for these instructions. The previous deployment history below describes earlier kits only.

For a future [shared comparison](../experiments/bench/reports/Comparison-19.md), require a clean room and passing clone replay first. Compare the same committed draw of 13 quarters (3, 3, 3, 4) against the same reference and limits. Report incomplete quarters before comparing losses. Average within stages and then apply weights of 10%, 20%, 30% and 40%. Keep per-profile regressions, late calls, total time, operator interventions and spend visible. The earlier 12-case panel cannot stand in for this comparison. No winner or official score follows from a development panel.

## Division of work

| Seat | Outcome | Evidence |
|---|---|---|
| MLFlow | Distribute one complete brief to all three peers. Resolve blockers. Open only the next authorized stage. | Numbered parts, one closure per accepted revision, or a documented stop |
| MLCore | Start the reference, agree the interface with MLTune, integrate both contributions and exercise the boundary. | Authored commits, assumptions, checks and a BUILD naming the clean revision |
| MLTune | Develop a distinct feature in parallel and evaluate the integrated revision. Take a new responsibility when the carried component is stable. | Component handoff, authored changes, paired observations and limitations in MEASURE |
| MLProof | Derive acceptance conditions before reading implementation. Test a separate checkout. | Independent report and a reasoned ACCEPT or a reproducible REJECT |

Review and measurement start on the same BUILD. A real defect can go back immediately. A positive decision waits for the matching measurement. Stagger timing-sensitive loads on shared hardware. If changes are needed the authors add a new commit. Previous decisions never transfer to the new revision. One direct interface agreement is more useful than repeated acknowledgements. Do not manufacture disagreement or pad a contribution with cosmetic commits.

The Flow tool checks distribution to the other three identities for every assignment, handoff, review and closure. The operator preflight records the starting commit. The current kit checks that it and every published BASELINE and BUILD remain ancestors of the integrated commit. The check examines intervening commits for changes to mandates and any other numbered stage, including an edit followed by a revert. It refuses tracked symlinks and nested Git repositories in the current stage. These checks do not attest to authorship or detect unrecorded work outside Git.

## Candidate changes after rehearsal 3.5

The 3.5 development dispatch reached three peers in full and each peer verified it. The coordinator tagged the owner with a waiting status. No owner answer was needed. The next mandate distinguishes a waiting state from an outward reply. Continue to audit text and attention separately.

A separate [second-stage replay](../experiments/bench/dev33/stage2/README.md) found two blind spots. Small per-call delays dominated an entire workload. Typical inputs also hid a narrow-screen failure. The next instructions assign total-duration checks to the measuring author and real rendered boundary checks to the builder and reviewer. Distinguish an ergonomic improvement from a failed requirement. These changes are for a new practice room. The current rooms retain their original mandates. No implementation, experimental setting or numerical target from the replay is an input to those rooms.

## What the evaluator can see

The organizer publishes a simulator and sample checks. Earlier development seats opened some samples directly. See the [historical evidence](../runs/traces/README.md). Keep that archive outside every agent workspace.

For a fresh 3.6 rehearsal, only MLProof invokes the published suite. The [guest launcher](../infra/vm/launch) gives MLFlow, MLCore and MLTune read access to the specifications, simulator modules and toolchain while withholding sample and fixture file contents. MLProof needs access because the original harness hashes test files in its calling process. OpenCode rules deny direct sample paths through the read and shell tools for all four roles. Use the aggregate report and reproduce failures independently from the specification. Do not relay sample inputs or raw failure logs into the room.

The launcher checks ordinary filesystem reads for the three restricted roles. The [synthetic ACP probe](../infra/vm/probe.py) exercises both direct file and shell requests with a fake sample under the reviewer role. These checks reduce accidental exposure. They cannot prove complete blindness. The reviewer process can still read the files, and a shared Docker daemon, worktree, logs and network are outside this protection. Scope material to the current stage by procedure. The filesystem rules do not enforce stage order. These changes apply to new OpenCode launches, not existing rooms or other runtimes.

During development, stage 3 of room 3.3 closed with timings and passing audits but without a paired loss comparison. For the next rehearsal, the measuring author selects fresh inputs after the integrated revision is fixed. The reviewer asks for any missing paired results. Reusing the same simulator still limits conclusions about unfamiliar workloads. Test this handoff in a fresh room before claiming it worked.

## Measured development baseline

The previous assisted run closed its first stage on 16 December 2026 after 2 h 59 min. The first rejection to the repaired BUILD took 82 min 45 s, including a human wake-up. The repaired BUILD to MEASURE took 19 min 58 s. Independent acceptance followed 60 s later and closure another 2 s later. That recovery interval motivated the one-time repair watch. The new trial must establish whether it works in a live room.

| Previous role | Completed records with usage | Reported tokens | Cache reads included |
|---|---:|---:|---:|
| R3Flow | 45 | 1,877,514 | 1,732,608 |
| R3Core | 161 | 16,369,393 | 15,444,480 |
| R3Tune | 200 | 17,460,444 | 16,592,768 |
| R3Proof | 122 | 11,962,626 | 10,989,056 |
| Total | 528 | 47,669,977 | 44,758,912 |

The provider was OpenCode Go with deepseek-v4.1-flash. Counts come from the four dedicated OpenCode stores for records created and last updated between the first owner task and the first closure, with a positive reported total. Cache reads are already included. Discarded gateway attempts and calls crossing the boundary may be missing. OpenCode reported zero in its cost field. Actual billed spend is unknown. For judged work retain the provider statement and report actual spend and coverage separately. Run the organizer's usage command as well, even though it omits OpenCode.

[Development evidence](../experiments/bench/dev33/closure.json) records 4 retained commits from the integrating author and 2 from the component author. Their additions outside tests were 1,966 and 291 lines respectively. These counts flag a possible imbalance. They cannot measure effort or quality. The original room and unchanged official session export are required for an authorship audit.

The separate 3.4 rehearsal started on 16 December at 19:06:12 Melbourne time with a new repository and empty provider state. Four previously parked development identities were bound to new launchers. Their earlier room bindings stayed dormant. This tests the factory in development. Use the strict preflight and fresh identities for a judged run.

### Ownership experiment for 3.5

At the 3.4 development checkpoint `db44e45`, the two authors had added 1,714 and 214 lines outside tests since `81b6782`. The integrating author also prepared the decision inputs, owned the reference behavior and validated the result. This left a narrow interface for the second author. The new assignment moves behavior-specific preparation and the reference comparison to the second author. The integrating author still checks results independently. There is no target line ratio. Review the actual ownership of working behavior, interaction checks, defects found and time to a verified BUILD. Compare equivalent stages and exclude the copied predecessor. This is an unmeasured change.

## Human contact checks for 3.5

At 19:10:14 Melbourne time on 16 December, the 3.4 coordinator opened a BAND question addressed to the owner. No answer was sent. The team continued. The participant guide rules out asking for a decision, even before any reply. Treat that run as development evidence only. A single owner text is insufficient evidence of autonomy. The question appeared under `attention`, outside the text history. Ordinary owner mentions require separate review and by themselves do not establish human input.

Use the [guest launch template](../infra/vm/launch) only in a fresh disposable x86-64 Linux guest with Landlock ABI 3 or newer and the paths below. In the operator checkout run `python3 ../infra/vm/probe.py` with OpenCode 1.19.6 installed at /usr/local/bin/opencode. It uses local ACP, a synthetic MCP server and a loopback model stand-in. The control exposed the BAND question tool. With the launcher, the model request omitted that tool and retained the same other 12 tools including the silent end-turn tool. The native question permission is denied too. This does not test a hosted BAND session, prohibit arbitrary shell messages or detect every possible request in free text. Retest when the runtime or tool names change.

The [installation procedure](#separate-integration-rehearsal) stages this launcher and four role symlinks. In BAND use the absolute path of the corresponding symlink with the `acp` argument.

Each seat has separate OpenCode data, cache and state directories. The launcher keeps the factory and kickoff read-only. It assumes a guest-local Docker daemon and a dedicated guest OpenCode configuration with no extra instructions, other credentials or saved context. The guest is the isolation boundary. Seat-level path restrictions alone do not isolate Docker, the network or a shared operating-system account.

During operator preflight both text and attention channels must be empty apart from permitted setup events. After dispatch, from the operator checkout run `python3 -B audit.py "$ROOT/factory/room.json"`. It reads both channels through all pages without sending. An exit status of one calls for review. The output distinguishes owner text count, agent mentions, direct questions and other attention records. Inspect the full official event export and approvals separately. The audit cannot certify eligibility. Keep audit.py and the ACP probe outside seat workspaces. Never change an active room to repair its record.

### Measuring OpenCode use

Use a dedicated state directory per seat per run. On the operator side set START and END to the original dispatch and confirmed closure timestamps with UTC offsets. This query reproduced the four counts above. It prints the model, count, total tokens and cached reads per seat. A missing row requires investigation. It cannot reconstruct the bill.

```sh
python3 -B - "$ROOT" "$START" "$END" <<'PY'
import datetime as dt, json, pathlib, sqlite3, sys
root=pathlib.Path(sys.argv[1])
start,end=[int(dt.datetime.fromisoformat(v).timestamp()*1000) for v in sys.argv[2:4]]
assert start<end
for role in json.loads((root/'factory/room.json').read_text())['ids']:
    db=root/'state'/role.lower()/'data/opencode/opencode.db'
    with sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True) as con:
        rows=con.execute("""
          SELECT json_extract(data,'$.modelID'),count(*),
                 sum(json_extract(data,'$.tokens.total')),
                 sum(json_extract(data,'$.tokens.cache.read'))
          FROM message
          WHERE time_created>=? AND time_updated<=?
                AND json_extract(data,'$.tokens.total')>0
          GROUP BY 1""",(start,end)).fetchall()
    print(role,rows or 'missing')
PY
```

## Recovery in 3.4

A rejection first returns control to the coordinator to route the discrepancy. The coordinator then starts one foreground watch for that rejection. After 900 seconds without a replacement BUILD, it can request resumption once from the integrating author. The request is tied to the rejected revision even when a component commit moves HEAD. It cannot produce evidence, accept a change, or wake a room after a complete outage. Evidence for a replacement revision must be fresh.

During 3.3 a handoff revision was amended. For a fresh, disposable development checkout using the default Git hooks directory, install the optional local [reference-transaction](reference-transaction) hook before dispatch. It refuses non-fast-forward branch updates even with commit --no-verify. It cannot enforce authorship, branch selection or prevent deliberate bypass. Never install it in an existing team repository. With the working directory set to the factory kit and REPO set to the new checkout, use this on Linux.

```sh
test -d "$REPO/.git" &&
  ! git -C "$REPO" config --get core.hooksPath &&
  test ! -e "$REPO/.git/hooks/reference-transaction" &&
  test ! -L "$REPO/.git/hooks/reference-transaction" &&
  install -D -m 0755 reference-transaction "$REPO/.git/hooks/reference-transaction"
```

The 3.3 development run needed an operator wake-up and is ineligible for submission. The kit retains a strict one-dispatch policy. Archive results, experiment code and prior workspace state stay out of the room. The new guidance covers boundary checks and bounded paired experiments without specifying a solution.

## Role-owned handoffs in 3.3

In the 3.2 rehearsal the integrating author announced a full revision in ordinary prose. The second author wrote a measurement to disk. Neither produced a recognized receipt, so the coordinator timed out in WAIT_AUTHORS despite activity. No result or chat from that rehearsal is an input to a new run.

Run the following from the result checkout. Supply the actual evidence on standard input. Use the checked commit ID or an unambiguous 7–40 character prefix. Choose the verb yourself.

```sh
python3 ../../factory/advance.py ../../factory/room.json --post VERB N SHA < /absolute/path/to/evidence.txt
```

MLCore owns BUILD, MLTune owns MEASURE or REPAIR and MLProof alone owns ACCEPT or REJECT. The tool verifies the live sender, open assignment, clean tree, checked commit and prerequisites. It adds the full revision and three mentions. Each sender has an independent lock and pending intent. RECORDED means the room contains the receipt, including on retry. The authors remain responsible for their evidence. The tool cannot prove that a written claim is true. Acceptance still requires both handoffs and the matching completed isolated report. Rejection requires BUILD. A repaired revision needs fresh evidence.

A plain BUILD announcement naming the complete current commit and addressing MLFlow triggers at most one targeted correction on coordinator delivery. An expired watch can ask for missing measurement or independent review. Requests cannot supply evidence or close a stage. The coordinator must be awake to issue requests. There is no background process. Use an explicit new dispatch only for a fresh run.

For development only, `prepare.py --practice-reuse` permits parked identities when every previous room is dormant with a different workspace and launcher. The new room needs a distinct launch command, exact workspace and no existing provider session. Use fresh per-role runtime storage, retain only current room access in the workflow, block old work paths and install the new mandates. Identity reuse is recorded in room.json. It cannot establish server-side isolation from a previous room. Use the strict default and new identities for a judged run.

## Development changes after v3.1

- BAND 0.6.3 can return permission events in a text query. Preflight permits only permission setup by one of the four verified seats in this room before dispatch. Existing work still blocks setup.
- After the last numbered part, a recipient can run `python3 ../../factory/advance.py ../../factory/room.json --verify-parts N` from the result checkout. This uses the same assignment and receipt validation as the coordinator. It reads the room once, checks the registered sender, recipients, ordering and exact content, and never sends. Wait on `INCOMPLETE`. Treat any error or stage mismatch as unresolved. Only `VERIFIED` permits starting work. This avoids a second text generation of the entire specification.
- Time one end-to-end sample before scheduling a series. Measure recurring overhead separately from decision quality. When measuring an objective, include a simple control alongside the required reference if they differ. An improvement over a weak reference can hide a regression against a simpler alternative. Choose on development cases and report the reserved panel once.
- The 3.3 development room used the permission fix and its own four seat names. The 3.4 room uses the new recipient and history checks. Do not replace mandates or templates mid-run.

## Exposure development replay

The reviewer identified a slow read after the first isolated suite passed. The integration seat made a targeted change. A handoff prefixed with direct mentions did not match the required marker. The coordinator requested a corrected record and received it. Keep the first line exact. The offline replay checks that a repeated BUILD for the repaired revision cannot inherit the earlier MEASURE or permit early access to the next assignment. The [paired load test](../experiments/bench/dev31/README.md) runs outside the room.

## What broke

The first run's integrated build and measurement were available before the reviewer accepted a8227c8. The coordinator lost its turn before posting the close. Restoring the provider session alone did not finish that step. A live process, an empty queue and an accepted build each answer different questions.

## Changes after the first real transport trial

The measurement seat tried the coordinator command from the shared brief. The identity gate refused it. The command now lives only in the coordinator mandate. All three peers still receive the complete assignment and specification. Initial preparation binds the owner and exactly four agent identities and checks their workspace and room associations. Keep these five participants for the full rehearsal. Preflight parses the Band 0.6.3 human participant display and fails on unfamiliar output. Never reuse an older binding.

The same roles and verifier support both practice and Exposure. The track is pinned to the room and the selected task template is hashed. Prior reports from a different track cannot establish acceptance. Assignments use up to 7,200 characters per chunk. This reduces messages for long assignments without dropping any requirements. Only run this revision in a new room.

The practice state component occupied 452 bytes while the initial experiment driver alone reached 20,152 bytes before integration. The revised author mandate separates the component commit from the later integrated measurement and reserves optimization experiments for explicit quantitative objectives. This change is a hypothesis pending a matched agent run.

For carried-forward components the authors may demonstrate unchanged content with matching Git blob IDs and an unchanged contract. A copy commit is sufficient for this preliminary handoff. Both measurement and review still require the new integrated revision. This avoids repetitive confirmation or filler commits when a requirement affects only another component.

The rehearsal took 362 seconds from BUILD to MEASURE and 666 seconds from BUILD to ACCEPT. The initial ten-minute watch had already ended. The first closure lacked a mention. BAND rejected the unaddressed message during recovery. The coordinator recovered in the rehearsal by posting a separate addressed closure and removing the pending markers. This recovery violated the intended delivery protocol. Treat it as a failure of the first transport design. In the new revision CLOSE explicitly addresses the same peers as the assignment. The CLI validates that recipient line and transport tests reject an unaddressed message. A failed ambiguous attempt remains blocked until the exact body is seen. The bounded wait covers 15 minutes, with no extension on silence. A timing replay exercises the observed delays.

The in-flight practice room started with the earlier mandates, a 600-second watch and 4,800-character parts. After the first stage, only the outgoing recipient line was patched on its rehearsal transport. That run is a development trial with maintenance, not evidence of a clean run of this entire package. The scored room and its software were kept separate.

## How the new handoff works

MLTune first sends a plain component handoff to MLCore. MLCore then posts BUILD with the integrated revision. MLTune posts MEASURE for that revision and MLProof makes the independent ACCEPT or REJECT decision. These are ordinary room messages attributed by BAND sender ID. A name or quoted message has no authority. The tool checks record shape and attribution. The agents still have to evaluate the substantive evidence. An author cannot accept its own change.

MLFlow is the only coordinator. As soon as the first author reports the integrated revision, it can wait inside one foreground command for up to 900 seconds. A valid acceptance can then finish the handoff without a second inference. The command compares all three revisions, clean Git HEAD, previous folder trees and isolated report. It demands full passing suites for this rehearsal. Higher probes are separate. Only after the room shows the close does it read the next specification. It copies the full original task and current specification in numbered chunks with a common SHA-256. Each chunk addresses all three seats.

The room records the decisions. Git records the work. The isolated report records the tests. A per-room file lock serializes attempts. A pending file contains only an outgoing digest. A process death after delivery is reconciled from the next read. A death before delivery can leave an unresolved intent. BAND send has no documented idempotency key in the installed CLI. When delivery is uncertain, do not delete the intent or guess. Inspect the room. If the original cannot be confirmed, stop the rehearsal and keep the evidence. Earlier delivered chunks are never blindly resent.

If a review arrives after the bounded wait, the reviewer mentions both MLFlow and MLCore. MLCore supplies a single independent freeze confirmation if a required transition is missing. On wake MLFlow re-reads the receipts. If no seat wakes after a total outage there is no background service to force a transition. No observer, outside model, manual hint or hidden prompt is used to continue the run.

## Local check

The local tests cover room delivery, recovery, revision checks and detection of owner contact. A separate replay checked all four original toy revisions and their cumulative isolated reports against the new Git checks. That replay exercises historical evidence and cannot demonstrate a new live four-stage completion.

Run `python3 -B -m unittest -v` here using Linux, Python 3.11+ and Git. The tests use disposable Git history and a simulated BAND transport. test_chain.py launches the command as a new process with a local BAND stand-in on PATH. It installs the packet in a temporary workspace and exercises four invented briefs, a rejected integration, a replacement, 12-message pages, four simulated post-send crashes and a fresh-clone review. With `KICKOFF` set to a trusted organizer checkout and its dependencies installed, the same test runs the organizer's static check on its disposable fixture. The run must reconstruct every byte and issue exactly one closure for each revision. The exercise never runs the product or later official suites.

sample-report.json holds a field projection of the isolated stage 1 report. The released CLI emits string stage IDs. The previous numeric fixture hid a mismatch that broke 12 of the original 28 tests on the real projection. This rehearsal requires schema 2, the selected track, complete cumulative suites, clean counters and full share. This local quality bar exceeds the event minimum. The tool attributes evidence by sender and checks the report fields. It cannot attest to the truth of a measurement or the origin of a file on shared writable storage. Keep test code, sample reports, this retrospective and all prior performance work away from the new seats. Only prepare.py, advance.py, the four mandates and the selected task template are runtime inputs.

A delayed message about an old revision cannot erase a vote about the current candidate. A rejected revision stays rejected. Changed records on overlapping pages fail closed. Before the next specification is used again, the tool revalidates previous report files.  The timing fixture uses the observed 309-second gap. The old room did not have typed V3 messages. Replaying that timing is a counterfactual test. It does not claim a closure in the original room.

## Separate integration rehearsal

Run these steps only for a newly authorized room in an isolated guest. Use a new workspace under the guest home. Keep the operator checkout, credentials, private evaluation and previous work outside the seats' view. The starter contains only mandates. The installer refuses an existing destination and creates no agents, room or messages.

From the operator checkout root with the organizer release available locally, stage the packet and a clean kickoff. The guest needs Git, Python 3.12, `flock`, a local Docker daemon, BAND Desktop and CLI, OpenCode and an isolated provider configuration. See the [launcher limits](#human-contact-checks-for-35). Match the runtime to all four mandate headers.

```sh
set -eu
: "${KICKOFF:?path to a local organizer checkout}"
ROOT=/home/lab/work
python3 -B factory/prepare.py --install --root "$ROOT" --track exposure
KIT="$ROOT/starfield-buildathon-2026"
git clone --no-local -- "$KICKOFF" "$KIT"
git -C "$KIT" checkout --detach eaa253c6a54a2c5bb65bc094519f5508f76f1979
```

Install the [organizer dependencies](https://github.com/band-ai/starfield-buildathon-2026/blob/eaa253c6a54a2c5bb65bc094519f5508f76f1979/docs/participant-guide.md) in `$KIT/.venv`. Prepare the official runner image before dispatch. Use a separate fresh root and the toy template for a transport rehearsal.

```sh
set -eu
docker build -t df-harness-runner "$KIT/harness"
for seat in mlflow mlcore mltune mlproof
do
    "$ROOT/$seat" --test
done
```

Create one fresh private room with only the owner and four new seats named MLFlow, MLCore, MLTune and MLProof. Each uses its matching mandate, isolated runtime, own Git identity and `$ROOT/band-work/result` as working directory. Check real permissions, allowed model, recording, cost metering and event rules for coordinator tooling before dispatch. From the operator terminal bind the empty room using the actual session scopes in order.

```sh
python3 -B "$ROOT/factory/prepare.py" "$ROOM" --root "$ROOT" --track exposure \
    --sessions "$FLOW" "$CORE" "$TUNE" "$PROOF"
```

Only the owner sends the prepared `dispatch.txt` once, with a real mention of MLFlow. No approvals, hints, steering or restarts follow. MLFlow owns `--deliver`, with `--watch 900` after assignment and on relevant handoffs. Every other seat uses its own receipt commands. Keep the binding, control state and probe and proof directories private. Preserve unresolved intents. A failed stage remains a failure.

## Review an Exposure entry

1. After the run ends, keep the original Git history and the accepted stage folders in a separate local package clone. Each stage must contain the complete runnable source, Dockerfile and RUN.md. Retain all failures privately. Never relabel work from outside BAND or edit a closed tree.
2. Add a team README and a run-specific FACTORY.md with the actual seats, the full coordinator procedure, measured wall time, model usage, spend, handoffs, rejected revisions, repairs and limits. Keep this archive out of the package. Review the human-contact audit and any approvals.
3. Download the original full session from BAND and save it unchanged as `room.json` at the package root. The private `factory/room.json` is a binding and must never be published. Run `python -m harness usage <workspace> --out <package>/usage.json` in the organizer environment. It cannot account for OpenCode. [Report its measured totals separately](#measuring-opencode-use). Zero captured sessions do not imply zero cost.
4. Review the complete history and download for private material before any public action. Block release if unsafe. Commit only the approved package locally. Run this from the original operator checkout with an unused external output directory and the organizer's Python environment.

```sh
"$KIT/.venv/bin/python" -B factory/entry.py "$PACKAGE" "$ROOT/factory/room.json" \
    "$ROOT/band-work/checks/live" "$KIT" --out "$NEW_OUTPUT"
```

The tool clones locally, matches the full export to the original dispatch, replays decisions, checks each frozen tree against its revision and private report, then runs `harness check`. With `--out` it also builds and runs the clone in isolated mode for every submitted stage. All reported claims must refer to the packaged HEAD. Without that flag the check is static. No code is pushed or submitted. A passing check cannot certify authenticity, authorship, manual UI quality or eligibility. A separate blind comparison, visual review, recording, presentation and explicit release decision remain outside the tool.
