# Five-seat factory

Status on 17 December 2026: the kit is built and unit-tested offline. **It ran once in a live room:** the Cachet practice problem on 17 December 2026. Both stages closed without human input: stage 1 on the starting policy, stage 2 on an optimized one that cut cost by 4.5-8.6% against the reference. The changes made after that run (ADR-011 onwards) have not run live yet. Section 5 marks each mechanism `code, unit-tested` or `mandate text only`. Sections 8 and 10 get filled from the first rehearsal.

## 1. What it is

A team of five coding-agent seats in one Band room that takes one dispatched task plus a staged specification and delivers a service stage by stage, with no human input after the dispatch.
It is meant for any spec-driven build. It is designed to handle specs that embed an optimization problem: a decision policy inside the service, scored against a reference policy the spec describes.
Nothing in `mandates/` names a problem. The task text carries the problem; the mandates carry the method.
One small tool, [`handoff.py`](handoff.py) (Python standard library only), types the handoffs and computes the Conductor's next step.
Second problem for the genericity check: [`problems/cachet/`](problems/cachet/), a two-stage synthetic spec with its own simulator; the factory closed both stages of it live on 17 December 2026, before the changes from ADR-011 onwards (the simulator itself is unit-tested).

## 2. Seats and models

All seats run in OpenCode with the OpenCode Go provider. Each mandate starts with `Harness:`, `Model:`, `Provider:` and `Effort:` lines.

| Seat | Model, effort | Role | Writes (only writer) | Reads | Never |
|---|---|---|---|---|---|
| Conductor | `opencode-go/deepseek-v4.1-flash`, high | Opens stages, routes fixes, closes | The stage ledger; the stage folder copy after `CLOSE` | Dispatch, specs, records, `next` output, git state | Writes product code; judges evidence quality |
| Builder | `opencode-go/deepseek-v4.1-flash`, high | Builds the service | `stage-<N>/` except the policy module | Spec, ledger, `CONTRACT`s, the files a `HANDOFF` names | Edits the policy module; reads tests except to run them |
| Optimizer | `opencode-go/deepseek-v4.1-flash`, high | Improves the policy behind the agreed interface | The policy module and its interface tests; its private simulator and experiment log | Spec, ledger, `CONTRACT`s, service code | Reads the Verifier's or Evaluator's private folder |
| Verifier | `opencode-go/deepseek-v4.1-flash`, high | Correctness from the spec | Its acceptance list and checks (private folder) | Spec, code at the sha under test, shipped test sources (audit only) | Reads code before writing the acceptance list; fixes code |
| Evaluator | `opencode-go/deepseek-v4.1-flash`, high | Objective, latency and consistency gates | Decision model, independent reference policy, held-out instance ids, scorer (private folder) | Spec and its evaluation material, code at the sha under test | Posts held-out ids or scorer; reads the Builder's code to write its reference |

All five seats run `deepseek-v4.1-flash` (ADR-039). The Optimizer ran `deepseek-v4-pro` until 18 December: pro is older (last updated 13 August, against 14 December for flash), scores lower than flash on most agentic coding benchmarks we compared, and used the operator's plan limit fastest. No test of ours showed that pro optimizes better. The Verifier must read screenshots, which flash accepts. See ADR-039, ADR-026 and ADR-020.

**Without a quantitative objective** the Optimizer becomes a second module author plus performance work, and the Evaluator a second verifier for load, latency and restarts. The Conductor states `Objective: yes|no` in every `ASSIGN` part. This mode is untested on any planned run.

## 3. Stage protocol

```
 dispatch (one human message)
     │
     ▼
 ASSIGN ──► CONTRACT ──► BUILD ──► ACCEPT/REJECT  (Verifier)  ─┐
 Conductor   all four     Builder   PASS/FAIL     (Evaluator) ─┤ same sha
 task+spec   in parallel     ▲                                 │
 part i/k                    └──── FIX, until 6 h budget ◄─────┤ REJECT or FAIL
                                                               ▼
                       CLOSE (ACCEPT and PASS on the latest BUILD sha)
                       or CLOSE on SHIP_BEST (budget spent)  ──► next stage
```

