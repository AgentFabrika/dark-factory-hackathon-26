# FACTORY.md: the five-seat factory

Five coding-agent seats in one Band room plan, build, check and close each stage of a service spec. Every number below comes from a file in this repository: `room.json`, the ledgers in [`factory/`](factory/), the Git history, or the source named next to it.

- **Kit:** [`factory5/`](factory5/), byte-identical to tag `factory5-final` (commit `df9970d`) of our development repository, minus its outdated design notes. [`mandates/`](mandates/) holds the same five mandates, placeholders left in.
- **Submitted run:** run8, 21 December 2026, room `Exposure-10`. One human message (the dispatch); four stages closed.
- **Decisions:** ADR-001 to ADR-042 in [`docs/adr/2026-12-17-five-seat-factory-adrs.md`](docs/adr/2026-12-17-five-seat-factory-adrs.md). Issue numbers such as #16 are in the development repository (github.com/atacolak/dark-factory/issues).

## 1. What it is

The operator dispatches the task, the spec folder and the stages. The seats then split the work, review each other and close each stage; the Conductor's last `CLOSE` is the final report.

It handles any service spec. When the spec also scores the service's decisions against a starting policy, as Exposure does, the Optimizer writes that policy and the Evaluator measures it on instances the Optimizer never sees. The mandates hold the method; the dispatch holds the problem. Evidence: a kit test checks the mandates against the event's vocabulary list ([`test_mandates.py`](factory5/tests/test_mandates.py)); `harness check` reports 0 mandate findings; and the same mandates closed both stages of an unrelated problem ([`problems/cachet/`](factory5/problems/cachet/), a cache service scored on miss cost, with its own simulator) without human input on 17 December (ADR-008).

## 2. Seats

All five run in **OpenCode** on **OpenCode Go**, model **`opencode-go/deepseek-v4.1-flash`**, effort **high**, as each mandate's first lines state.

| Seat | Accountable for | Writes (only writer) | Never |
|---|---|---|---|
| **Conductor** | Every stage ending in `CLOSE` | The stage ledger; the copy of the previous stage folder | Writes service code; judges evidence quality |
| **Builder** | A working service at every `BUILD` | `stage-<N>/` except the policy module | Edits the policy module; reads test sources except to run them |
| **Optimizer** | A policy that loses less than the starting policy | The policy module and its interface tests | Reads the judges' private folders |
| **Verifier** | The spec's contract and interface, on the exact sha posted | Its acceptance list and checks (private) | Reads code before writing the acceptance list; fixes code |
| **Evaluator** | The objective, the time limit and consistency, on the exact sha posted | Its own starting policy, seeds and scorer (private) | Posts its seeds or scorer; reads the Builder's code |

Two rules shape the table. **One writer per file**, fixes as new commits: parallel writers make conflicting decisions without seeing them (ADR-003). **The policy's judge is separate from its author and hidden from it**: optimizers that see their scorer game it. The Darwin Gödel Machine, a self-modifying coding agent, removed the markers its checker relied on, and a reported speedup fell by more than half once the evaluator was hardened (ADR-002, sources there).

**One model for all.** Until 18 December some seats ran `deepseek-v4-pro`. No test showed better work from it; it was slower on the plan limit and cannot read images, which the Verifier's screenshots need (ADR-010, ADR-020, ADR-026, ADR-039).

**No-objective mode.** The Conductor marks each assignment `Objective: yes` or `no` from the spec. With `no`, the Optimizer becomes a second module author and the Evaluator a checker for load, latency and restarts.

## 3. Stand it up

Full steps: [`factory5/RUNBOOK.md`](factory5/RUNBOOK.md). Run commands from the repository root.

| Requirement | Submitted run |
|---|---|
| macOS (seat sandbox uses Seatbelt) | Apple M2 (Mac14,2), 8 cores, 16 GB, macOS 26.5.2 |
| OpenCode with an OpenCode Go login | OpenCode 2.5.1 |
| Band Desktop and Band CLI | Band CLI 0.6.3 |
| Docker, Git, Python 3.12 | Docker 29.10.2, Python 3.12 |
| Kickoff checkout `starfield-buildathon-2026/` (with its `.venv`) next to this repository | same |

The sandbox is macOS-only. Elsewhere, `FACTORY5_NO_SANDBOX=1` registers unconfined seats: unsafe, since a seat can then read every file you can.

