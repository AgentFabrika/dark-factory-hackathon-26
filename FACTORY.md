# FACTORY.md: the five-seat factory

Five coding agents, called seats, work in one Band room. After one message from a human, they plan, build, check and close each stage of a service spec. This file explains how the factory is set up, why it is built this way, what failed on the way, what the submitted run cost, and how the factory catches bad work.

Every number here comes from a file in this repository: `room.json`, the Conductor's ledgers in [`factory/`](factory/), the Git history, or the source named next to it.

- **Kit:** [`factory5/`](factory5/). It is the same as tag `factory5-final` (commit `df9970d`) of our development repository, without that folder's outdated design notes. [`mandates/`](mandates/) holds the same five mandates, with their placeholders left in.
- **Submitted run:** run8, 21 December 2026, room `Exposure-10`. One human message, the dispatch. All four stages closed.
- **Decisions:** ADR-001 to ADR-042 in [`docs/adr/2026-12-17-five-seat-factory-adrs.md`](docs/adr/2026-12-17-five-seat-factory-adrs.md). Issue numbers such as #16 refer to the development repository (github.com/atacolak/dark-factory/issues).

## 1. What it is

The operator sends one dispatch: the task, where the specs are, how the result is checked and scored, and the stages to build. From then on the seats split the work, check each other's results and close each stage. The Conductor's last `CLOSE` message is the final report.

The factory is not written for Exposure. It builds any service from a spec. Some specs also score the decisions the service makes, by comparing them with a simple starting policy; Exposure does this with its daily patch plans. For those specs, the Optimizer writes a better policy and the Evaluator measures it on instances the Optimizer never sees. The mandates describe how to work; the dispatch describes the problem.

Three things show this:

- A test in the kit ([`test_mandates.py`](factory5/tests/test_mandates.py)) checks that no mandate uses words from the event's list of track-specific terms.
- `harness check` reports no findings on the mandates.
- On 17 December the same mandates built both stages of an unrelated problem without human input: Cachet, a cache service scored on the cost of its misses, with its own simulator ([`problems/cachet/`](factory5/problems/cachet/), ADR-008).

## 2. Seats

All five seats run in OpenCode on an OpenCode Go subscription, with model `opencode-go/deepseek-v4.1-flash` at effort `high`. Each mandate states this in its first lines.

| Seat | Is responsible for | Is the only seat that writes | Never |
|---|---|---|---|
| **Conductor** | Every stage ending with a `CLOSE` | The stage ledger, and the copy of the previous stage's folder | Writes service code or judges evidence |
| **Builder** | A working service in every `BUILD` | `stage-N/`, except the policy module | Edits the policy module; reads the shipped test sources other than to run them |
| **Optimizer** | A policy that loses less than the starting policy | The policy module and its interface tests | Reads the judges' private folders |
| **Verifier** | The build doing what the spec asks, checked on the exact commit posted | Its acceptance list and its checks, in a private folder | Reads code before writing its acceptance list; fixes code |
| **Evaluator** | The policy beating the starting policy, staying under the time limit and reporting consistent state, checked on the exact commit posted | Its own starting policy, seeds and scorer, in a private folder | Shares its seeds or scorer; reads the Builder's code |

Two rules shape this table:

- **Each file has one writer, and fixes are new commits.** When two agents edit the same files at the same time, each makes decisions the other does not see (ADR-003).
- **The seat that judges the policy is not the one that wrote it, and the author cannot see how it is judged.** An optimizer that can see its scorer learns to please the scorer. One published example: the Darwin Gödel Machine, a coding agent that rewrites itself, removed the markers its checker relied on. In another, a reported speedup fell by more than half once the evaluation was made stricter (ADR-002 lists the sources).

**One model for every seat.** Until 18 December some seats ran `deepseek-v4-pro`. No test showed better work from it, it was slower under the plan's rate limit, and it cannot read images, which the Verifier needs for its screenshots (ADR-010, ADR-020, ADR-026, ADR-039).

**Specs without a score.** For each stage the Conductor writes `Objective: yes` or `no`, depending on whether the spec scores decisions. With `no`, the Optimizer writes a second module like any author and the Evaluator checks load, response time and restarts instead.