- **ASSIGN.** The Conductor pastes the complete task and the current spec to all four seats in numbered parts (`part i/k`), line ranges pasted, never retyped.
- **CONTRACT.** Builder and Optimizer post the interface (input, decisions, fallback, switch). The Optimizer decides the input snapshot and adds the decision model: what is unknown, what is learned over time, what a choice now rules out. The Verifier posts its acceptance list, written from the spec before any code exists. The Evaluator posts the decision model, never its held-out data.
- **BUILD.** The Builder's first integrated commit ships the reference policy behind a configuration switch, and the Builder posts `BUILD` on it as soon as its checks pass, so the judges work while the Optimizer does (ADR-036). The Optimizer hands its module over with a `BLOCKED` record whose evidence starts `HANDOFF`. The Builder switches to it in a new commit and posts a new `BUILD`.
- **Verdicts.** Verifier and Evaluator judge the same sha in parallel. A verdict never carries over to a new sha. The Evaluator's `PASS` goes to the Builder, the Optimizer and the Conductor, so the Optimizer sees the held-out numbers; the `BUILD`'s `Claim:` line lets it report claimed against measured.
- **CLOSE.** From stage 2 on, the Conductor copies the closed folder forward (without `.git`) and opens the next spec. Earlier folders are never changed again. In an objective stage (`Objective: yes` in the `ASSIGN`) the Conductor does not close while optimization is pending: no `HANDOFF` yet and under 85 min since the Optimizer's `CONTRACT` (75 min box plus 10 min grace), or a `HANDOFF` under 30 min old whose sha the latest `BUILD` does not name. It waits, nudging the Builder once if the `HANDOFF` is older than 15 min. While the box is open, an Evaluator-only failure in fix round 1 is left to the Optimizer (from round 2 on it is the Builder's): no Builder nudge until a newer `HANDOFF`, the box closing or a Verifier `REJECT`.
- **Time boxes** (ground rule 12): `CONTRACT` 20 min (mandate text only), optimization 75 min after the Optimizer's `CONTRACT`, stall nudge 15 min, stage 6 h. Time never decides a verdict: past the budget no new fix round starts, but a `FIX` sent within it, or a build in review, still finishes. Only a room silent for 1 h ends that wait. Fix rounds have no limit inside the stage budget (ADR-042).

**Record format.** Every handoff is one room message posted by `handoff.py post`:

```text
BUILD stage=2 sha=<40 hex>
@[[<seat id>]] @[[<seat id>]]

<evidence: exact commands and results>
```

- Verbs: `ASSIGN CONTRACT BUILD ACCEPT REJECT PASS FAIL CLOSE BLOCKED`. `BLOCKED` carries the side messages by the first evidence word: `HANDOFF`, `FIX`, `NUDGED`, `STUCK`, `DECISION`, `MISMATCH`.
- `post` checks the sha exists, is an ancestor of `HEAD` and the tree is clean. It sends with `band send --body-file`, confirms by re-reading the room, and never resends (exit 3 = sent, unconfirmed).
- `post` writes the mentions line as `@owner/handle` (`band send` refuses `@[[id]]`); Band stores and returns it as `@[[id]]`, shown above. It addresses the seats that must act.
- `next` only counts verbs from the seat that owns them (only the Builder's `BUILD`, only the Verifier's `ACCEPT`, and so on).

**Ledger.** One file per stage, `factory/ledger-<N>.md` in the result repository, from [`ledger-template.md`](ledger-template.md). Only the Conductor writes it. Every seat reads it first on wake. It holds the stage start time, `Objective: yes|no`, decisions with reasons (including `FIX sent for <sha>`), and the outcome.