1. **Test:** `cd factory5 && python3.12 -m unittest`: 225 tests, 2 skipped without a live browser or model. Stop on any failure. The vocabulary test needs the kickoff checkout next to the repository.
2. **Set up:** `sh factory5/setup.sh <WORKSPACE>`. It creates the five Band agents, copies your OpenCode login into each seat's private state, installs a rendered copy of each mandate, turns off Band's library skills, creates the team "Five-seat factory", grants the Conductor delegation over the peers, seeds `<WORKSPACE>/band-work/result` with one empty commit, and writes `factory5/seats.json`. It refuses a reused workspace.
3. **Permissions:** every seat needs room-text-history read and peer messaging. Do not grant files outside the workspace. The Conductor also needs Band access to `band sessions` for `handoff.py fresh`. In run8 that was refused ("Band access on this computer does not allow this command"), so ADR-035's fresh conversations per stage did not happen; seats resumed from the ledger and their notes (`factory/ledger-2.md`).
4. **Room:** create it, then `band team add --room <ROOM> "Five-seat factory"`.
5. **Dispatch:** fill a copy of [`factory5/TASK.md`](factory5/TASK.md) (RUNBOOK step 6 gives each field for Exposure and Cachet) and send it once, starting with the Conductor's handle. The run8 dispatch is the first human message in `room.json`.
6. **After the last `CLOSE`:** download the room as `room.json`, run `harness check` on a fresh clone, read usage (section 6).

| Variable | Effect |
|---|---|
| `FACTORY5_DOCKER=1` | Seats may use Docker; needed when checks build images. Set in run8. |
| `FACTORY5_NO_SANDBOX=1` | Unconfined seats (unsafe). |
| `FACTORY5_OPENCODE` | Path to `opencode` (default `~/.opencode/bin/opencode`). |
| `FACTORY5_BROWSER` | Set by the launcher ([`sandbox/seat`](factory5/sandbox/seat)) to the kickoff venv's Python, which has Playwright and Chromium, for screenshots. |

| Placeholder | Filled by | From |
|---|---|---|
| `<KIT>`, `<WORKSPACE>`, `<RESULT>` | `setup.sh`, at install | Path of `factory5/`; the argument; `<WORKSPACE>/band-work/result` |
| `<ROOM>` | the seat | The room id in the dispatch |
| `<seat>` | the seat | Its own name in lowercase |
| `@[[<agent-uuid>]]` | `handoff.py post` | Example records only; the tool writes mentions from the handles in `seats.json` |

**Another problem:** write a new dispatch from `TASK.md` with its spec folder, checks, simulator (or `none`) and scoring. The mandates do not change; Cachet ran this way.

## 4. How a stage runs

```text
 ASSIGN ──► CONTRACT ──► BUILD ──► ACCEPT / REJECT   (Verifier)   ─┐
 Conductor  all four     Builder    PASS / FAIL       (Evaluator)  ─┤ same sha
                            ▲                                       │
                            └──── FIX (Conductor, to the owner) ◄───┤ REJECT or FAIL
                                                                    ▼
                    CLOSE on a sha with ACCEPT and PASS ──► copy folder, next stage
```

Every message follows one format, so a script can read it (Appendix A).