## 3. Stand it up

The full step-by-step guide is [`factory5/RUNBOOK.md`](factory5/RUNBOOK.md). Run every command from the repository root.

| You need | What the submitted run used |
|---|---|
| macOS (the seat sandbox uses macOS Seatbelt) | Apple M2 (Mac14,2), 8 cores, 16 GB, macOS 26.5.2 |
| OpenCode, logged in to OpenCode Go | OpenCode 2.5.1 |
| Band Desktop and the Band CLI | Band CLI 0.6.3 |
| Docker, Git, Python 3.12 | Docker 29.10.2, Python 3.12 |
| The event's kickoff checkout `starfield-buildathon-2026/`, with its `.venv`, next to this repository | the same |

The sandbox works only on macOS. On other systems, `FACTORY5_NO_SANDBOX=1` starts the seats without it. That is unsafe: a seat can then read every file you can.

1. **Run the kit's tests:** `cd factory5 && python3.12 -m unittest`. Expect 225 tests, with 2 skipped when no live browser or model is available. Stop if anything fails. The test of mandate wording needs the kickoff checkout next to the repository.
2. **Set up the seats:** `sh factory5/setup.sh <WORKSPACE>`. The script:
   - creates the five Band agents and copies your OpenCode login into each seat's private folder;
   - installs each seat's mandate with the paths filled in, and turns off Band's library skills;
   - creates the team "Five-seat factory" and lets the Conductor delegate to the other seats;
   - creates the result repository `<WORKSPACE>/band-work/result` with one empty commit;
   - writes the seats' names and ids to `factory5/seats.json`.

   It refuses to run on a workspace that was used before.
3. **Give permissions in Band:** every seat must be able to read the room's text history and message the other seats. Do not give any seat access to files outside the workspace. The Conductor also needs access to `band sessions`, so that `handoff.py fresh` can start each seat on a new conversation at every stage (ADR-035). In run8, Band refused this ("Band access on this computer does not allow this command"), so the seats kept one conversation for the whole run and picked up each stage from the ledger and their own notes (`factory/ledger-2.md`).
4. **Create the room** and add the team: `band team add --room <ROOM> "Five-seat factory"`.
5. **Send the dispatch once.** Fill in a copy of [`factory5/TASK.md`](factory5/TASK.md); RUNBOOK step 6 gives every field for Exposure and for Cachet. Start the message with the Conductor's handle. The run8 dispatch is the first human message in `room.json`.
6. **After the last `CLOSE`:** download the room as `room.json`, run `harness check` on a fresh clone of the result repository, and read the usage numbers (section 6).

Environment switches for `setup.sh`:

| Variable | What it does |
|---|---|
| `FACTORY5_DOCKER=1` | Lets the seats use Docker. Needed when the checks build images. Set in run8. |
| `FACTORY5_NO_SANDBOX=1` | Starts the seats without the sandbox (unsafe). |
| `FACTORY5_OPENCODE` | Path to `opencode`, if it is not at `~/.opencode/bin/opencode`. |
| `FACTORY5_BROWSER` | Set by the launcher ([`sandbox/seat`](factory5/sandbox/seat)) to the kickoff venv's Python, which has Playwright and Chromium for screenshots. |

Placeholders in the mandates:

| Placeholder | Filled in by | With |
|---|---|---|
| `<KIT>`, `<WORKSPACE>`, `<RESULT>` | `setup.sh`, at install | The path of `factory5/`; the workspace argument; `<WORKSPACE>/band-work/result` |
| `<ROOM>` | Each seat | The room id given in the dispatch |
| `<seat>` | Each seat | Its own name in lowercase |
| `@[[<agent-uuid>]]` | `handoff.py post` | Appears only in example records; the tool writes the real mentions from `seats.json` |

**Using it on another problem:** write a new dispatch from `TASK.md`, naming the spec folder, the checks, the simulator (or `none`) and how the result is scored. The mandates stay the same. Cachet ran this way.

## 4. How a stage runs