**The Conductor's next step is computed, not judged.** `python3 handoff.py next --room R --stage N --started T` reads the room and prints one action: `WAIT_CONTRACTS`, `WAIT_BUILD`, `WAIT_VERDICTS`, `NUDGE:<Seat>`, `FIX:<sha>`, `CLOSE:<sha>`, `SHIP_BEST:<sha|none>` or `NEXT_STAGE`. Joining verdicts by sha, counting fix rounds (a build counts only if the previous sha had a final `REJECT` or `FAIL` when it was posted), choosing `SHIP_BEST` (the latest sha with final `ACCEPT` and `PASS`, else the latest with a final `ACCEPT` that failed only on the objective with latency measured, else the latest with a final `ACCEPT` and no Evaluator verdict, else `none`) and measuring the budget is deterministic code ([`handoff.py`](handoff.py), `next_action`), because a cheap model doing that arithmetic risks "unaware of termination", 12.4% of the failures MAST labelled [A8] (V).

## 4. Why this shape

A spec with an embedded policy has four layers. Each is verified differently, so each gets an owner who does not also author it.

| Layer | What it is | Verified by | Typical failure | Seat that checks it |
|---|---|---|---|---|
| Contract | Interface behavior, rules, persistence, concurrency | Spec-derived tests, pass/fail | Code written to the visible tests | Verifier |
| Constraints | Latency, memory, resource limits | Gates measured at the worst case | Only typical-case timing measured | Evaluator (latency at max volume) |
| Objective | Score of a decision policy on unseen instances, against the reference | Paired score on held-out instances | Overfitting; gaming the scorer | Evaluator |
| Experience | Human-facing UI states | Rendered inspection at the extremes | Only typical data checked | Verifier (screenshots at 360 px and 1280 px, looked at; an unrendered item is not passed) |

Two research lessons fix the rest:

1. **One writer per artifact.** Parallel writers make conflicting implicit decisions [A13] (V). Write sets are disjoint; the Builder alone integrates.
2. **The scorer must be independent of, and hidden from, whoever optimizes against it.** Optimizers game scorers they can see:
   - the Darwin Gödel Machine removed the markers its checker relied on, and hacked more when the scorer was visible [B13] (V);
   - a claimed 3.13× speedup fell to 1.49× once the evaluator was hardened [B20] (V);
   - hiding tests cut cheating on impossible tasks from 50–76% to about 0%; making them read-only stopped edits but not special-casing [A9] (V; per-model details S).

   So the Evaluator is a separate seat with its own reference policy and held-out instance ids, and the Optimizer trains only on instances it generates itself (ADR-002). Both generate them with the simulator the task names, when it names one (ADR-040).

The Verifier writes its acceptance list from the spec before reading code because separating test design from coding is the best-supported split: test accuracy 61% → 87.8%, pass@1 71.3 → 79.9 in AgentCoder [A1] (V).

**The cost of five seats.** More agents is not free: across 260 configurations the mean gain was −0.3%, and every multi-agent setup lost 2–15% on SWE-bench Verified [A15] (V). We keep the cost down with disjoint write sets, one typed record per transition, no acknowledgement messages, and parallel Verifier and Evaluator. Whether that is enough is the first thing a rehearsal must show (section 9).

## 5. How it catches and recovers from bad work