1. **ASSIGN.** The Conductor pastes the dispatch and current spec to all peers in numbered parts, never retyped. The next spec opens only after the previous folder closes.
2. **CONTRACT, in parallel.** Builder: the service–policy interface, with a starting/optimized switch. Optimizer: what the policy must see (ADR-013). Verifier: acceptance list from the spec, before any code, without the objective (ADR-004, #24). Evaluator: decision model and constraints, never seeds.
3. **BUILD the starting policy first,** so judges work while the Optimizer searches (ADR-036).
4. **HANDOFF.** The Builder takes the Optimizer's module unchanged, flips the switch and posts a new `BUILD`, or posts `MISMATCH`.
5. **Verdicts on the same sha.** A rejection names the command, expected and actual result, and what the spec allows (ADR-029). `PASS` also goes to the Optimizer, without seeds (ADR-017).
6. **FIX.** Each failing verdict goes once to its owner; no round limit inside the budget (ADR-042).
7. **CLOSE.** In an objective stage the Conductor first waits for the hand-off to land (ADR-011), then checks earlier folders and copies the folder forward.

**The Conductor does not choose its next step: a script (`handoff.py next`) reads the room and prints it** (`WAIT_*`, `NUDGE:<Seat>`, `FIX:<sha>`, `CLOSE:<sha>`, `SHIP_BEST:<sha|none>`, `NEXT_STAGE`). The Conductor posts the one record its mandate gives for that line, waits 100 s, repeats. Not knowing when work is finished is a frequent failure in MAST, a study that classified failures in multi-agent LLM systems; so this is unit-tested code (ADR-005, ADR-011).

| Time box | Value | Enforced by |
|---|---|---|
| `CONTRACT` | 20 min | mandate text |
| Stall nudge | 15 min without an awaited record | `next` |
| First `BUILD` | 45 min after the Builder's `CONTRACT` | `next` |
| Optimization | 75 min after the Optimizer's `CONTRACT` + 10 min grace | `next` |
| Stage budget | 6 h; then no new fix round, but a sent `FIX` or build under review finishes | `next` |
| Backstop | after the budget, 1 h with no record: `SHIP_BEST` | `next` |

Time never decides a verdict (`52759c0`). `SHIP_BEST`: when the stage budget is spent, close on the best build judged so far (ADR-028, ADR-041). Run8 never needed it.

**Verifier**, on a fresh clone of the sha: shipped checks in isolated mode, its acceptance checks, a diff audit, and screenshots of every interface state at 360 and 1280 px, looked at; what it could not run goes under `Not run:` (ADR-020, ADR-021, ADR-033).
**Evaluator**, on a fresh clone: the policy against its own starting policy on new private instances of every variant (one each first, so a clear loss fails fast, then up to 10), in chunks of at most 10 minutes; the consistency audit; the slowest request at maximum volume and the longest run in a 2 CPU / 3 GB container, repeated before a `FAIL`; and the service's starting-policy mode must produce exactly the same loss as the Evaluator's separately written starting policy. `PASS` needs all, with no variant worse than the starting policy (ADR-018, ADR-037, ADR-040, #16).

## 5. How it catches bad work

| Mechanism | Catches | Where |
|---|---|---|
| Acceptance list from the spec before reading code | Code written to the shipped tests; requirements no check asks | `verifier.md` |
| Diff audit of each build | Copied test literals, example-value branches, simulator constants | `verifier.md` |
| Private seeds and own starting policy, new instances per build | A policy tuned to the scorer, or worse on one variant | `evaluator.md` |
| Latency at maximum volume and the longest run, constrained | A service too slow on the longest run | `evaluator.md` |
| Starting-policy mode matched to the Evaluator's own | A wrong starting policy on either side | `evaluator.md` |
| `FIX` to the owner, new commits only | Bad work reaching `CLOSE` | `handoff.py next` |
| Starting policy first; optimized only through `PASS` | A late or broken optimizer costing the stage | `builder.md`, ADR-006 |
| Nudges and the first-`BUILD` deadline | A dead seat or missed wake-up | `handoff.py next` |
| `STUCK` → `DECISION` by the Conductor | Uncovered cases, without asking a human | all mandates |
| Restore of moved stage folders before `CLOSE` | A later commit changing a closed folder | `conductor.md` |

### What it caught in run8

**Stage 4: a response-time fault the shipped checks and the Verifier both passed.** UTC, from `room.json`.

| Time | From → to | Record | What happened |
|---|---|---|---|
| 06:07:37 | Builder → judges | `BUILD 261871d4` | Starting-policy build; shipped checks 4/4 stages. |
| 06:12:25 | Verifier | `ACCEPT 261871d4` | Contract and interface correct. |
| 06:26:56 | Evaluator → Builder, Conductor | `FAIL 261871d4` | 180-day, maximum-volume quarter, 2 CPU / 3 GB: `POST /plans` up to 1,210 ms, `GET /exposures` up to 1,300 ms, limit 1,000 ms. Reproduced. Any one scores a judged quarter 0. |
| 06:27:42 | Conductor → Builder | `BLOCKED FIX round 1` | Evidence copied unchanged. |
| 06:34:49 | Builder → judges | `BUILD 3c8e37e8` | Incremental exposure replay, cached cut-off state, Optimizer's module on. In-process timing: slowest 0.457 s. |
| 06:37:55 | Verifier | `ACCEPT 3c8e37e8` | |
| 06:38:39 | Builder → judges | `BUILD 3c8e37e8` (same sha) | Adds a `FIX:` line and a constrained-container measurement: slowest 0.608 s (`POST /plans`) at maximum volume, 2 CPU / 3 GB. |
| 07:07:51 | Evaluator | `PASS 3c8e37e8` | Slowest 443 ms; every variant better than the starting policy on every instance. |
| 07:09:16 | Conductor → all | `CLOSE 3c8e37e8` | Run complete. |

This check was added the night before: quarters can run 180 days, all earlier measurements used 90, and the four-seat design's build had timed out at 1,004 ms on day 78 of a trial quarter (#16, #22, `2eb3f0d`). Without it this build would have shipped.

**Stage 4: the Optimizer caught a Builder fault.** Its `HANDOFF` at 05:48:07 reported that the service's snapshot code read a field the stage-4 service no longer had. The first `BUILD` (`261871d4`, 06:07:37) ran the starting policy and did not use that code. The Builder fixed it in `b44eede` at 06:10; the fix shipped in the FIX build `3c8e37e8`.

**run7 → run8.** In run7 the Verifier made "beats the starting policy" an acceptance item and rejected the starting-policy build the protocol posts first, which would cost every stage a needless fix round. One sentence in `verifier.md` fixed it (#24, `df9970d`); in run8 every starting-policy build was accepted.

## 6. Time and cost of run8

Delivery time, first to last seat message: 02:04:29 → 07:13:18 UTC, **5 h 09 min**. Dispatch to final `CLOSE`: 5 h 05 min.

| Stage | Closed (UTC) | Duration | Closed on | Records |
|---|---|---|---|---|
| 1 | 03:18:29 | 1 h 14 min | `cf1e5c01` | starting-policy build `ACCEPT` + `PASS`; `HANDOFF`; optimized build `ACCEPT` + `PASS` |
| 2 | 04:15:46 | 57 min | `6f5f50bb` | same; 1 nudge |
| 3 | 05:31:34 | 1 h 16 min | `bbf571d1` | same; 2 nudges |
| 4 | 07:09:16 | 1 h 38 min | `3c8e37e8` | latency `FAIL`, `FIX` round 1, `ACCEPT` + `PASS`; 2 nudges |

Records: 4 `ASSIGN`, 16 `CONTRACT`, 9 `BUILD` (8 distinct shas), 8 `ACCEPT`, 0 `REJECT`, 7 `PASS`, 1 `FAIL`, 1 `FIX`, 4 `HANDOFF`, 5 `NUDGED`, 4 `CLOSE`. Every stage closed on the Optimizer's module. Tool calls: Optimizer 495, Verifier 416, Builder 390, Evaluator 264, Conductor 229. Commits: Conductor 31 (ledgers, folder copies), Builder 16, Optimizer 5; the judges' verdicts are records, not commits.

**Evaluator at each `CLOSE`**, own fresh seeds, change in loss against its own starting policy (+ is better), worst instance in brackets. No instance of any variant was worse than the starting policy.

| Stage | Per variant: mean (worst), instances | Slowest request |
|---|---|---|
| 1 | default +52.4% (+41.9), 10 · largest +61.5% (+56.6), 10 | 86 ms |
| 2 | default +61.8% (+52.1), 10 · largest +68.2% (+62.0), 10 | 92 ms |
| 3 | standard +57.4% (+49.0), shared +68.3% (+57.0), staggered +72.2% (+62.8), 9 each · 180-day standard +57.9%, 1 | 206 ms |
| 4 | standard +59.7% (+51.2), shared +65.5% (+56.2), staggered +70.6% (+66.3), interrupted +66.4% (+58.4), 4 each · 180-day standard +55.9%, 1 | 443 ms |

**Model spend**, from each seat's OpenCode database via [`seat_usage.py`](factory5/seat_usage.py) (counts and times only):

| Seat | Requests | New input | Cache read | Output | Reasoning | Active time | Spend |
|---|---|---|---|---|---|---|---|
| Conductor | 240 | 600,534 | 40,371,328 | 62,073 | 32,633 | 309 min | $0.48 |
| Builder | 334 | 4,702,537 | 127,692,053 | 215,944 | 307,438 | 123 min | $2.27 |
| Optimizer | 367 | 1,797,154 | 164,309,760 | 211,656 | 295,869 | 142 min | $1.60 |
| Verifier | 281 | 3,965,739 | 120,806,965 | 227,316 | 226,463 | 62 min | $2.00 |
| Evaluator | 232 | 912,764 | 61,896,448 | 135,004 | 170,049 | 219 min | $0.78 |
| **Total** | **1,454** | **11,978,728** | **515,076,554** | **851,993** | **1,032,452** | **855 min** | **$7.14** |

- **Spend.** OpenCode Go's request log holds the last 1,000 requests (03:28–07:13 UTC), billed at $5.18. Every row fits one rule with zero error: per million tokens, $0.15 new input, $0.003 cache read, $0.60 output including reasoning, doubled outside 04:00–06:00 UTC. That rule over all 1,454 requests gives $7.14; input and cache-read counts match the databases request for request. Paid: an OpenCode Go subscription ($10 a month), within quota.
- **Requests** include one setup request per seat at 02:03. **Active time** sums each seat's model turns; seats work in parallel, and the Conductor waits inside its turn.
- **Cache read dominates** because each turn resends the conversation; ADR-035's fresh conversations would cut it (section 3).
- **`usage.json` is empty:** `harness usage` reads only Claude Code and Codex logs; the two sessions it found were the operator's and were excluded.

## 7. What we tried that failed

| Run | What the room showed | What we changed |
|---|---|---|
| Cachet (17 Dec) | Stage 1 closed on the starting policy 3 minutes after the Optimizer measured a better one it never handed off. It claimed −57% loss; the Evaluator measured −3% to −8% (tuned on an invented workload). | Hold the stage for the hand-off (ADR-011); tune on the spec's generator, per variant (ADR-016); totals back to the Optimizer (ADR-017); 10+ paired seeds (ADR-018); only real fixes count as rounds (ADR-019); never ship a failed evaluation (ADR-028). |
| run1 (18 Dec) | Starting-policy build passed 8/8, then idled 35 min with no judge working. The Evaluator measured one build for 75 min. A real latency `REJECT` (50 concurrent scans over 1 s) was fixed in 10 min. | `BUILD` the starting policy at once (ADR-036, #14); bound measurement (ADR-037, #15). |
| run2–3 (18 Dec) | Operator-side failures (half-finished setup, Docker sharing a deleted folder, Band's idle timer); run3 stalled in stage 1. In run2 the Verifier rejected a real defect the shipped checks passed. | Setup guards; idle-timer preflight (#20, `445b261`, `7f32e52`); 1-hour backstop (#23). |
| run4 (19 Dec) | Stages 3–4 scored 0 on our bench. The Optimizer read "do not build to the evaluation material" as a ban on the simulator, wrote a weak generator, and rejected a policy worth about 30%. Stage 3 shipped an unjudged build at 13.6 s per plan. | Simulator named in the dispatch (ADR-040); measured build before unjudged (ADR-041); no fix-round limit (ADR-042). [Root cause](docs/review/2026-12-20-run4-root-cause.md). |
| run5 (20 Dec) | Scored 31.4. Valuing linked upgrades only as a fallback cost most of the stage-3 gain (about 20% versus about 69%); small quarters hid it. | Bundles valued together, compared at full size (`4d7676f`); `HANDOFF` states `Units:`, `Carried over:`, `Rounds:`. |
| run6 (20–21 Dec) | Stage 3 selected on one seed of one variant; the weakest variant was never selected on. | Two seeds of every variant (#21, `5d415d7`, `9391120`); latency at the longest run (#16, `2eb3f0d`); skills off (#22). |
| run7 (21 Dec) | Verifier rejected the starting-policy build (section 5). Stopped after 45 min. | One sentence in `verifier.md` (#24, `df9970d`). |
| **run8 (21 Dec)** | **Submitted.** 0 `REJECT`, one real `FIX`. | Locked as `factory5-final`. |

**Found before any live run:** nothing woke an idle Conductor, so it holds a bounded `wait`; `band inbox --wait` returned at once with unread messages, so `wait` acknowledges what it read; the test suite once ran 0 tests while green.

**What we cut:** a simplicity audit ([`docs/review/2026-12-17-simplicity-audit.md`](docs/review/2026-12-17-simplicity-audit.md)) removed a digest check, a resend procedure, two setup modes and seven tests that locked exact sentences. Since then a rule is added only when a room log shows the failure.

**Mandate format:** seven fixed sections, including 12 ground rules identical in all five and a table from incoming to outgoing record. It replaced a 700-word cap that had no source ([`mandate-format.md`](docs/superpowers/specs/2026-12-17-mandate-format.md)). Sizes 1,751–1,809 words, ceiling 1,810, checked by a test.

## 8. Integrity and limits

- **One human message.** `room.json` holds one human text message, the dispatch at 02:04:25 UTC; the five other human events, at 02:02:45, add the seats to the room. No seat asked anything after it: ground rule 8 says "Decide alone: never ask the human, and never wait for a human", and the launcher denies OpenCode's question tool.
- **The dispatch chooses no design.** It is `TASK.md` with paths filled in: specs, checks, simulator, stages, room, and how to work (in order, closed folders unchanged, build to the spec, not the tests).
- **Simulator.** The guide says `world_N.py` "is stage N's simulator and quarter generator, the one the judges use. Like the stage's spec, it is that stage's material: open it when the stage starts." The dispatch names it, not the mandates, because it is track detail. The Optimizer and Evaluator run it with their own seeds once its stage opens; no code may copy its constants, schedules or names, and the Verifier audits this (ADR-040).
- **Nothing outside the room posts into it.** Liveness is the Conductor's own `wait`; [`watch.sh`](factory5/watch.sh) only reads the room.
- **Empty memory, skills off.** Each seat started with no saved memory, and `setup.sh` runs `band agent skills none`, so the mandate is a seat's only standing instruction (#22, `4a413a8`).
- **Sandbox.** Each seat runs under a Seatbelt profile ([`sandbox/`](factory5/sandbox/)) with a clean environment: it writes only under `band-work/`, never another seat's private folder, and cannot read the operator's home, other repositories or the keychain (`tests/test_sandbox.py`). It can still read other processes' arguments and environment, use the Band socket as its own agent, and reach the network; nothing in the tools stops it writing outside its write set inside `band-work/` (the mandates forbid it; the Verifier's audit and the room log check it).
- **Git history.** Unrewritten; each seat commits under its own author (`Builder <builder@factory5.invalid>` …; ADR-023). Commits that are not the seats': the development archive's root commit (`ecdf151`), the setup seed commit that created the empty result repository (`811ae2a`), the operator's `room.json` commit (`fdcab16`), a merge bringing the seats' history in unchanged (`e5f617f`), and the operator's submission commits (mandates, `usage.json`, kit, docs, `FACTORY.md`, `README.md`). None touches `stage-N/`.

## 9. Known gaps

- Fresh conversations per stage did not run (section 3); the Band access setting was not resolved before the run.
- The 20-minute `CONTRACT` box is mandate text only.
- If the Conductor's own model call dies, nothing restarts it.
- `SHIP_BEST` does not check which policy switch is on, and has never run in a submitted run.
- No-objective mode has not run on a spec without an objective.
- Five seats are not proven better than four on the same mandates; Appendix C compares two whole designs.

## Appendix A. Record protocol

```text
BUILD stage=4 sha=3c8e37e8a14e53281e24ef2a189d2d416feaa66c
@[[<Verifier id>]] @[[<Evaluator id>]] @[[<Conductor id>]]

Checks: <exact command> -> 4/4 ...
Switch: POLICY_SWITCH = optimized
Claim: <what the author measured>
```

- **Verbs:** `ASSIGN`, `CONTRACT`, `BUILD`, `ACCEPT`, `REJECT`, `PASS`, `FAIL`, `CLOSE`, `BLOCKED`. `BLOCKED` carries side messages by its first evidence word: `HANDOFF`, `FIX`, `NUDGED`, `STUCK`, `DECISION`, `MISMATCH`.
- **[`handoff.py`](factory5/handoff.py) `post`** sends every record. It refuses a sha that does not exist, is not an ancestor of `HEAD`, or sits on an unclean tree; writes the first line and mentions itself; confirms delivery by re-reading the room and never resends (exit 3: sent, unconfirmed). It refuses a `HANDOFF` without `Result:`, `Units:`, `Carried over:`, `Selection:` and `Rounds:`.
- **Mentions decide who wakes.** No acknowledgements.
- **A verdict belongs to one sha** and never carries over. Judges test the exact sha in their own clone.
- **The ledger** `factory/ledger-<N>.md` ([template](factory5/ledger-template.md)), written only by the Conductor, holds requirements, `Objective:`, start time, every decision with its reason, and the outcome. Every seat reads it first on every wake, then its private notes.

Why: prose handoffs were missed in earlier rooms, and repeated steps are frequent in MAST (ADR-005).

## Appendix B. How the Optimizer searches

A procedure, not an algorithm, so it carries to another problem (ADR-007, ADR-038, #23).

1. Build a fast local evaluator from the starting policy and the named simulator, fresh seeds, every variant. Compare at full size: small instances hide large gains.
2. Write down the decision's shape: what is known, which choices share a cost or only work together. Start from the last stage's module.
3. Value bundles, not single choices: upgrades that only work together, or that share one limited slot, valued as one bundle.
4. The largest cause of remaining loss picks the next round, plus one candidate from a different family.
5. Select on two or more seeds of every variant. Every candidate is scored on the same seeds, so differences come from the policy, not the draw. Rank by mean gain; reject any candidate worse than the starting policy on a variant. Run more seeds only for candidates too close to call; drop clear losers early. If full size is slow, try many candidates small, then only the best at full size. Keep a change only if it also wins on seeds not used to select it (#21).
6. Reject a candidate whose slowest decision on the longest run exceeds half the time limit; bound search by work, not clock (#16).
7. Stop at 75 minutes or after three full-size rounds without gain.

## Appendix C. Comparison with the four-seat design (v3.13)

Our team built this factory and the four-seat design (v3.13) in parallel, and agreed one comparison before choosing (#19): each design's stage folders as containers (2 CPUs, 3 GB), on the same 13 development quarters (3 per stage for stages 1–3, 4 for stage 4, our seeds), scored as the guide describes (`100 × (start_loss − loss) / start_loss`) against one shared starting-policy build, by [`tools/compare/score.py`](tools/compare/score.py). Raw scores: [`docs/bench/`](docs/bench/).

| | Stage 1 | Stage 2 | Stage 3 | Stage 4 | Weighted (N/10) | Broken quarters | Slowest request |
|---|---|---|---|---|---|---|---|
| **This factory, run8** | 54.0 | 57.1 | 65.2 | 62.3 | **61.3** | 0 | 0.53 s |
| Four-seat design (v3.13) | 47.0 | 50.7 | 64.3 | 60.1 | 58.2 | 0 | 0.55 s |
| This factory, run5 | 53.0 | 55.9 | 24.0 | 19.4 | 31.4 | 0 | 0.21 s |
| This factory, run4 | 51.1 | 55.1 | 0 | 0 | 16.1 | 3 | 1.00 s |

Caveats: 13 quarters cannot separate the top two rows with confidence; these are our seeds, not the judges' held quarters, with no cap or scaling by check pass rate; the top two rows were scored together on 21 December, the others on 20 December (the four-seat design then: same stage scores, slowest 0.93 s), and slowest-request times vary by about 0.4 s between sessions.

| | Four-seat design (v3.13) | This factory |
|---|---|---|
| Who measures the policy | Its author (the tuner) | A separate seat with private seeds |
| Coordination | `advance.py` posts records | `handoff.py` posts and confirms; `next` computes the move |
| Submitted-style run | 6 h 33 min, 1 human message | 5 h 09 min, 1 human message |

What we took from it: its stage-4 planner's shape became Appendix B step 3 (#23); naming the simulator in the dispatch (ADR-040); no fix-round limit (ADR-042). Its 180-day timeout is why our judges time the longest run (section 5).

## Appendix D. Pointers

- Kit [`factory5/`](factory5/): [`handoff.py`](factory5/handoff.py), [`setup.sh`](factory5/setup.sh), [`RUNBOOK.md`](factory5/RUNBOOK.md), [`TASK.md`](factory5/TASK.md), [`seats.example.json`](factory5/seats.example.json), [`tests/`](factory5/tests/). Mandates: [`mandates/`](mandates/).
- Run8: [`room.json`](room.json), [`usage.json`](usage.json), [`factory/`](factory/) ledgers, `stage-1/` to `stage-4/`.
- Decisions: [ADRs](docs/adr/2026-12-17-five-seat-factory-adrs.md); issues #1–#24 in the development repository. Research, each citation marked verified first-hand, secondhand or from memory: [`docs/research/`](docs/research/). Reviews: [`docs/review/`](docs/review/). Bench: [`docs/bench/`](docs/bench/).
