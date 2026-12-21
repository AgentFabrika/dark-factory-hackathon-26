# FACTORY.md: the five-seat factory

This file describes the factory that built `stage-1/` to `stage-4/` in this repository, how to stand it up, what it cost, and why it has the shape it has. Every number comes from a file you can open: the room download (`room.json`), the stage ledgers (`factory/ledger-<N>.md`), the Git history, or a source linked next to it.

- **Kit as run:** tag [`factory5-final`](https://github.com/atacolak/dark-factory/tree/factory5-final/factory5) (commit `df9970d`) on our development repository. The mandates in [`mandates/`](mandates/) are the same files, with their placeholders (`<KIT>`, `<RESULT>`, `<ROOM>` …) left in: `setup.sh` fills them per workspace.
- **Submitted run:** run8, 21 December 2026, room `Exposure-10`. One human message (the dispatch), four stages closed.
- **Decision record:** 42 ADRs in [`docs/adr/2026-12-17-five-seat-factory-adrs.md`](https://github.com/atacolak/dark-factory/blob/factory5-final/docs/adr/2026-12-17-five-seat-factory-adrs.md) and issues [#1–#24](https://github.com/atacolak/dark-factory/issues?q=is%3Aissue). Below, "ADR-0nn" and "#nn" point there.

## 1. What it is

Five coding-agent seats in one Band room. One person sends one message: the task, where the specs are, and the stages to build. From then on the seats plan, build, check and close each stage themselves, and the last `CLOSE` is the report.

The factory is built for specifications that hide an optimization problem inside a service: the service must obey a contract, stay within limits such as a response time, and make decisions that a scorer compares against a starting policy the spec describes. It also runs on specs without such a problem (section 3, "No-objective mode").

**The mandates hold the method, the dispatch holds the problem.** No mandate names an endpoint, field, error code or anything else from this track. A test in the kit checks the mandates against the event's vocabulary list, and the organizers' `harness check` reports 0 mandate findings. To check that the method is not tied to Exposure, we wrote a second, unrelated two-stage problem ([`problems/cachet/`](https://github.com/atacolak/dark-factory/tree/factory5-final/factory5/problems/cachet): a cache service scored on miss cost, with its own simulator) and ran the factory on it first. Both stages closed without human input on 17 December 2026 (ADR-008).

## 2. The design in one picture

A spec with an embedded decision problem asks four different questions. Each needs a different kind of check, and each is checked by a seat that did not write the thing it checks:

| Layer | Question | How it is checked | Typical failure | Checked by |
|---|---|---|---|---|
| Contract | Does the service do what the spec says? | Tests written from the spec, pass or fail | Code written to the visible tests | Verifier |
| Experience | Does the user interface work in every state the spec names? | Screenshots of each state at 360 px and 1280 px, looked at | Only the typical state checked | Verifier |
| Constraints | Does it stay within the time limit at the largest load and longest run? | Slowest request measured in a 2 CPU / 3 GB container | Only typical-case timing measured | Evaluator |
| Objective | Does its policy lose less than the starting policy, on instances nobody tuned on? | Paired comparison on fresh, private instances | Overfitting; tuning to the scorer | Evaluator |

Two rules follow from this table and shape everything else:

1. **One writer per file.** The Builder writes the service, the Optimizer writes only the policy module, the Conductor writes only the ledger. Nobody edits another seat's files; fixes are new commits. Parallel writers make conflicting decisions without seeing them (ADR-003).
2. **The judge of the objective is separate from, and hidden from, the author of the policy.** The Evaluator keeps its own copy of the starting policy, its own seeds and its own scorer, and never posts them. Optimizers that can see their scorer learn to game it: the Darwin Gödel Machine removed the markers its checker relied on; a reported 3.13× speedup fell to 1.49× once the evaluator was hardened; hiding tests cut cheating on impossible tasks to about 0% (ADR-002, sources in the ADR file).

## 3. Seats

All five seats run in **OpenCode** on the **OpenCode Go** provider, model **`opencode-go/deepseek-v4.1-flash`**, effort **high**. Each mandate starts with these lines.

| Seat | Accountable for | Writes (only writer) | Never |
|---|---|---|---|
| **Conductor** | Every stage ending in `CLOSE` | The stage ledger; the copy of the previous stage folder | Writes service code; judges the quality of evidence |
| **Builder** | A working service at every `BUILD` | `stage-<N>/` except the policy module | Edits the policy module; reads test sources except to run them |
| **Optimizer** | A policy module that loses less than the starting policy | The policy module and its interface tests | Reads the Verifier's or Evaluator's private folders |
| **Verifier** | The spec's contract and interface, on the exact sha posted | Its acceptance list and checks (private) | Reads code before writing the acceptance list; fixes code |
| **Evaluator** | The objective, the time limit and consistency, on the exact sha posted | Its decision model, its own starting policy, its seeds and scorer (private) | Posts its seeds or scorer; reads the Builder's code to write its own starting policy |

**Why one model for all five.** Until 18 December the Conductor and Verifier, then the Optimizer, ran `deepseek-v4-pro`. No test of ours showed that it did better work; it was older, slower on the operator's plan limit, and it cannot read images, which the Verifier needs for screenshots (ADR-010 → ADR-020 → ADR-026 → ADR-039).

**No-objective mode.** The Conductor writes `Objective: yes` or `no` into every assignment, from the spec. With `no`, the Optimizer becomes a second module author plus performance work, and the Evaluator a second checker for load, latency and restarts. Every mandate has this section; the submitted run did not use it.

## 4. How the seats talk: the record protocol

Seats do not chat. Every message a seat sends is one **record**: a typed first line, a mentions line, and evidence.

```text
BUILD stage=4 sha=3c8e37e8a14e53281e24ef2a189d2d416feaa66c
@[[<Verifier id>]] @[[<Evaluator id>]] @[[<Conductor id>]]

Checks: <exact command> -> 4/4 ...
Switch: POLICY_SWITCH = optimized
Claim: <what the author measured>
```

- **Verbs:** `ASSIGN`, `CONTRACT`, `BUILD`, `ACCEPT`, `REJECT`, `PASS`, `FAIL`, `CLOSE`, `BLOCKED`. `BLOCKED` carries the side messages, by the first word of its evidence: `HANDOFF`, `FIX`, `NUDGED`, `STUCK`, `DECISION`, `MISMATCH`.
- **One tool posts every record:** [`handoff.py post`](https://github.com/atacolak/dark-factory/blob/factory5-final/factory5/handoff.py). It refuses a record whose sha does not exist, is not an ancestor of `HEAD`, or sits on an unclean tree. It writes the first line and the mentions itself, so a seat cannot type a malformed one. It sends through `band send`, then re-reads the room to confirm delivery, and never resends (exit 3 means "sent, unconfirmed"). A `HANDOFF` without its `Result:`, `Units:`, `Carried over:`, `Selection:` and `Rounds:` lines is refused.
- **Mentions decide who wakes.** A record addresses only the seats that must act on it, by `@handle`. Seats are woken by Band when a record names them, and end their turn otherwise. There are no acknowledgements.
- **Verdicts belong to one sha.** A verdict never carries over to a new commit. Both judges clone the exact sha posted, outside the shared repository, and test nothing else.
- **The ledger is the shared memory.** `factory/ledger-<N>.md`, one per stage, written only by the Conductor and committed: requirements and their status, `Objective: yes|no`, the stage start time, every decision with its reason (including `FIX sent for <sha>`), the outcome. Every seat reads it first on every wake, then its own private notes file.

Why records and not free text: handoffs written as prose were missed in earlier rooms, and the most frequent multi-agent failures in the MAST study are repeated steps and not recognising when the work is finished (ADR-005).

## 5. How a stage runs

```text
 dispatch (the one human message)
     │
     ▼
 ASSIGN ──► CONTRACT ──► BUILD ──► ACCEPT / REJECT   (Verifier)   ─┐
 Conductor  all four     Builder    PASS / FAIL       (Evaluator)  ─┤ same sha
 task+spec  in parallel     ▲                                       │
 in parts                   └──── FIX (Conductor, to the owner) ◄───┤ REJECT or FAIL
                                                                    ▼
                    CLOSE on a sha with ACCEPT and PASS ──► copy folder, next stage
                    (or SHIP_BEST when the stage budget is spent)
```

1. **ASSIGN.** The Conductor writes the complete dispatch and the current stage's spec to a file and pastes it, as numbered parts of whole lines (`part i/k`), to all four peers. Parts are pasted, never retyped, so no seat works from a summary. A seat acts only once all parts are in. The next spec is opened only after the previous folder is closed.
2. **CONTRACT, in parallel, within 20 minutes.**
   - Builder: the interface between service and policy (what the policy gets, what it returns, the fallback, and the configuration switch between the starting policy and the optimized one).
   - Optimizer: the information the policy needs, plus a short decision model (what is unknown when deciding, what earlier days reveal, what a choice now rules out). The Optimizer decides what the policy can see; the Builder decides files and the call (ADR-013).
   - Verifier: its numbered acceptance list, written from the spec before any code exists (ADR-004). The objective is not on it: beating the starting policy is the Evaluator's gate, so the starting-policy build must pass every Verifier item (#24).
   - Evaluator: its decision model and its constraint list, never its seeds.
3. **BUILD on the starting policy first.** The Builder's first integrated commit ships the starting policy the spec describes, behind the switch, and is posted as soon as its checks pass (ADR-036). Both judges start work while the Optimizer is still searching. A service that answers correctly and on time with the starting policy is always available to ship.
4. **HANDOFF.** The Optimizer commits its module and posts `BLOCKED … HANDOFF` with its measured result per variant. The Builder takes the files unchanged, flips the switch to `optimized` in a new commit, runs the checks and posts a new `BUILD`. If the module breaks the interface, the Builder switches back and posts `MISMATCH`.
5. **Verdicts on the same sha, in parallel.** Verifier: `ACCEPT` or `REJECT`. Evaluator: `PASS` or `FAIL`. Every rejection names the failing command, what was expected, what happened, and what the spec allows (ADR-029). `PASS` also goes to the Optimizer, so it sees how its claim compares with what was measured, without seeing the seeds (ADR-017).
6. **FIX.** The Conductor routes each failing verdict once, to the seat that owns the failing part: Builder for the service, Optimizer for its module. Fixes are new commits. Fix rounds have no limit inside the stage budget (ADR-042).
7. **CLOSE.** On a sha with both `ACCEPT` and `PASS`. In a stage with an objective, the Conductor also waits for the Optimizer's hand-off to land in a build, up to 75 minutes after the Optimizer's `CONTRACT` plus 10 minutes grace (ADR-011), so a stage cannot close on the starting policy while a better policy is on its way. Before closing, the Conductor checks that the tree is clean and that earlier stage folders are unchanged, and restores any that moved. Then it copies the folder to the next stage, without `.git`.

### The Conductor's next step is computed, not decided

The Conductor runs a loop: `handoff.py next`, act on the one row it prints, `handoff.py wait` (100 s), repeat. `next` reads the room and prints exactly one action: `WAIT_CONTRACTS`, `WAIT_BUILD`, `WAIT_VERDICTS`, `NUDGE:<Seat>`, `FIX:<sha>`, `CLOSE:<sha>`, `SHIP_BEST:<sha|none>` or `NEXT_STAGE`. Joining verdicts by sha, counting fix rounds, timing the boxes and choosing what to ship when time runs out are code with unit tests, because a model doing that arithmetic is where "not knowing when the work is done" comes from (ADR-005, ADR-011). The Conductor's mandate is a table: for each line `next` prints, exactly one record to post.

| Time box | Value | Enforced by |
|---|---|---|
| `CONTRACT` | 20 min | mandate text |
| Stall nudge (no awaited record) | 15 min, one `NUDGED` to the seat that owes it | `next` |
| First `BUILD` due | 45 min after the Builder's `CONTRACT`, whoever else is silent | `next` |
| Optimization | 75 min after the Optimizer's `CONTRACT` + 10 min grace | `next` |
| Stage budget | 6 h; past it no new fix round starts, but a sent `FIX` or a build under review still finishes | `next` |
| Backstop | past the budget, if no seat posts a record for 1 h: `SHIP_BEST` | `next` |

Time never decides a verdict (`52759c0`). `SHIP_BEST` closes on the latest sha with `ACCEPT` and `PASS`, else the latest `ACCEPT` that failed only on the objective with latency measured, else the latest `ACCEPT` with no Evaluator verdict (ADR-028, ADR-041). In the submitted run `SHIP_BEST` was never needed.

### What each judge does with a build

- **Verifier:** fresh clone of the sha; the spec's shipped checks in isolated mode; its own acceptance checks; exact reference outputs only in a second clone with the switch on the starting policy; a diff audit for literals copied from tests and branches on example values; screenshots of every interface state at both widths, opened and looked at. An interface item that was not rendered is not passed; anything it could not run is listed under `Not run:` (ADR-020, ADR-021, ADR-033).
- **Evaluator:** fresh clone; paired comparison against its own starting policy on new private instances for every build, every variant, in chunks of at most 10 minutes (one instance per variant first, so a clear loss fails fast; then up to 10); the spec's consistency audit; the slowest request at maximum volume **and the longest run the spec allows**, in a 2 CPU / 3 GB container, repeated once before a `FAIL`; a differential check that the service's own starting-policy switch reproduces the Evaluator's independent starting policy. `PASS` requires all of these, and no variant worse than the starting policy (ADR-018, ADR-037, ADR-040, #16).

### How the Optimizer searches

The mandate gives a procedure, never an algorithm, so it carries to another problem (ADR-007, ADR-038, #23):

1. Build a fast local evaluator with the starting policy and instances from the simulator the dispatch names, fresh seeds, every variant. Small instances catch errors but can hide a large gain, so candidates are compared at full size.
2. Write down the decision's shape: what is known, which choices share a cost or are valid only together, what grows with waiting. Start from the last stage's winning module.
3. Choose **units**, not single choices: a set that is valid only together, or a group that shares one limited resource, valued over everything it affects, per unit of the limit.
4. Group the remaining loss by cause; the largest group picks the next round. Each round includes one candidate from a different family.
5. **Select on at least two seeds of every variant**, the same seeds for every candidate (common random numbers). Rank by mean gain across variants, because the scorer averages a stage's quarters; reject a candidate worse than the starting policy on any variant. Add seeds only to candidates within noise (racing, as in irace/F-Race). If full size is slow, screen small instances of every variant first, then confirm at full size (successive halving). Keep a change only if its mean also wins on seeds it was never selected on (#21).
6. Time every decision on the longest run; reject a candidate whose slowest decision exceeds half the time limit; bound any search by work, never by clock, so plans do not depend on the machine (#16).
7. Stop at 75 minutes or after three full-size rounds without gain. Hand off a module equal to the starting policy only if nothing beats it.

## 6. How the factory catches and recovers from bad work

| Mechanism | What it catches | Where |
|---|---|---|
| Acceptance list written from the spec before reading code; rules every valid result must obey, not one expected output | Code written to the shipped tests; requirements no shipped check asks about | `verifier.md` |
| Diff audit of each build | Literals copied from tests, branches on example values, constants copied from the simulator, other seats' private paths | `verifier.md` |
| Private seeds and own starting policy, new instances per build | A policy tuned to the scorer, or worse than the starting policy on one variant | `evaluator.md` |
| Latency at maximum volume and the longest run, in a constrained container | A service that is fast on 90-day quarters and too slow on 180-day ones | `evaluator.md`, `builder.md` |
| Differential check of the two starting-policy implementations | A wrong starting policy on either side | `evaluator.md` |
| `FIX` once per sha to the owner, new commits only, no round limit within the budget | Bad work reaching `CLOSE` | `handoff.py next`, `conductor.md` |
| Starting policy shipped first, optimized policy only through `PASS` | A late or broken optimizer costing the stage | `builder.md`, ADR-006 |
| Stall nudges and the first-`BUILD` deadline | A seat that died or missed its wake-up | `handoff.py next` |
| `STUCK` → `DECISION`: the Conductor decides alone, from the spec | Situations the mandates do not cover, without asking a human | all mandates |
| Restore of moved stage folders before `CLOSE` | A later commit changing a closed folder | `conductor.md` |

### What it caught in the submitted run

**Stage 4: a response-time fault the shipped checks and the Verifier both passed.** Times are UTC, from `room.json`.

| Time | From → to | Record | What happened |
|---|---|---|---|
| 06:07:37 | Builder → judges | `BUILD 261871d4` | Starting-policy build. Shipped checks 4/4 stages. |
| 06:12:25 | Verifier → Builder, Conductor | `ACCEPT 261871d4` | Contract and interface correct. |
| 06:26:56 | Evaluator → Builder, Conductor | `FAIL 261871d4` | On a 180-day, maximum-volume quarter in a 2 CPU / 3 GB container: `POST /plans` up to 1,210 ms and `GET /exposures` up to 1,300 ms against a 1,000 ms limit. Reproduced on a second run. On a judged quarter any one of these scores the quarter 0. |
| 06:27:42 | Conductor → Builder | `BLOCKED FIX round 1` | Failing evidence copied unchanged; owner: Builder (service code). |
| 06:34:49 | Builder → judges | `BUILD 3c8e37e8` | Incremental exposure replay and a cached cut-off state; Optimizer's module switched on. Builder's own timing: slowest request 0.608 s at maximum volume. |
| 06:37:55 | Verifier | `ACCEPT 3c8e37e8` | |
| 07:07:51 | Evaluator | `PASS 3c8e37e8` | Slowest request 443 ms; every variant better than the starting policy on every instance. |
| 07:09:16 | Conductor → all | `CLOSE 3c8e37e8` | Run complete. |

This check exists because of a decision made the night before the run: held quarters can run 180 days, every measurement until then had used 90, and the alternative factory's build had timed out at 1,004 ms on day 78 of a trial (#16, #22, commit `2eb3f0d`). Without it this build would have shipped.

**Stage 4: the Optimizer caught a fault in the Builder's code.** Its hand-off at 05:48:07 reported that the service's snapshot code read a field the stage-4 service no longer had. The Builder fixed it in `b44eede` before its first `BUILD`.

**No rejection by construction.** In the run before (run7), the Verifier made "beats the starting policy" an acceptance item and rejected the starting-policy build that the protocol posts first by design. That would have cost every stage a rejection and a fix round for nothing. One sentence in `verifier.md` fixed it (#24, `df9970d`); in run8 every starting-policy build was accepted.

## 7. Integrity and its limits

- **One human message.** `room.json` holds one human text message: the dispatch at 02:04:25 UTC. The five other human events, at 02:02:45, are the operator adding the seats to the room. After the dispatch no seat asked anything (ground rule 8: "Decide alone: never ask the human, and never wait for a human").
- **The dispatch chooses no design.** It is [`TASK.md`](https://github.com/atacolak/dark-factory/blob/factory5-final/factory5/TASK.md) with paths filled in: where the specs, checks and simulator are, the stages, the room, and how to work (in order, one spec at a time, closed folders stay unchanged, build to the spec and not to the tests). The simulator is named there and not in the mandates, because it is track detail.
- **Nothing outside the room posts into it.** No watchdog, hook or script. Liveness is the Conductor's own bounded `wait`.
- **Empty memory and no extra instructions.** Each seat started with no saved memory, and `setup.sh` turns off Band's library skills for every seat (`band agent skills none`), so the mandate is a seat's only standing instruction (#22, `4a413a8`).
- **Seats run in an OS sandbox.** Each seat's OpenCode starts under a macOS Seatbelt profile ([`sandbox/`](https://github.com/atacolak/dark-factory/tree/factory5-final/factory5/sandbox)) with a clean environment. A seat writes only under `band-work/`, never another seat's private folder, and cannot read the operator's home folder, other repositories or the keychain; `tests/test_sandbox.py` probes this. In run8 Docker was turned on (`FACTORY5_DOCKER=1`) so the judges could build and time containers.
- **Limits of that sandbox.** A seat can read the arguments and environment of the operator's processes, use the Band socket as its own agent, and reach the network. Nothing in the tools stops a seat from editing files outside its write set inside `band-work/`; the mandates forbid it, and the Verifier's audit and the room log are the checks.
- **Git history is unrewritten.** Each seat commits under its own author (`Builder <builder@factory5.invalid>` …; ADR-023). The Verifier and the Evaluator do not commit by design: their verdicts are records.

## 8. Stand it up

Full steps: [`RUNBOOK.md`](https://github.com/atacolak/dark-factory/blob/factory5-final/factory5/RUNBOOK.md). Requirements: macOS (for the Seatbelt sandbox), Python 3.12, Git, Docker, Band Desktop with the Band CLI, OpenCode with an OpenCode Go login.

1. `git clone https://github.com/atacolak/dark-factory && git checkout factory5-final`, with the kickoff checkout `starfield-buildathon-2026/` next to it.
2. `cd factory5 && python3.12 -m unittest`: 225 tests, 2 skipped without a live browser or model. Stop on any failure. The mandate vocabulary test needs the kickoff checkout.
3. `sh factory5/setup.sh <WORKSPACE>`: creates the five Band agents on OpenCode, installs a rendered copy of each mandate, turns off library skills, saves the team, seeds the result repository with one commit, writes `seats.json`. It refuses a workspace that already has seat state.
4. In Band Desktop, for each seat: grant room-history read and peer messaging. Create a room, then `band team add --room <ROOM> "Five-seat factory"`.
5. Fill a copy of `TASK.md` and send it once, starting with the Conductor's handle. Send nothing else.
6. The Conductor's last `CLOSE` is the final report. Then download the room, run `harness check` on a fresh clone, and read the seats' usage (section 9).

To point it at another problem: write a new dispatch from `TASK.md` with that problem's spec folder, checks and (if any) simulator. The mandates do not change.

## 9. Time and cost of the submitted run

### Time

Delivery time, first to last seat message in `room.json`: 02:04:29 → 07:13:18 UTC, **5 h 09 min**. Dispatch to final `CLOSE`: 5 h 05 min.

| Stage | Closed (UTC) | Duration | Closed on | Records |
|---|---|---|---|---|
| 1 | 03:18:29 | 1 h 14 min | `cf1e5c01` | starting-policy build `ACCEPT` + `PASS`; Optimizer `HANDOFF`; optimized build `ACCEPT` + `PASS` |
| 2 | 04:15:46 | 57 min | `6f5f50bb` | same; 1 nudge |
| 3 | 05:31:34 | 1 h 16 min | `bbf571d1` | same; 2 nudges |
| 4 | 07:09:16 | 1 h 38 min | `3c8e37e8` | latency `FAIL`, `FIX` round 1, `ACCEPT` + `PASS`; 2 nudges |

Records in the room: 4 `ASSIGN`, 16 `CONTRACT`, 9 `BUILD`, 8 `ACCEPT`, 0 `REJECT`, 7 `PASS`, 1 `FAIL`, 1 `FIX`, 4 `HANDOFF`, 5 `NUDGED`, 4 `CLOSE`. Every stage closed on the Optimizer's module.

Work per seat, from the room: tool calls Optimizer 495, Verifier 416, Builder 390, Evaluator 264, Conductor 229. Commits: Conductor 31 (ledgers and folder copies), Builder 16, Optimizer 5.

### What the Evaluator measured at each `CLOSE`

Its own fresh private seeds; change in loss against its own starting policy (+ is better); worst instance in brackets.

| Stage | Per variant: mean (worst), instances | Slowest request at maximum volume |
|---|---|---|
| 1 | default +52.4% (+41.9), 10 · largest +61.5% (+56.6), 10 | 86 ms |
| 2 | default +61.8% (+52.1), 10 · largest +68.2% (+62.0), 10 | 92 ms |
| 3 | standard +57.4% (+49.0), shared +68.3% (+57.0), staggered +72.2% (+62.8), 9 each · 180-day standard +57.9%, 1 | 206 ms |
| 4 | standard +59.7% (+51.2), shared +65.5% (+56.2), staggered +70.6% (+66.3), interrupted +66.4% (+58.4), 4 each · 180-day standard +55.9%, 1 | 443 ms |

No instance of any variant was worse than the starting policy.

### Model spend

`usage.json` is empty by necessity: `harness usage` reads only Claude Code and Codex logs, and every seat ran in OpenCode. The two Claude Code sessions it found were the operator's, not seats', and were excluded. The seats' usage is read from each seat's OpenCode database with [`seat_usage.py`](https://github.com/atacolak/dark-factory/blob/factory5-final/factory5/seat_usage.py) (counts and times only, never message text) and priced from OpenCode Go's own request log.

| Seat | Requests | New input | Cache read | Output | Reasoning | Active time | Spend |
|---|---|---|---|---|---|---|---|
| Conductor | 240 | 600,534 | 40,371,328 | 62,073 | 32,633 | 309 min | $0.48 |
| Builder | 334 | 4,702,537 | 127,692,053 | 215,944 | 307,438 | 123 min | $2.27 |
| Optimizer | 367 | 1,797,154 | 164,309,760 | 211,656 | 295,869 | 142 min | $1.60 |
| Verifier | 281 | 3,965,739 | 120,806,965 | 227,316 | 226,463 | 62 min | $2.00 |
| Evaluator | 232 | 912,764 | 61,896,448 | 135,004 | 170,049 | 219 min | $0.78 |
| **Total** | **1,454** | **11,978,728** | **515,076,554** | **851,993** | **1,032,452** | **855 min** | **$7.14** |

- **How spend was computed.** OpenCode Go's request-log export holds the last 1,000 requests (03:28–07:13 UTC), billed at $5.18. Those rows fit one rule exactly (zero error on all 1,000): per million tokens, $0.15 new input, $0.003 cache read, $0.60 output including reasoning, doubled outside 04:00–06:00 UTC. The same rule applied to all 1,454 requests in the seats' databases gives $7.14. Input and cache-read counts in the export match the databases request for request.
- **What was paid.** The seats ran on an OpenCode Go subscription ($10 a month); the run stayed within its quota. The figures above are what the tokens are priced at.
- **Requests** include one setup request per seat at 02:03, before the dispatch.
- **Active time** is the sum of each seat's model turns, including tools and waits inside them. Seats work in parallel, so it is not the length of the run. The Conductor's is long because its loop waits inside its turn.
- **Cache read dominates** because each OpenCode turn resends the conversation. ADR-035 restarts every peer's conversation at each stage to keep that down; in run8 that step failed (section 12), so the figures are for one conversation per seat over the whole run.

## 10. What we tried, what failed, and what changed

Each row is a run of this factory. The run log and the fix are linked from the issue or ADR named.

| Run (date) | What the room showed | What we changed |
|---|---|---|
| Cachet (17 Dec) | Both stages closed without help. Stage 1 closed on the starting policy 3 minutes after the Optimizer had measured a better one, which it never handed off. The Optimizer claimed −57% loss; the Evaluator measured −3% to −8%. It tuned on an invented workload and one sum over instances of very different size. | Keep an objective stage open for the hand-off, in code (ADR-011); tune on the spec's own generator, report per variant (ADR-016); send measured totals back to the Optimizer (ADR-017); at least 10 paired seeds (ADR-018); count only real fixes as fix rounds (ADR-019); ship nothing that failed evaluation (ADR-028). |
| run1 (18 Dec) | The Builder's starting-policy build passed 8/8 and then waited 35 min for the hand-off with no judge at work. The Evaluator measured one build for 75 min in one command and could not see a newer one. A real latency `REJECT` (50 concurrent scans over 1 s) was fixed in 10 min. | `BUILD` the starting policy at once (ADR-036, #14); bound the Evaluator's measurement (ADR-037, #15). |
| run2–run3 (18 Dec) | Operator-side failures: a half-finished setup, Docker sharing a deleted folder, Band's idle timer stopping seats; run3 stalled in stage 1 when seats stopped answering. The factory side worked: in run2 the Verifier rejected a real defect the shipped checks passed. | Setup guards, and a preflight that refuses a dispatch when Band would stop idle seats too soon (#20, `445b261`, `7f32e52`). The 1-hour silence backstop in `next` comes from run3: no human may step in when a seat dies (#23). |
| run4 (19 Dec) | Stages 3 and 4 scored 0 on our bench. The Optimizer read "do not build to the evaluation material" as a ban on the judges' simulator, wrote its own weak generator, and on it rejected a policy that gains about 30%. Stage 3 shipped the one build nobody had finished judging, at 13.6 s per plan. | Name the simulator in the dispatch and allow it in ground rule 9, without copying its constants (ADR-040); ship a measured build before an unjudged one (ADR-041); no fix-round limit (ADR-042). Root cause: [`docs/review/2026-12-20-run4-root-cause.md`](https://github.com/atacolak/dark-factory/blob/factory5-final/docs/review/2026-12-20-run4-root-cause.md). |
| run5 (20 Dec) | All four stages closed, one human message, but 31.4 on our bench. Changing its stage-3 policy one idea at a time on full-size quarters: valuing linked upgrades only as a fallback cost most of it (from about 20% to about 69% when ranked next to single upgrades). Small test quarters hid the difference. | Units valued together, comparison at full size, "a hindsight estimate is not a bound" (`4d7676f`); `HANDOFF` must state `Units:`, `Carried over:`, `Rounds:`. |
| run6 (20–21 Dec) | Stage 3 selected its policy on one seed of one variant; the weakest variant was the one never selected on. | Select on two seeds of every variant, rank by mean gain, racing; `Selection:` required in `HANDOFF` (#21, `5d415d7`, `9391120`). Latency at the longest run (#16, `2eb3f0d`). Library skills off (#22). |
| run7 (21 Dec) | The Verifier made "beats the starting policy" an acceptance item and rejected the starting-policy build. Stopped after 45 minutes. | One sentence in `verifier.md` (#24, `df9970d`). |
| **run8 (21 Dec)** | **Submitted.** Four stages, one human message, 0 `REJECT`, one real `FIX`. | Locked as `factory5-final`. |

**Before any live run, review found and fixed:** nothing woke an idle Conductor (Band routes mentions but has no timers), so the Conductor holds a bounded `wait`; `band inbox --wait` returned at once while unread messages remained, so `wait` acknowledges what it read and sleeps out the rest; the test suite once ran 0 tests while reporting green.

**What we cut.** The kit was over-built before it ran: each review added a rule against a failure someone imagined. A simplicity audit ([`docs/review/2026-12-17-simplicity-audit.md`](https://github.com/atacolak/dark-factory/blob/factory5-final/docs/review/2026-12-17-simplicity-audit.md)) removed a digest check, a resend procedure, two setup modes and seven tests that locked exact sentences. Since then, a rule is added only when a room log shows the failure.

**Mandate size.** Each mandate has the same seven sections (header lines; purpose; 12 ground rules, identical in all five; what it owns; how it takes work, as a table from incoming record to outgoing record; how it hands off, one example per record; when it rejects; how it reports). The format replaced a 700-word cap that had no source and was forcing rules out ([`mandate-format.md`](https://github.com/atacolak/dark-factory/blob/factory5-final/docs/superpowers/specs/2026-12-17-mandate-format.md)). Sizes: 1,751–1,809 words, ceiling 1,810, checked by a test.

## 11. Compared with the alternative design

Two factories were built in parallel on this team: this one (five seats), and a four-seat design on the `Ata` branch, whose last version was 3.13. We agreed on one comparison before choosing which to submit (#19): both teams' stage folders, built as containers with 2 CPUs and 3 GB, played against the same 13 development quarters (3 per stage for stages 1–3 and 4 for stage 4, from seeds we drew), scored the way the guide describes (`100 × (start_loss − loss) / start_loss`), with one shared starting-policy build for `start_loss`, by [`tools/compare/score.py`](https://github.com/atacolak/dark-factory/blob/factory5-final/tools/compare/score.py).

| | Stage 1 | Stage 2 | Stage 3 | Stage 4 | Weighted (N/10) | Broken quarters | Slowest request |
|---|---|---|---|---|---|---|---|
| **This factory, run8** | 54.0 | 57.1 | 65.2 | 62.3 | **61.3** | 0 | 0.53 s |
| Four-seat 3.13 | 47.0 | 50.7 | 64.3 | 60.1 | 58.2 | 0 | 0.55 s |
| This factory, run5 | 53.0 | 55.9 | 24.0 | 19.4 | 31.4 | 0 | 0.21 s |
| This factory, run4 | 51.1 | 55.1 | 0 | 0 | 16.1 | 3 | 1.00 s |

The top two rows were scored one after the other on 21 December; the run4, run5 and an earlier 3.13 scoring on 20 December (3.13 then: the same stage scores, slowest request 0.93 s), so slowest-request times vary by about 0.4 s between sessions on the same machine. These are estimates on our own seeds, not the judges' held quarters; they leave out the organizers' cap and the scaling by check pass rate. Thirteen quarters cannot separate the two top rows with confidence; they do show that both clear the starting policy by a wide margin on every stage, and that run8 closed the stage-3 and stage-4 gap that run4 and run5 had.

What differs between the two designs:

| | Four-seat 3.13 | This factory |
|---|---|---|
| Seats | Coordinator, builder, tuner (writes and measures the policy), reviewer | Conductor, Builder, Optimizer (writes the policy), Verifier, Evaluator (measures it, hidden seeds) |
| Who measures the policy | Its author | A separate seat that keeps its seeds private |
| Coordination | `advance.py` posts records | `handoff.py` posts and confirms records; `next` computes the coordinator's one move |
| Stage budget | 6 h | 6 h; time never decides a verdict |
| Submitted-style run | 6 h 33 min, 1 human message | 5 h 09 min, 1 human message |

What we took from the other design: its stage-4 planner's shape (choices that are valid together, valued until the next window, under the slot limit) is what step 3 of the Optimizer's procedure now asks for in generic terms (#23); its dispatch named the simulator, which ours did not until run4 (ADR-040); it had no fix-round limit (ADR-042). What it showed us to avoid: its build timed out on a 180-day trial quarter, which is why our judges now time the longest run.

## 12. Known gaps

- **Fresh conversations per stage did not run.** ADR-035 restarts each peer's conversation after every `CLOSE`. In run8 the Conductor's `handoff.py fresh` failed for all four peers at stages 2, 3 and 4 with "Band access on this computer does not allow this command"; it was logged in the ledgers, as designed, and the seats resumed from the ledger and their notes in one long conversation. The cause is a Band access setting on the operator's machine (`band sessions` refused for the Conductor's agent); it was not resolved before the run.
- **The 20-minute `CONTRACT` box** exists only in mandate text; no code enforces it.
- **If the Conductor's own model call dies, nothing restarts it.** Its turn is long by design.
- **Nothing in the tools stops a seat from writing outside its write set** inside `band-work/`; the mandates forbid it and the Verifier's audit and the room log are the checks.
- **`SHIP_BEST` does not check which policy switch is on**, and was never exercised in a submitted run.
- **No-objective mode** is in every mandate but has not run on a spec without an objective.
- **The seat count is not proven optimal.** No run compared five seats with four on the same mandates. The comparison in section 11 compares two whole designs.

## 13. Pointers

- Kit at the submitted revision: [`factory5/`](https://github.com/atacolak/dark-factory/tree/factory5-final/factory5): mandates, [`handoff.py`](https://github.com/atacolak/dark-factory/blob/factory5-final/factory5/handoff.py), [`setup.sh`](https://github.com/atacolak/dark-factory/blob/factory5-final/factory5/setup.sh), [`RUNBOOK.md`](https://github.com/atacolak/dark-factory/blob/factory5-final/factory5/RUNBOOK.md), [`TASK.md`](https://github.com/atacolak/dark-factory/blob/factory5-final/factory5/TASK.md), [`ledger-template.md`](https://github.com/atacolak/dark-factory/blob/factory5-final/factory5/ledger-template.md), [`tests/`](https://github.com/atacolak/dark-factory/tree/factory5-final/factory5/tests).
- Decisions: [ADR-001 to ADR-042](https://github.com/atacolak/dark-factory/blob/factory5-final/docs/adr/2026-12-17-five-seat-factory-adrs.md); issues [#14–#24](https://github.com/atacolak/dark-factory/issues?q=is%3Aissue).
- Research behind the design, with each citation marked as verified first-hand, secondhand or from memory: [`docs/research/`](https://github.com/atacolak/dark-factory/tree/factory5-final/docs/research).
- Run8 archive with the seats' Git history as a bundle: [`runs/traces/band-run8-2026-12-21/`](https://github.com/atacolak/dark-factory/tree/05848bb/runs/traces/band-run8-2026-12-21).