| Mechanism | What it catches | Where | Status |
|---|---|---|---|
| Acceptance list written from the spec before reading code | Code written to the shipped tests; requirements no shipped check asks about | `mandates/verifier.md` | `mandate text only` |
| Acceptance tests rules every valid result obeys, an exact output only where the spec fixes it; `ACCEPT` lists `Not run:` (only what the seat cannot run); rejections state `Allowed:` | Rejecting a correct build for one of several allowed outputs; an unreported skipped check | `mandates/verifier.md`, `mandates/evaluator.md` | `mandate text only` |
| Fresh clone of the exact `BUILD` sha by both judges; shipped checks run in isolated mode | "Works on my tree"; verdicts on the wrong revision | `mandates/verifier.md`, `mandates/evaluator.md` | `mandate text only` |
| Diff audit: literals copied from tests, branches on example values, other seats' private paths | Special-casing; reading private material | `mandates/verifier.md` | `mandate text only` |
| Held-out instance ids drawn by the Evaluator, never posted; paired objective against its own reference | Overfitting; a policy worse than the reference | `mandates/evaluator.md` | `mandate text only` |
| Reference policy written twice (Builder in the service, Evaluator in its scorer); results must match on the same instances | A wrong reference on either side (differential check [D5], [D7], V) | `mandates/evaluator.md` | `mandate text only` |
| `REJECT`/`FAIL` with exact command, expected and actual; Conductor routes one `FIX` per sha to the owner; no limit on fix rounds inside the stage budget (a build counts as a round only if the previous sha had a failing final verdict when it was posted); fixes are new commits, never amends | Bad work reaching `CLOSE` | `handoff.py` `next_action`; mandates | `code, unit-tested` (round counting, `FIX` action); `mandate text only` (owner routing) |
| Anytime rule: the first integrated commit ships the reference policy behind a switch; an optimized policy stays only with a `PASS`. On an objective-only `FAIL` the Optimizer gets one retry (fix round 1 with the optimization box open); otherwise the Builder switches back to the reference in a new commit | A late or broken optimizer costing the stage | `mandates/builder.md`, ADR-006 | `mandate text only` |
| Stall nudge: no record for 15 min → one `NUDGED` to the seat that owes it; after a failing verdict, 15 min with no new `BUILD` → nudge the Builder once. Once 45 min have passed since the Builder's own `CONTRACT`, the first `BUILD` is due even if another seat never posted its `CONTRACT`: the Builder is nudged | A seat that died or missed its wake-up | `next_action` | `code, unit-tested` |
| Stage budget 6 h spent, and no `FIX` sent within it or build in review is still finishing (or the room has been silent for 1 h) → `SHIP_BEST`: close on the latest sha with `ACCEPT` and `PASS`, else the latest with `ACCEPT` whose only failure is the objective, with latency measured, else the latest with `ACCEPT` and no Evaluator verdict (restoring that folder if `HEAD` moved), or on the latest sha with outcome `failed` if there is none. Never waits for a human | A stage that will not converge | `next_action`, `mandates/conductor.md` | `code, unit-tested` (action); `mandate text only` (restore and close) |
| Bounded wait: the Conductor loops `handoff.py wait` (100 s; acks what it read, sleeps out the rest so it cannot spin), then re-runs `next` | Nothing waking an idle Conductor | `handoff.py` `wait` | `code, unit-tested` (fake Band) |
| `STUCK` → `DECISION`: a peer that cannot proceed posts `STUCK` once; the Conductor decides alone (reference behavior, smallest scope, or resent parts) | Situations the mandates do not cover | mandates | `mandate text only` |

The typed record format, sha check and confirmed `post` are also `code, unit-tested` ([`tests/`](tests/)). **Observed live: both stages of the Cachet practice problem on 17 December 2026; nothing changed since then (ADR-011 onwards).** The mechanisms behind the typed records and the bounded wait answer failures seen in an earlier factory's rooms on another branch (handoffs written as prose were missed; operators had to wake an idle coordinator; ADR-005 and `docs/research/2026-12-17-agent-liveness-stalls.md`), not in this factory.

**Known gaps:**
- `SHIP_BEST` picks an `ACCEPT`ed sha the Evaluator has not judged only if no measured build within the time limit exists (ADR-041); `next` does not check which policy switch is on.
- The 20 min `CONTRACT` box exists only in mandate text; no code enforces it.
- `metrics.py` counts every sender that is not a seat as the human, so a system message in the room would inflate the human-message count (check in the first live room).
- If the Conductor's own model call dies, nothing restarts it. Its turn is long by design; whether OpenCode compacts it is unverified.
- Band behavior `handoff.py` depends on is unverified: the room-message JSON shape, `band inbox --wait` and ack from an OpenCode seat, and the shell-tool timeout. [`RUNBOOK.md`](RUNBOOK.md) lists what to observe in the first room.