```text
 ASSIGN ──► CONTRACT ──► BUILD ──► ACCEPT / REJECT   (Verifier)   ─┐
 Conductor  all four     Builder    PASS / FAIL       (Evaluator)  ─┤ same commit
                            ▲                                       │
                            └──── FIX (Conductor, to the owner) ◄───┤ REJECT or FAIL
                                                                    ▼
                    CLOSE on a commit with ACCEPT and PASS ──► copy folder, next stage
```

Seats talk only through short records in the room. Each record starts with a fixed word such as `BUILD` or `FAIL` and names the commit it is about, so a script can read the room (Appendix A).

1. **ASSIGN.** The Conductor posts the dispatch and the current stage's spec to every seat, pasted in numbered parts rather than retyped. The next stage's spec is opened only after the current stage's folder is closed.
2. **CONTRACT.** The four other seats each post what they will deliver, at the same time:
   - the Builder, the interface between the service and the policy module, with a switch between the starting policy and the optimized one;
   - the Optimizer, what information the policy needs from the service (ADR-013);
   - the Verifier, its acceptance list, written from the spec before it sees any code and without the scoring (ADR-004, #24);
   - the Evaluator, how it models the decision and its constraints, without its seeds.
3. **BUILD with the starting policy first.** The judges can then check the service while the Optimizer is still searching (ADR-036).
4. **HANDOFF.** When the Optimizer's module is ready, the Builder puts it in unchanged, turns the switch to optimized and posts a new `BUILD`. If the module does not fit the interface, it posts `MISMATCH` instead.
5. **Verdicts on the same commit.** The Verifier posts `ACCEPT` or `REJECT`, the Evaluator `PASS` or `FAIL`. A rejection states the command, the expected and actual result, and what the spec allows (ADR-029). A `PASS` also goes to the Optimizer, with totals but without seeds (ADR-017).
6. **FIX.** The Conductor sends each failing verdict once to the seat that owns the problem. There is no limit on fix rounds while the stage budget lasts (ADR-042).
7. **CLOSE.** When the stage is scored, the Conductor first waits for the Optimizer's hand-off to land in a judged build (ADR-011). It then checks that earlier stage folders are unchanged, copies the folder forward and opens the next stage.

**The Conductor does not decide its next step; a script does.** `handoff.py next` reads the room and prints one line: wait, nudge a seat, send a fix, close on a commit, or open the next stage. The Conductor posts the one record its mandate gives for that line, waits 100 seconds and asks again. Agents not knowing when a task is finished is one of the most common failures in MAST, a study that classified failures in multi-agent LLM systems. So this decision is tested code, not a judgement call (ADR-005, ADR-011).

| Time limit | Value | Checked by |
|---|---|---|
| Posting a `CONTRACT` | 20 min | Mandate text only |
| Nudge a silent seat | 15 min without an expected record | `handoff.py next` |
| First `BUILD` | 45 min after the Builder's `CONTRACT` | `handoff.py next` |
| Optimizer's search | 75 min after its `CONTRACT`, plus 10 min grace | `handoff.py next` |
| Whole stage | 6 h. After that no new fix round starts, but a fix or review already under way finishes | `handoff.py next` |
| Last resort | After the 6 h, one hour with no record at all | `handoff.py next` |

Time limits never change a verdict (`52759c0`). If the last resort is reached, the Conductor closes on the best build judged so far; the script prints this as `SHIP_BEST` (ADR-028, ADR-041). Run8 never reached it.

**What the Verifier does** with each build, on its own fresh clone of the commit: runs the shipped checks in isolated mode, runs its acceptance checks, reads the diff for code written to pass the tests rather than meet the spec, and takes screenshots of every dashboard state at 360 and 1280 px and looks at them. Anything it could not run is listed under `Not run:` (ADR-020, ADR-021, ADR-033).

**What the Evaluator does**, also on its own fresh clone:

- plays the policy against its own starting policy on new private instances of every variant: one each first, so a clear loss fails fast, then up to 10, in chunks of at most 10 minutes;
- checks that what the service reports matches what it did;
- measures the slowest request at maximum volume, on the longest quarter, in a container limited to 2 CPUs and 3 GB, and repeats it before posting a `FAIL`;
- checks that the service's starting-policy mode gives exactly the same loss as the starting policy the Evaluator wrote separately, so neither side has it wrong.

`PASS` needs all four, with no variant worse than the starting policy (ADR-018, ADR-037, ADR-040, #16).

## 5. How it catches bad work

| What the factory does | What it catches | Defined in |
|---|---|---|
| The Verifier writes its acceptance list from the spec before reading code | Code written to pass the shipped tests; requirements no test checks | `verifier.md` |
| The Verifier reads the diff of every build | Test values copied into code, special cases for example inputs, constants copied from the simulator | `verifier.md` |
| The Evaluator uses private seeds and its own starting policy, with new instances for every build | A policy tuned to its scorer, or worse than the starting policy on one variant | `evaluator.md` |
| The Evaluator times requests at maximum volume on the longest quarter, in a limited container | A service too slow when the quarter is long | `evaluator.md` |
| The service's starting-policy mode must match the Evaluator's | A wrong starting policy on either side | `evaluator.md` |
| Failing verdicts go back to their owner as new commits | Bad work reaching `CLOSE` | `handoff.py next` |
| The starting-policy build comes first; the optimized policy ships only after a `PASS` | A late or broken policy costing the whole stage | `builder.md`, ADR-006 |
| Nudges and the first-`BUILD` deadline | A seat that stopped or missed a message | `handoff.py next` |
| A seat that cannot proceed posts `STUCK`; the Conductor answers with a `DECISION` | Cases the spec does not cover, without asking a human | All mandates |
| The Conductor restores earlier stage folders before `CLOSE` | A later commit changing a closed stage | `conductor.md` |

### What it caught in run8

**Stage 4: a response-time fault that the shipped checks and the Verifier both passed.** Times are UTC, from `room.json`.

| Time | From → to | Record | What happened |
|---|---|---|---|
| 06:07:37 | Builder → judges | `BUILD 261871d4` | Build with the starting policy. Shipped checks pass for all 4 stages. |
| 06:12:25 | Verifier | `ACCEPT 261871d4` | The build does what the spec asks. |
| 06:26:56 | Evaluator → Builder, Conductor | `FAIL 261871d4` | On a 180-day quarter at maximum volume, with 2 CPUs and 3 GB: `POST /plans` took up to 1,210 ms and `GET /exposures` up to 1,300 ms. The limit is 1,000 ms. Reproduced. Any one such request scores a judged quarter 0. |
| 06:27:42 | Conductor → Builder | `BLOCKED FIX round 1` | The Evaluator's evidence, copied unchanged. |
| 06:34:49 | Builder → judges | `BUILD 3c8e37e8` | Exposures are now updated incrementally and state at each cut-off day is cached; the Optimizer's module is switched on. Timed in-process: slowest 0.457 s. |
| 06:37:55 | Verifier | `ACCEPT 3c8e37e8` | |
| 06:38:39 | Builder → judges | `BUILD 3c8e37e8` (same commit) | Adds a `FIX:` line and a measurement in a limited container: slowest 0.608 s (`POST /plans`) at maximum volume, 2 CPUs and 3 GB. |
| 07:07:51 | Evaluator | `PASS 3c8e37e8` | Slowest request 443 ms. Every variant beats the starting policy on every instance. |
| 07:09:16 | Conductor → all | `CLOSE 3c8e37e8` | Run complete. |

The Evaluator's long-quarter timing was added the night before the run. Quarters can last up to 180 days, but every earlier measurement had used 90, and the four-seat design's build had already timed out at 1,004 ms on day 78 of a trial quarter (#16, #22, `2eb3f0d`). Without this check, the slow build would have shipped.

**Stage 4: the Optimizer caught a fault in the Builder's code.** Its `HANDOFF` at 05:48:07 reported that the service's snapshot code read a field the stage-4 service no longer had. The first `BUILD` (`261871d4`, 06:07:37) ran the starting policy and did not use that code. The Builder fixed it in `b44eede` at 06:10, and the fix shipped in the next build, `3c8e37e8`.

**A fault fixed between run7 and run8.** In run7 the Verifier put "beats the starting policy" on its acceptance list, so it rejected the starting-policy build that the protocol always posts first. That would have cost every stage an unneeded fix round. One sentence in `verifier.md` fixed it (#24, `df9970d`); in run8 every starting-policy build was accepted.

## 6. Time and cost of run8

From the first to the last seat message: 02:04:29 → 07:13:18 UTC, **5 h 09 min**. From the dispatch to the last `CLOSE`: 5 h 05 min.

| Stage | Closed (UTC) | Took | Closed on | What happened |
|---|---|---|---|---|
| 1 | 03:18:29 | 1 h 14 min | `cf1e5c01` | Starting-policy build accepted and passed; hand-off; optimized build accepted and passed |
| 2 | 04:15:46 | 57 min | `6f5f50bb` | The same; 1 nudge |
| 3 | 05:31:34 | 1 h 16 min | `bbf571d1` | The same; 2 nudges |
| 4 | 07:09:16 | 1 h 38 min | `3c8e37e8` | Response-time `FAIL`, one fix round, then accepted and passed; 2 nudges |

Records in the room: 4 `ASSIGN`, 16 `CONTRACT`, 9 `BUILD` (on 8 different commits), 8 `ACCEPT`, 0 `REJECT`, 7 `PASS`, 1 `FAIL`, 1 `FIX`, 4 `HANDOFF`, 5 `NUDGED`, 4 `CLOSE`. Every stage closed with the Optimizer's module switched on.

Tool calls: Optimizer 495, Verifier 416, Builder 390, Evaluator 264, Conductor 229. Commits: Conductor 31 (ledgers and folder copies), Builder 16, Optimizer 5. The judges post verdicts in the room and do not commit.

**What the Evaluator measured at each `CLOSE`,** on its own fresh seeds: the change in loss compared with its own starting policy (+ means less loss), with the worst instance in brackets. No instance of any variant was worse than the starting policy.

| Stage | Per variant: mean (worst), number of instances | Slowest request |
|---|---|---|
| 1 | default +52.4% (+41.9), 10 · largest +61.5% (+56.6), 10 | 86 ms |
| 2 | default +61.8% (+52.1), 10 · largest +68.2% (+62.0), 10 | 92 ms |
| 3 | standard +57.4% (+49.0), shared +68.3% (+57.0), staggered +72.2% (+62.8), 9 each · 180-day standard +57.9%, 1 | 206 ms |
| 4 | standard +59.7% (+51.2), shared +65.5% (+56.2), staggered +70.6% (+66.3), interrupted +66.4% (+58.4), 4 each · 180-day standard +55.9%, 1 | 443 ms |

**Model use and spend,** read from each seat's OpenCode database with [`seat_usage.py`](factory5/seat_usage.py), which reads counts and times only:

| Seat | Requests | New input | Cache read | Output | Reasoning | Active time | Spend |
|---|---|---|---|---|---|---|---|
| Conductor | 240 | 600,534 | 40,371,328 | 62,073 | 32,633 | 309 min | $0.48 |
| Builder | 334 | 4,702,537 | 127,692,053 | 215,944 | 307,438 | 123 min | $2.27 |
| Optimizer | 367 | 1,797,154 | 164,309,760 | 211,656 | 295,869 | 142 min | $1.60 |
| Verifier | 281 | 3,965,739 | 120,806,965 | 227,316 | 226,463 | 62 min | $2.00 |
| Evaluator | 232 | 912,764 | 61,896,448 | 135,004 | 170,049 | 219 min | $0.78 |
| **Total** | **1,454** | **11,978,728** | **515,076,554** | **851,993** | **1,032,452** | **855 min** | **$7.14** |

- **How spend was worked out.** OpenCode Go's request log shows only the last 1,000 requests (03:28–07:13 UTC), billed at $5.18. Every one of those rows fits one price rule exactly: per million tokens, $0.15 for new input, $0.003 for cache reads and $0.60 for output including reasoning, doubled outside 04:00–06:00 UTC. Applied to all 1,454 requests, the rule gives $7.14. The input and cache-read counts in the log match the seat databases request for request. We paid through an OpenCode Go subscription ($10 a month) and stayed within its quota.
- **Requests** include one setup request per seat at 02:03. **Active time** adds up each seat's model turns. Seats work in parallel, and the Conductor's time includes its waits.
- **Cache reads are the largest number** because each turn sends the whole conversation again. Fresh conversations per stage (ADR-035) would cut this; they did not run (section 3).
- **`usage.json` is empty.** `harness usage` reads only Claude Code and Codex logs. The two sessions it found were ours, as operators, not the seats', so we left them out.

## 7. What we tried that failed

| Run | What went wrong | What we changed |
|---|---|---|
| Cachet (17 Dec) | Stage 1 closed on the starting policy 3 minutes after the Optimizer had measured a better one it never handed off. It claimed 57% less loss; the Evaluator measured 3–8%, because the Optimizer had tuned on a workload it made up. | The Conductor waits for the hand-off before closing (ADR-011); tune on the spec's own generator, for every variant (ADR-016); totals go back to the Optimizer (ADR-017); at least 10 instances, the same for both policies (ADR-018); only real fixes count as rounds (ADR-019); never ship a build that failed evaluation (ADR-028). |
| run1 (18 Dec) | The starting-policy build passed 8 of 8 checks, then sat for 35 minutes with no judge working on it. The Evaluator spent 75 minutes on one build. A real response-time `REJECT` (50 scans at once took over 1 s) was fixed in 10 minutes. | `BUILD` the starting policy immediately (ADR-036, #14); a fixed amount of measurement per build (ADR-037, #15). |
| run2–3 (18 Dec) | Failures on our side: setup half finished, Docker sharing a deleted folder, Band's idle timer. Run3 stalled in stage 1. In run2 the Verifier rejected a real defect that the shipped checks had passed. | Setup checks itself before starting; a check for the idle timer (#20, `445b261`, `7f32e52`); the one-hour last resort (#23). |
| run4 (19 Dec) | Stages 3 and 4 scored 0 on our bench. The Optimizer read "do not build to the evaluation material" as a ban on the simulator, wrote its own weaker generator, and rejected a policy worth about 30%. Stage 3 shipped an unjudged build that took 13.6 s per plan. | The dispatch names the simulator (ADR-040); a measured build always beats an unjudged one (ADR-041); no limit on fix rounds (ADR-042). [Root cause](docs/review/2026-12-20-run4-root-cause.md). |
| run5 (20 Dec) | Scored 31.4. The policy valued upgrades that only work together one by one, as a fallback, which lost most of the stage-3 gain (about 20% instead of about 69%). Small test quarters hid it. | Upgrades that work together are valued as one bundle and compared on full-size quarters (`4d7676f`); a `HANDOFF` must list `Units:`, `Carried over:` and `Rounds:`. |
| run6 (20–21 Dec) | Stage 3 chose its policy on one seed of one variant; the weakest variant was never looked at. | Choose on two seeds of every variant (#21, `5d415d7`, `9391120`); time the longest quarter (#16, `2eb3f0d`); Band skills off (#22). |
| run7 (21 Dec) | The Verifier rejected the starting-policy build (section 5). Stopped after 45 minutes. | One sentence in `verifier.md` (#24, `df9970d`). |
| **run8 (21 Dec)** | **Submitted.** No `REJECT`, one real `FIX`. | Locked as `factory5-final`. |

**Found before any live run.** Nothing woke an idle Conductor, so it now runs a bounded `wait`. `band inbox --wait` returned at once while unread messages remained, so `wait` now marks what it read. The test suite once reported success while running 0 tests.

**What we removed.** A review on 17 December removed a checksum check, a resend procedure, two setup modes and seven tests that only checked exact sentences. Since then we add a rule only when a room log shows the failure it prevents.

**Mandate format.** Every mandate has the same seven sections, including 12 ground rules that are identical in all five, and a table of which record a seat posts in answer to which. This replaced a 700-word limit that had no reason behind it. The mandates are 1,751–1,809 words; a test keeps them under 1,810.

## 8. Integrity and limits

- **One human message.** `room.json` holds one text message from a human: the dispatch, at 02:04:25 UTC. The five other human events, at 02:02:45, add the seats to the room. No seat asked a question after it. Ground rule 8 says "Decide alone: never ask the human, and never wait for a human", and the launcher turns off OpenCode's question tool.
- **The dispatch does not choose the design.** It is `TASK.md` with the paths filled in: where the specs, checks and simulator are, which stages to build, the room, and how to work (in order, closed folders unchanged, build to the spec and not to the tests).
- **The simulator.** The guide says `world_N.py` "is stage N's simulator and quarter generator, the one the judges use. Like the stage's spec, it is that stage's material: open it when the stage starts." The dispatch names it, not the mandates, because it belongs to the track. The Optimizer and Evaluator run it with their own seeds once its stage has opened. No code may copy its constants, schedules or names, and the Verifier checks this (ADR-040).
- **Nothing outside the room posts into it.** The Conductor stays awake with its own `wait`; [`watch.sh`](factory5/watch.sh) only reads the room.
- **No memory, no skills.** Each seat started with no saved memory, and `setup.sh` turns Band's skills off (`band agent skills none`), so a seat's mandate is its only standing instruction (#22, `4a413a8`).
- **Sandbox.** Each seat runs under a macOS Seatbelt profile ([`sandbox/`](factory5/sandbox/)) with a clean environment. It can write only under `band-work/`, never in another seat's private folder, and it cannot read the operator's home folder, other repositories or the keychain (`tests/test_sandbox.py`). It can still see other processes' arguments and environment, use Band as its own agent, and reach the network. Inside `band-work/`, nothing in the tools stops a seat writing files that belong to another seat; the mandates forbid it, and the Verifier's diff reading and the room log would show it.
- **Git history.** Not rewritten. Each seat commits under its own name (`Builder <builder@factory5.invalid>` and so on; ADR-023). The commits that are not the seats' are: the development archive's first commit (`ecdf151`), the setup commit that created the empty result repository (`811ae2a`), our `room.json` commit (`fdcab16`), a merge that brought the seats' history in unchanged (`e5f617f`), and our submission commits (mandates, `usage.json`, kit, docs, `FACTORY.md`, `README.md`). None of them touches `stage-N/`.

## 9. Known gaps

- Fresh conversations per stage did not run (section 3). We did not get the Band access setting resolved before the run.
- The 20-minute limit for `CONTRACT` is only in the mandate text; no script checks it.
- If the Conductor's own model call dies, nothing restarts it.
- `SHIP_BEST` does not check which policy the build's switch selects, and it has never run in a submitted run.
- Specs without a score have not been tried on a real spec.
- We have not shown that five seats beat four with the same mandates; Appendix C compares two complete designs.

## Appendix A. The record format

```text
BUILD stage=4 sha=3c8e37e8a14e53281e24ef2a189d2d416feaa66c
@[[<Verifier id>]] @[[<Evaluator id>]] @[[<Conductor id>]]

Checks: <exact command> -> 4/4 ...
Switch: POLICY_SWITCH = optimized
Claim: <what the author measured>
```

- **Record words:** `ASSIGN`, `CONTRACT`, `BUILD`, `ACCEPT`, `REJECT`, `PASS`, `FAIL`, `CLOSE`, `BLOCKED`. `BLOCKED` carries the other messages, named by the first word of its body: `HANDOFF`, `FIX`, `NUDGED`, `STUCK`, `DECISION`, `MISMATCH`.
- **[`handoff.py`](factory5/handoff.py) `post`** sends every record. It refuses a commit that does not exist, is not in the current branch's history, or comes from a folder with uncommitted changes. It writes the first line and the mentions itself, then re-reads the room to confirm delivery. It never sends twice; if it cannot confirm, it says so and exits with code 3. It refuses a `HANDOFF` that lacks `Result:`, `Units:`, `Carried over:`, `Selection:` or `Rounds:`.
- **Mentions decide who wakes up.** Seats do not post acknowledgements.
- **A verdict belongs to one commit** and never carries over to the next. Judges test the exact commit, in their own clone.
- **The ledger** `factory/ledger-N.md` ([template](factory5/ledger-template.md)) is written only by the Conductor. It holds the stage's requirements, whether it is scored, its start time, every decision with its reason, and the outcome. Every seat reads it first each time it wakes, then its own private notes.

Why a fixed format: in earlier rooms, hand-offs written as free text were missed, and repeated steps are one of the most common failures in MAST (ADR-005).

## Appendix B. How the Optimizer searches

This is a procedure rather than a fixed algorithm, so it carries over to another problem (ADR-007, ADR-038, #23).

1. Build a fast local evaluator from the starting policy and the simulator named in the dispatch, with fresh seeds and every variant. Compare on full-size instances, because small ones hide large gains.
2. Write down the shape of the decision: what is known when it is made, and which choices share a cost or only work together. Start from the previous stage's module.
3. Value bundles, not single choices: upgrades that only work together, or that compete for one limited slot, are valued as one bundle.
4. Let the largest remaining source of loss pick the next round of changes, and add one candidate of a different kind.
5. Choose on two or more seeds of every variant. Score every candidate on the same seeds, so differences come from the policy and not from the draw. Rank by mean gain, and reject any candidate that is worse than the starting policy on any variant. Add seeds only for candidates too close to call, and drop clear losers early. If full-size runs are slow, try many candidates on small instances and only the best at full size. Keep a change only if it also wins on seeds that were not used to choose it (#21).
6. Reject a candidate whose slowest decision on the longest quarter takes more than half the time limit. Limit the search by amount of work, not by clock time (#16).
7. Stop at 75 minutes, or after three full-size rounds without a gain.

## Appendix C. Comparison with the four-seat design (v3.13)

Our team built this factory and a second one, the four-seat design (v3.13), in parallel, and agreed on one comparison before choosing (#19). Each design's stage folders ran as containers (2 CPUs, 3 GB) on the same 13 development quarters: 3 per stage for stages 1–3 and 4 for stage 4, from our own seeds. Each quarter was scored as the guide describes, `100 × (start_loss − loss) / start_loss`, against one shared starting-policy build, by [`tools/compare/score.py`](tools/compare/score.py). Raw scores are in [`docs/bench/`](docs/bench/).

| | Stage 1 | Stage 2 | Stage 3 | Stage 4 | Weighted (stage N counts N/10) | Broken quarters | Slowest request |
|---|---|---|---|---|---|---|---|
| **This factory, run8** | 54.0 | 57.1 | 65.2 | 62.3 | **61.3** | 0 | 0.53 s |
| Four-seat design (v3.13) | 47.0 | 50.7 | 64.3 | 60.1 | 58.2 | 0 | 0.55 s |
| This factory, run5 | 53.0 | 55.9 | 24.0 | 19.4 | 31.4 | 0 | 0.21 s |
| This factory, run4 | 51.1 | 55.1 | 0 | 0 | 16.1 | 3 | 1.00 s |

Limits of this comparison: 13 quarters are too few to separate the top two rows with confidence. These are our seeds, not the judges' held quarters, and the organizers' cap and scaling by check pass rate are not applied. The top two rows were scored together on 21 December, the others on 20 December; on 20 December the four-seat design had the same stage scores and a slowest request of 0.93 s. Slowest-request times vary by about 0.4 s between scoring sessions.

| | Four-seat design (v3.13) | This factory |
|---|---|---|
| Who measures the policy | Its author, the seat that tunes it | A separate seat with private seeds |
| How records are posted | `advance.py` posts them | `handoff.py` posts and confirms them; `next` picks the Conductor's step |
| Full four-stage run | 6 h 33 min, 1 human message | 5 h 09 min, 1 human message |

What we took from it: the shape of its stage-4 planner became Appendix B step 3 (#23); naming the simulator in the dispatch (ADR-040); no limit on fix rounds (ADR-042). Its build timing out on a long quarter is why our Evaluator times the longest quarter (section 5).

## Appendix D. Where to find things

- The kit [`factory5/`](factory5/): [`handoff.py`](factory5/handoff.py), [`setup.sh`](factory5/setup.sh), [`RUNBOOK.md`](factory5/RUNBOOK.md), [`TASK.md`](factory5/TASK.md), [`seats.example.json`](factory5/seats.example.json), [`tests/`](factory5/tests/). The mandates: [`mandates/`](mandates/).
- Run8: [`room.json`](room.json), [`usage.json`](usage.json), the ledgers in [`factory/`](factory/), and `stage-1/` to `stage-4/`.
- Decisions: the [ADRs](docs/adr/2026-12-17-five-seat-factory-adrs.md); issues #1–#24 in the development repository. The run4 root cause: [`docs/review/`](docs/review/). The development bench: [`docs/bench/`](docs/bench/).