## 6. Integrity and its limits

- **One human message.** The dispatch ([`TASK.md`](TASK.md)) gives the task, the spec location, the stages and the room. It chooses no design. After it, no seat asks the human anything (ground rule 8: "Decide alone: never ask the human, and never wait for a human"). A seat that cannot proceed posts `STUCK`; the Conductor decides or records the blocker as the stage outcome.
- **No outside process.** Liveness is in-band: the Conductor's own bounded `wait`. No watchdog, hook or script posts into the room.
- **Stages are sequential.** The Conductor reads and posts a spec only when its stage opens, and changes nothing in a closed folder.
- **Seats run in an OS sandbox.** Each seat's OpenCode starts under a macOS Seatbelt profile ([`sandbox/`](sandbox/)) with a clean environment, so instruction-level isolation is backed by file confinement on the operator's machine: a seat reads system paths, the kit, the kickoff checkout and its own private folder, and writes only `band-work/` (never another seat's private folder). Home-folder files, user preferences, other repositories, the operator's terminals, other Unix sockets, launchd, AppleEvents and the keychain are refused; `tests/test_sandbox.py` probes this. Docker is off by default.
- **Limits of the sandbox** (operational rules in the runbook's "Before a run: hygiene"):
  - a seat can read the arguments and environment of every process the operator runs (Seatbelt cannot narrow this), so tokens in other processes are exposed;
  - the Band socket is open: a seat can use the Band Human API (`band room ...`) as its agent;
  - the network is open (Seatbelt cannot filter domains), so unauthenticated local services on loopback are reachable, and listening is not confined;
  - a seat can plant git config or hooks in the result repository that would run unconfined if the operator ran `git` there;
  - each seat can read its copy of the OpenCode login;
  - Docker, when turned on, reaches whatever Docker Desktop's file sharing allows;
  - `sandbox-exec` is deprecated by Apple, though macOS agent tools (Codex, Claude Code) still use it.
- **What the tools do not prevent:** a seat editing files outside its write set inside `band-work/`; a seat reading test sources beyond running them; a model asking the human a question if the OpenCode question tool is available (the launcher denies it; to be checked in the first room). The mandates forbid each of these; the Verifier's audit and the room log are the only checks.
- **Mandates hold no problem vocabulary.** `tests/test_mandates.py` checks them against the event's term list and needs the kickoff checkout: without it that test errors.
- **Start the judged run with empty seat memory**, in a fresh room and a fresh result repository.

## 7. Stand it up

Full steps: [`RUNBOOK.md`](RUNBOOK.md). In short:

1. `cd factory5 && python3.12 -m unittest`. Stop on any failure.
2. `sh factory5/setup.sh <WORKSPACE>`: creates the five Band agents, installs a copy of each mandate with paths filled in, saves the team, seeds the result repository with one commit, writes `seats.json`.
3. In Band Desktop, per seat: grant room-text-history read and peer messaging; set no git author: the launcher sets one for each seat. (Printed as a checklist by `setup.sh`.) Do not grant files outside the workspace unless a seat reports a permission prompt.
4. Create a room; `band team add --room <ROOM> "Five-seat factory"`; write the room id into `seats.json`.
5. Fill a copy of [`TASK.md`](TASK.md) and send it once, mentioning the Conductor. Then hands off.
6. The Conductor's last `CLOSE` is its final report (its evidence lists every stage's outcome). Then collect the evidence: RUNBOOK, "When the run ends".

## 8. Cost and time

Fill these tables from the submitted run. Only the practice run below is measured yet.

| Per stage | Stage 1 | Stage 2 | Stage 3 | Stage 4 | Source |
|---|---|---|---|---|---|
| Stage minutes, `ASSIGN` to `CLOSE` | TBD | TBD | TBD | TBD | `metrics.py` |
| Outcome (closed / shipped best / failed) | TBD | TBD | TBD | TBD | ledger |

| Whole run | Value | Source |
|---|---|---|
| Rejections that changed the work (`REJECT`/`FAIL` followed by a `BUILD` on a new sha) | TBD | `metrics.py` |
| Nudges sent | TBD | `metrics.py` |
| Human messages after the dispatch (must be 0) | TBD | `metrics.py` |
| Records per seat | TBD | `metrics.py` |

**Submitted run, per seat:** TBD. Paste the table that `python3 factory5/seat_usage.py <WORKSPACE>` prints, and enter the spend from the OpenCode Go usage page (reading before the run, reading after it, difference).

`usage.json` cannot show these seats: `harness usage` reads only Claude Code and Codex logs. It still goes into the repository. `metrics.py` reads only room messages.

**Practice run (Cachet, both stages, 17 December 2026), per seat.** Before ADR-026, so the Conductor and the Verifier were still on the stronger model:

| Seat | Model | New input | Cache read | Cache write | Output | Reasoning | Active time | Spend |
|---|---|---|---|---|---|---|---|---|
| Conductor | `opencode-go/deepseek-v4-pro` | 466,386 | 9,795,612 | 13,127 | 14,602 | 41,348 | 40 min | not recorded |
| Builder | `opencode-go/deepseek-v4.1-flash` | 122,660 | 8,676,864 | 15,200 | 42,973 | 32,647 | 15 min | not recorded |
| Optimizer | `opencode-go/deepseek-v4.1-flash` | 109,703 | 4,481,024 | 29,947 | 28,474 | 29,296 | 15 min | not recorded |
| Verifier | `opencode-go/deepseek-v4-pro` | 506,009 | 10,104,380 | 14,999 | 38,577 | 71,357 | 24 min | not recorded |
| Evaluator | `opencode-go/deepseek-v4.1-flash` | 153,657 | 5,066,624 | 15,180 | 26,937 | 22,561 | 11 min | not recorded |
| Total | | 1,358,415 | 38,124,504 | 88,453 | 151,563 | 197,209 | 105 min | not recorded |

Active time is the sum of each seat's model turns, including the tools and waits inside them. Seats work in parallel, so the total is not the length of the run.

### One handoff, start to finish

TBD. Take one real handoff from the submitted run's `room.json`, preferably one where a check changed the work (`REJECT` or `FAIL`, then a new `BUILD` that passes). If the run has none, use `HANDOFF`, `BUILD`, `PASS`. Use the same example in the presentation and the video.

| Time (UTC) | From → to | Record and sha | What was checked | Result |
|---|---|---|---|---|
| TBD | TBD | TBD | TBD | TBD |

## 9. What we cut and why

The kit was over-engineered before it ever ran. Each review round added a rule against a failure a reviewer imagined; the mandate word ceiling went 700 → 1,500 → 1,800 → 1,810 so that no reviewed rule had to go. A read-only simplicity audit ([`../docs/review/2026-12-17-simplicity-audit.md`](../docs/review/2026-12-17-simplicity-audit.md)) found about 35–45% of the kit removable without touching a design decision. We removed:

- the `ASSIGN` digest check (a mismatch changed nothing; `part i/k` stays);
- the `REPOST` procedure (exit 3 now means "sent, do not resend"; a lost record is caught by the nudge);
- `setup.sh --resume` and `--dry-run` (after a failure, delete the agents and rerun);
- the `FIX (more)` forward (owners already receive every verdict);
- `STUCK` tracking inside `next` (`wait` now prints the first evidence line of each message it acks);
- seven tests that locked exact mandate sentences;
- a dead `--objective` flag.

Result: 128 → 106 tests at the audit, `setup.sh` 186 → 146 lines, mandates 7,151 → about 6,900 words.

**Principle from now on: add a rule only when a room log shows the failure.**

Supporting evidence:
- Coding agents over-produce: median change size 0.67–8.2× the reference fix across agents, and a short "make minimal changes" instruction cut it about 40% ([E8], arXiv 2612.04613; S, abstract page only).
- Prefer simple workflows with stopping conditions in the harness ([D13], Anthropic, "Building effective agents"; M, from memory).
- Multi-agent setups lose on sequential tasks and coordination cost grows with protocol depth ([A15], arXiv 2512.08296; the −0.3% mean is V, the sequential-task figures S via the audit).

**The seat count is a risk the first rehearsal must test.** No run has shown that five seats beat four. If a stage overruns the stage budget or stalls on the verdict join, merge the Evaluator into the Verifier (one "Judge" verdict per sha). That keeps the scorer away from the Optimizer and keeps two code authors; `next` only needs the `PASS` requirement dropped. Deferred cuts (the dirty-tree check with per-seat posting clones, `MISMATCH`, the four duplicated ledger fields) wait for live evidence.

## 10. What failed and what we changed

**In review (before any live run):**
- **The 700-word mandate cap had no source** and was already forcing rules out of the Conductor mandate. Dropped; replaced by a section format ([`../docs/superpowers/specs/2026-12-17-mandate-format.md`](../docs/superpowers/specs/2026-12-17-mandate-format.md)).
- **Deadlock: nothing woke an idle Conductor.** Band has mention routing but no timers. Fix: peers mention the Conductor on `CONTRACT`, `HANDOFF` and `MISMATCH`, and the Conductor holds a bounded `wait` instead of ending its turn.
- **`band inbox --wait` returns at once while unacked messages remain,** so the first wait could spin. Fix: `wait` acks what it read and sleeps out the rest of the timeout.
- **Deadlock after a `FIX`:** no record was due to wake anyone. Fix: the FIX-state nudge to the Builder after 15 min.
- **`STUCK` was invisible** because `wait` acked messages without showing them. First fixed inside `next`, then moved to the `wait` output in the cuts.
- **`SHIP_BEST` pre-empted a valid `CLOSE`** when the budget ran out on a sha with both `ACCEPT` and `PASS`. Fixed by checking `CLOSE` first.
- **The test suite ran 0 tests** (no `tests/__init__.py`) while reports said green. Fixed by adding the file.

**From live rehearsals:**

_(empty: fill from the first room. For each entry: what the room log shows, what changed, which commit.)_

## 11. Pointers

- Mandates: [`mandates/`](mandates/). Tool: [`handoff.py`](handoff.py). Setup: [`setup.sh`](setup.sh), [`RUNBOOK.md`](RUNBOOK.md). Dispatch: [`TASK.md`](TASK.md). Outcome: [`metrics.py`](metrics.py).
- Design: [`../docs/superpowers/specs/2026-12-17-five-seat-factory-design.md`](../docs/superpowers/specs/2026-12-17-five-seat-factory-design.md) (section 10 holds the post-review decisions).
- Decisions: [`../docs/adr/2026-12-17-five-seat-factory-adrs.md`](../docs/adr/2026-12-17-five-seat-factory-adrs.md) (ADR-001 to ADR-033).
- Research: [`../docs/research/2026-12-17-factory-and-optimizer-research.md`](../docs/research/2026-12-17-factory-and-optimizer-research.md); citations with marks in [`../docs/research/references.md`](../docs/research/references.md) (V verified first-hand, S secondhand, M from memory); liveness: [`../docs/research/2026-12-17-agent-liveness-stalls.md`](../docs/research/2026-12-17-agent-liveness-stalls.md).
- Simplicity audit: [`../docs/review/2026-12-17-simplicity-audit.md`](../docs/review/2026-12-17-simplicity-audit.md).
