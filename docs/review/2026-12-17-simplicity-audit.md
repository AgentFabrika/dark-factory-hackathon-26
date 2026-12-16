# Simplicity audit: `factory5/` kit

Auditor: Opus 5.5, read-only. Date: 17 December 2026. Branch `irem`, HEAD `b4288e9`. All 128 tests pass (`python3 -m unittest`, 12.1 s).
Evidence marks follow the brief: S = secondhand. File references are `path:line` relative to `factory5/` unless a path says otherwise.

## 0. Verdict

**Yes, the kit is over-engineered, and the over-engineering is concentrated in the protocol layer.** The problem is not the core design. It is the escalation and liveness sub-protocol (STUCK, DECISION, NUDGED, REPOST, FIX (more), MISMATCH, plus handoff-measured stalls), the setup recovery paths, and the tests that lock in exact wording. All of this grew through review rounds, and **the factory has never run in a live room**. Every one of those mechanisms guards a failure a reviewer imagined, not one this factory produced. About 35–45% of the kit can go without touching an ADR.

The core is sound and should stay: the typed first line, sha validation, the no-resend post, a deterministic `next`, reference-first delivery, a scorer separate from the optimizer, and the vocabulary tests.

## 1. Measurements

| Metric | Value |
|---|---|
| `handoff.py` | 447 lines: 381 code, 3 comment, 63 blank; 23 functions |
| Longest functions | `next_action` 84 lines (`handoff.py:278`), `main` 68 (`:376`), `wait` 31 (`:169`), `post` 31 (`:127`) |
| CLI subcommands | 3 (`post`, `next`, `wait`); `next` takes 6 flags, one of them dead (see C1) |
| Record verbs | 9 (`handoff.py:14`) |
| `BLOCKED` evidence prefixes | 7: FIX, FIX (more), HANDOFF, MISMATCH, STUCK, DECISION, NUDGED. Plus a modifier, ` (REPOST)`. **16 message kinds in total** |
| `next_action` outputs | 9 actions: NEXT_STAGE, CLOSE, SHIP_BEST (sha or none), STUCK, NUDGE, FIX, WAIT_CONTRACTS, WAIT_BUILD, WAIT_VERDICTS |
| Time constants | 4 in code (`handoff.py:203-206`), 5 in mandates (CONTRACT 20 min is in text only and not enforced) |
| Mandates | 5 files, 581 lines, **7,151 words** (1,285–1,501 each) |
| Ground rules | 12, byte-identical in all five: **432 words × 5 = 2,160 words, 30% of all mandate text** |
| Table rows per seat | Conductor 12, Builder 11, Optimizer 11, Verifier 9, Evaluator 9 |
| Longest single table cell | Builder NUDGED row (`mandates/builder.md:43`), about 80 words with 4 nested conditions |
| `setup.sh` | 186 lines (170 non-blank); 3 modes (normal, `--dry-run`, `--resume`); 3 embedded Python programs |
| Cachet | `sim.py` 261 lines, `sample_test.py` 84 lines, spec 2,576 words |
| Tests | 1,496 lines and 128 tests, against 978 source lines (**1.53×**). Excluding Cachet: 1,088 test lines against 633 source lines (1.72×) |
| `test_next_action.py` | 86 of its 173 test-body lines (50%) cover stall, STUCK, REPOST and DECISION subtleties |
| `test_mandates.py` | 25 tests; 8 of them lock exact phrases (`tests/test_mandates.py:227-267`) |
| Process | 917 lines of design docs (spec, ADRs, plan, format, research) for about 980 source lines. 40 commits. Task 3 needed 5 review rounds. The mandate word budget went 700 → 1,500 → 1,800 |
| **Live runs** | **0.** Band room-message JSON shape: unverified (`progress.md:38`). `inbox --wait` from an OpenCode seat: unverified. Shell-tool timeout: unverified (`handoff.py:159`) |

## 2. Unit-by-unit classification

The four classes:
- **E (essential):** a hackathon rule, or a failure actually observed, needs it.
- **U (useful):** clear value at low cost.
- **S (speculative):** guards a failure never observed.
- **R (redundant):** duplicates something already present.

### 2.1 `handoff.py`

| Unit | Class | What breaks if it is deleted |
|---|---|---|
| `VERBS`, `_RECORD_RE`, `parse_first_line`, `format_record` (`:14-56`) | E | Typed handoffs. Ata's room 3.2 lost plain-prose handoffs (ADR-005). The mentions line `@[[id]]` is the **only** form the gate-2 checker counts (`starfield-buildathon-2026/harness/check.py:398-401`), so this is gate evidence. |
| Header-injection guard in evidence (`:52-54`) | U | A quoted header could be parsed as a record. `records()` already parses only first lines, so the guard is belt-and-braces. Cheap, keep. |
| `check_sha` existence and ancestry (`:66-73`) | E | The guide: "the implementer posts the full committed revision". |
| `check_sha` dirty-tree refusal (`:74-78`) | S | This one check forced ground rule 3 into being: every seat keeps a posting clone and runs `git pull` before every post (ruling R8, `progress.md:53`). The Verifier and Evaluator fresh-clone the sha anyway (`mandates/verifier.md:47`, `mandates/evaluator.md:47`), so a dirty tree cannot slip through as an ACCEPT. |
| `BandTransport.send` (`:88-92`) | E | Posting. |
| `BandTransport.history` paging and shape-guessing (`:94-116`) | S | The real JSON shape is unknown, so the code guesses three key names and a list fallback. Collapse it to the one real shape after the Task 7 smoke. |
| `post` with confirm loop, no resend (`:127-157`) | U | Review Focus #1 (eventual consistency). Never resending is the right choice. |
| `wait` with inbox, ack and sleep-out (`:169-199`) | U | Liveness. Band has no timers (`docs/research/2026-12-17-agent-liveness-stalls.md:24-28`), and Ata's traces needed operator wake-ups (`progress.md:65`), so this is the one liveness mechanism backed by observed evidence. Still unverified on OpenCode. |
| `records`, `_role_ok`, `_ROLES` (`:209-275`) | U | Stale or forged records. Review Focus #3 and #4. |
| `next_action` core: CLOSE, FIX, WAIT_*, budget SHIP_BEST (`:282-347`) | U, near E | Deterministic stage control. A cheap model doing timestamp arithmetic over room JSON is exactly the "not recognizing termination" failure (MAST, S). |
| `objective` parameter (`:278-281`, CLI `:391`, `:418`) | R | **Dead.** It is never read in the function body, yet the CLI requires `--objective` and the Conductor must supply it on every call (`mandates/conductor.md:30`). Nothing breaks if it goes. |
| `_unanswered_stuck` with REPOST matching and loose DECISION regex (`:245-265`) | S | Exists only because `wait` acks messages without showing their content (review I-1, `progress.md:69`). Then REPOST matching was added, then case-insensitive matching (`progress.md:71`). That is three accretions on one channel. |
| STUCK precedence ordering (`:316-322`) | S | Added after review found STUCK blocking CLOSE (`progress.md:71`). It is a fix to a fix. |
| FIX-state ladder measured from the latest HANDOFF (`:323-335`) | S | Ladder step 2 from the liveness research. A plain "15 min since the last record" nudge (`:355-360`) already covers a silent Builder. |
| WAIT_BUILD optimization-box exception (`:349-353`) | U | Without it, the Builder is nudged into an early reference BUILD, and the later HANDOFF BUILD then counts as a fix round (`fix_rounds = len(shas)-1`, `:293`). Keep it. |
| `_nudged_seat`, `_first_evidence` (`:229-242`) | U | Needed for one-nudge-per-seat. Small. |
| `main` (`:376-443`) | U | Its 68 lines are mostly argparse and the per-verb sha rule. |

**Which parts would an independent engineer delete first?** The dead `--objective` flag. The REPOST machinery. `_unanswered_stuck` together with its precedence rules. The HANDOFF-based stall base. The dirty-tree check. The response-shape guessing.

**What would remain:** `post`, `wait`, and a `next` with about 6 actions. That is roughly 250 lines instead of 447, and it keeps every property the rules and observed failures demand.

**Is `next` justified against "conventions plus the Conductor reading the room"?** Yes, for the core. The Conductor runs on a cheap model and must join verdicts by sha, count fix rounds and measure a 2 h budget. That is deterministic code's job, and it is exactly what MAST lists as the most common failure. Not justified: the escalation bookkeeping bolted onto `next`.

### 2.2 The `BLOCKED` prefixes: a protocol inside a protocol

Of the 7 prefixes, only STUCK is a real "blocked" signal. The others are normal messages that were forced under `BLOCKED` because the global constraints froze the verb list at 9:
- HANDOFF is a normal handoff;
- FIX is a routing order;
- NUDGED and DECISION are Conductor commands;
- MISMATCH is a defect report.

The result is a second, untyped verb system: matched by string prefix (`_first_evidence(...).startswith(...)`), enforced only by mandate text and tests, and invisible to `_role_ok`.

| Prefix | Class | Comment |
|---|---|---|
| HANDOFF | E | The Optimizer's module delivery. Required by the Builder/Optimizer split (ADR-003). |
| FIX | U | The Conductor decides the owner. The failing verdicts already go to the Builder (and to the Optimizer for module failures) directly (`mandates/verifier.md:78-79`, `mandates/evaluator.md:83-84`), so FIX mostly adds an owner decision and a round counter. |
| FIX (more) | R | Forwards evidence the owner already received in the verdict itself. Costs one Conductor row (`mandates/conductor.md:42`) plus a ledger convention. |
| NUDGED | U | The stall ladder's only action. Keep, but shrink the recipient rows. |
| STUCK | U | An outlet for situations the SOP does not cover (MetaGPT, S). Keep the message, drop the bookkeeping in `next`. |
| DECISION | U | The answer to STUCK. Drop the "name the seat first so `next` sees it" constraint (`mandates/conductor.md:87`) once `next` no longer tracks STUCK. |
| MISMATCH | S | Can be folded into the reference `BUILD` the Builder posts anyway (`mandates/builder.md:39`), with the evidence line `Module: <sha> rejected: <contract item>` and the Optimizer mentioned. |
| ` (REPOST)` | S | Exit 3 means `band send` succeeded and only the read-back failed. Asking a cheap model to diff raw room JSON by first line and first evidence line (ground rule 6), then add a modifier that two other rules and `next` must understand, guards against a message lost *after* a successful send. A 15-min NUDGE already recovers from that. |

**Verdict:** a protocol inside a protocol, yes. Four of the 7 prefixes plus the modifier came from review rounds (`progress.md:63-71`), none from an observed run.

### 2.3 Mandates

| Unit | Class | Evidence and what breaks |
|---|---|---|
| Header lines (`:1-4`) | E | Gate 1. |
| Purpose sentence | U | Cheap. |
| Ground rules 1, 2, 4, 5, 7, 8, 9 | E/U | Rule 8 (decide alone) and rule 9 (never read tests) map to guide rules. Rule 4 (no amend) maps to "push the history the seats made". |
| Ground rule 3, posting clone (`:12`) | S | Consequence of the dirty-tree check. 5 clones, plus `git pull` before every post. |
| Ground rule 6, exit codes plus the REPOST procedure (`:15`) | S | The longest rule (about 75 words), carried by all five seats. A cheap model will most likely ignore it or get it wrong. |
| Ground rule 10, last two sentences (`:19`) | S | "A new sha needs new work. Act once on a REPOST." These are review residue. |
| Ground rule 11, STUCK/DECISION (`:20`) | U | Keep it shorter. |
| Ground rule 12, time boxes (`:21`) | U, partly R | The 20-min CONTRACT box is enforced nowhere in code. Seats cannot measure it between wakes anyway. |
| Byte-identical rules in all five (format rule 3) | R | 2,160 words (30%). The Verifier carries the optimization box. The Builder carries "the Conductor never escalates". IFScale (S): instruction-following degrades as simultaneous rules grow. |
| ASSIGN digest check (every seat's row at `:37`; `mandates/conductor.md:55,61`) | R | On a mismatch the seat "works from the joined text and notes it": **the check changes nothing.** It costs the Conductor a file write, `shasum` and line-range slicing, and costs each seat a join plus a hash. Keep `part i/k`; drop the digest. |
| Builder NUDGED row (`mandates/builder.md:43`) | S | 4 nested branches in one cell. A cheap model will take one branch at random. |
| FIX (more) rows (`mandates/conductor.md:42`, `mandates/builder.md:42`, `mandates/optimizer.md:42`) | R | See §2.2. |
| MISMATCH template and rows (`mandates/builder.md:39,82-92`, `mandates/optimizer.md:40`, `mandates/conductor.md:37`) | S | See §2.2. |
| STUCK template repeated 4 times (`mandates/builder.md:94-103` and the same block in the Optimizer, Verifier and Evaluator mandates) | R | About 50 words × 4. It could live once in the ground rules. |
| No-objective mode (`mandates/optimizer.md:58-59`, `mandates/evaluator.md:54-55,108`, Builder module split `:37`) | S for the judged run, U for genericity | Every Exposure stage has an objective, and so does Cachet. Nothing planned exercises this mode except perhaps the toy. Keep it, since it is cheap and serves the Factory "generic" criterion, and label it untested in `FACTORY.md`. |
| Verifier "Checking a build" and Evaluator "Measuring a build" | E | Independent review, the hidden-test rule, and the Exposure score. This is the real value of the kit. |
| Optimizing method (`mandates/optimizer.md:51-56`) | U | ADR-007. Short and generic. |

**Rule-on-rule accretion.** The chain is visible in `progress.md`:

| Step | Review round | What it added |
|---|---|---|
| 1 | Restructure | STUCK and MISMATCH (`:63`) |
| 2 | Restructure review | No wake source, so the Conductor is mentioned on CONTRACT/HANDOFF/MISMATCH plus an inbox wait (`:64`) |
| 3 | Round 1 | FIX-state deadlock, so the `wait` subcommand and the FIX ladder (`:67`) |
| 4 | Round 2 | `wait` acks STUCK unseen, so STUCK goes into `next` (`:69`) |
| 5 | Round 3 | STUCK blocks CLOSE, so precedence; plus REPOST matching (`:71`) |
| 6 | Round 4 | Approved, with the word ceiling raised to 1,800 so that no reviewed rule could be cut (R15) |

Each step was locally correct. The sum is a system tuned against a reviewer's adversarial reading, not against a run.

Ruling R15 ("never cut reviewed rules") is the ratchet that makes accretion one-way, and the evidence in the brief (S: agents add unrequested error handling, 0.67–8.2× reference size) describes exactly this pattern.

### 2.4 `setup.sh`

The essential core is about 15 lines. For each of the five seats: `band agent create`, read the id and handle, render the mandate, and `band agent instructions set`. Then `band team create`, `git init` plus the private folders, and print the checklist. That core satisfies ADR-009 and the Factory "Reusable" criterion.

| Part | Lines | Class |
|---|---|---|
| `--dry-run` (`setup.sh:40-45`, tests at `tests/test_setup.py:69,235`) | about 8 + 20 test | S |
| `--resume` with seats.json rebuild, five-seat count and team "already exists" tolerance (`setup.sh:47-54,82-89,142,166-176`; tests at `:158-246`) | about 40 + 90 test | S. Added in review (I2, `progress.md:76`). The failure it guards: an instructions or team step fails after the agents exist. Fallback: delete the five agents in Band Desktop and rerun, a few minutes once. |
| `report_created` (`:77-80`) | 4 | U, cheap |
| Recursive id/handle `pick` (`:100-117`) | 18 | S. Response-shape guessing again. |
| Seeded initial commit (`:58-67`) | E | CONTRACT needs a sha (R18). |
| Private-dir `chmod 700` | U | |

`setup.sh` could be about 60 lines with its tests at about 80.

### 2.5 Cachet

The kit spends about 760 lines plus a 2,576-word spec on it:
- the simulator, 261 lines;
- a sample test, 84 lines;
- 408 lines of tests, including a second literal reference policy (`tests/test_cachet_sim.py:78`, 35 lines) added for R21.

Its purpose (ADR-008, still **Proposed**) is to give genericity evidence and exercise the Optimizer and Evaluator roles. The guide already supplies an objective-bearing simulator for Exposure (`world_N.py`), and development rooms are explicitly allowed. A rehearsal on Exposure stages 1–2 exercises the same roles on the problem that is actually scored.

**Verdict:** relative to its purpose, Cachet is large. Its tests are larger than its simulator, for a practice fixture that is never judged. The cost is sunk. The real decision is whether to spend one of the four remaining days rehearsing on Cachet rather than on Exposure stages 1–2. Freeze it. Add nothing more.

### 2.6 Tests

- **Behavior tests (keep):**
  - `test_handoff.py`: parse, sha checks, post confirm and no-resend, stale messages.
  - `test_next_action.py` core: close, stale verdicts, fix and budget, role filtering.
  - `test_wait.py`: ack and sleep-out, which is the spin-guard behavior.
  - Mandate structure: headers, sections, verbs only from permitted seats, every record sent has a row at its recipient.
  - Vocabulary: two tests, the gate-4 guard. These are the most valuable tests in the kit.
- **Implementation-detail tests (cut):** the phrase locks in `tests/test_mandates.py:227-267`. They are:
  - `test_shared_rules_present`;
  - `test_clone_repost_and_exit3_rules`;
  - `test_conductor_actions`;
  - `test_conductor_handles_ship_best_none`;
  - `test_verifier_does_not_own_differential_check`;
  - `test_ledger_template_has_stage_started`;
  - `test_optimizer_commits_in_result`;
  - `test_conductor_bounded_wait`.

  They assert exact sentences, so every simplification must edit a test first. They encode review rulings, not behavior.
- **Tests of speculative features:**
  - 9 STUCK/REPOST/DECISION tests and 2 HANDOFF-stall tests in `test_next_action.py`;
  - `test_band_transport_paging` (`tests/test_handoff.py:152`);
  - `test_nested_json_keys_tolerated` and 7 resume/dry-run tests in `tests/test_setup.py`.

  They pass, but they test guesses about Band's behavior that Task 7 has not confirmed.
- **Format-policing tests:** `test_before_you_end_your_turn_has_three_to_five_checks` and `test_nothing_new_row` police the format spec, not factory behavior. They are cheap. Keep or drop as you like.

### 2.7 Ledger (`ledger-template.md`)

| Field | Class | Comment |
|---|---|---|
| Stage started | E | `next --started` reads it. |
| Objective | E | The mode switch for seats. |
| Decisions, including `FIX sent for` | U | |
| Outcome | E | |
| Requirements checklist | R | Duplicates the Verifier's CONTRACT acceptance list. The Conductor may not judge evidence quality, so it cannot tick the items honestly anyway. |
| Current sha | R | The room holds it. |
| Expected next record | R | `next` computes it. |
| Fix rounds used | R | `next` computes it. |

Four of the eight fields are stale copies the Conductor must keep in sync every wake.

### 2.8 Design level: five seats on a sequential build

**Where the parallelism is.** It sits at three points:
- CONTRACT, with four seats in parallel;
- Builder ∥ Optimizer during BUILD;
- Verifier ∥ Evaluator on each sha.

Everything else is a serial chain: ASSIGN → CONTRACT → BUILD → verdicts → FIX → BUILD → CLOSE, repeated per stage, with stages strictly ordered by the guide.

**What the scaling study says (S).** Multi-agent setups degraded every variant by 39–70% on sequential tasks, and coordination overhead grows with interaction depth. The protocol depth here is high: 16 message kinds, a 3-way join (ACCEPT + PASS + the latest BUILD), and a 2-author integration with HANDOFF and a switch. The study also says centralized control contains errors better, and `next` is that centralized controller, which is a point in the design's favor.

**Evidence the factory needs five seats:** none yet from a run. ADR-003 rests on research priors, and the same ADR cites the opposite prior (−0.3% mean, every multi-agent setup lost on SWE-bench Verified). ADR-002 and ADR-003 are decisions Irem has taken. I report them as a risk, not an error.

**Which seat to merge first, if a rehearsal shows the cost**: merge the **Evaluator into the Verifier** (a "Judge"; ADR-003 already lists it as the 4-seat alternative).

| Effect | Why it matters |
|---|---|
| Keeps the scorer separate from the optimizer | The Verifier is not the Optimizer, so ADR-002's core purpose survives |
| Keeps two code authors, Builder and Optimizer | The guide reads distribution from the room: "one seat carrying 90%". Two authors serve Teamwork |
| Deletes PASS/FAIL, the verdict join and the "both verdicts" waits | |
| Deletes the differential-routing special case | |
| Deletes about 1,460 mandate words | |

The cost is a heavier Verifier context, which the stronger model can carry (ADR-010).

The alternative, folding the Optimizer into the Builder, deletes more protocol (HANDOFF, MISMATCH, FIX owner routing, the WAIT_BUILD exception). But it removes the only parallel code work and concentrates code in one seat. That is a worse trade for the rubric.

**Cheaper fallback, and when to use it.** Keep five seats for the first rehearsal. If the first rehearsal stage takes more than the 2 h budget, or stalls on a verdict join, switch to the 4-seat Judge variant. Prepare it now as a branch of the mandates, not as code: `next` only needs the PASS requirement dropped.

## 3. The simplest viable alternative (minimal factory)

```text
Seats (4): Lead (no code, stronger model), Builder, Optimizer, Judge (stronger model).
  The Judge writes the acceptance list from the spec before reading code, keeps held-out
  instances private, and gives one verdict per sha: correctness + objective + latency.
Records (6 verbs): ASSIGN, CONTRACT, BUILD, HANDOFF, VERDICT (ok|fail), CLOSE; plus BLOCKED for STUCK only.
handoff.py: post (format + mentions + sha exists in RESULT + send + confirm, never resend;
  exit 3 = sent, do nothing), wait (unchanged), next (6 actions: WAIT, NUDGE, FIX, CLOSE,
  SHIP_BEST, NEXT_STAGE; one stall rule: 15 min since the last record, one nudge per seat).
Ground rules: 7 shared (own paths only; never amend; never read tests; decide alone;
  end your turn to wait; post only via handoff.py; STUCK once to the Lead).
Ledger: Stage started, Objective, Decisions, Outcome.
setup.sh: create, install, team, init repo, checklist (about 40 lines, no resume or dry-run).
Anytime rule unchanged: reference ships first; an optimized module replaces it only on an ok VERDICT.
```

This still meets every gate:
- gate 1: 4 seats with headers;
- gate 2: `@[[id]]` mentions in both directions;
- gate 3: RUN.md and the Dockerfile, a Builder duty;
- gate 4: the vocabulary tests are kept.

It also meets the rubric: an independent hidden scorer, distributed code, review that changes work, and no human input.

**Fraction of the current kit it keeps:**

| Part | Kept |
|---|---|
| `handoff.py` | about 55% |
| Mandates | about 45% of the words |
| `setup.sh` | about 25% |
| Non-Cachet tests | about 50% |
| Overall, excluding Cachet | about **45%** |

## 4. Prioritized cut list

Ordered by saving × low risk. Line counts are estimates and include tests.

### Cut now (safe: no ADR or design decision touched)

| # | What | Where | Risk of cutting | Lines or words saved | Rec. |
|---|---|---|---|---|---|
| 1 | Phrase-lock tests | `tests/test_mandates.py:227-267` | None to behavior. They exist to freeze review wording, and they block every other cut | about 45 lines | CUT |
| 2 | REPOST procedure: exit 3 becomes "sent; do not resend; a lost record is caught by the NUDGE" | Rule 6 second half (`mandates/*.md:15`), rule 10 last sentence (`:19`), `handoff.py:256-259`, 2 tests | Low. Guards a send-succeeded-but-lost message, never observed; the 15-min NUDGE recovers it | about 450 words, 20 lines | CUT |
| 3 | ASSIGN digest; keep `part i/k` | Every seat's row at `:37`, `mandates/conductor.md:55,61` | None. A mismatch changes no behavior today | about 300 words | CUT |
| 4 | Dead `--objective` flag in `next` | `handoff.py:278-281,391,418`, `mandates/conductor.md:30`, `tests/test_next_action.py:38` | None. The parameter is never read | about 8 lines, one error mode | CUT |
| 5 | `setup.sh` `--resume`, `--dry-run`, team "exists" tolerance | `setup.sh:3-5,15-29,40-54,82-89,142,166-176`, `tests/test_setup.py:69,158-246` | Low. After a partial failure, delete the agents in Band Desktop and rerun | about 60 src + 110 test lines | CUT |
| 6 | FIX (more) | `mandates/conductor.md:42`, `mandates/builder.md:42`, `mandates/optimizer.md:42`, ledger convention | Low. The owner already received every verdict directly | about 120 words | CUT |
| 7 | Builder NUDGED row: rewrite as "post the awaited record now; if a FIX is pending, commit what you have (switch on reference if the module failed), run the checks, post BUILD" | `mandates/builder.md:43` | Low. Same behavior, one branch fewer | about 40 words | SIMPLIFY |
| 8 | Response-shape guessing, done after the Task 7 smoke confirms the real JSON | `handoff.py:94-116`, `setup.sh:100-117`, `tests/test_handoff.py:152`, `tests/test_setup.py:138` | None once the shape is known. Before that, it is harmless | about 50 lines | SIMPLIFY (after T7) |
| 9 | STUCK template written once in the ground rules, not 4 times | the Builder, Optimizer, Verifier and Evaluator mandates | None | about 150 words | SIMPLIFY |

### Decide with Irem (touches a ruling, an ADR or the plan's constraints)

| # | What | Where | Risk of cutting | Saved | Rec. |
|---|---|---|---|---|---|
| 10 | `wait` prints the first lines of what it acked. The Conductor handles STUCK from its table, and `_unanswered_stuck` and its precedence leave `next` | `handoff.py:245-265,316-322`, about 9 tests | Medium. It reverses rulings R14 and R15. A missed STUCK means the seat is NUDGED and re-posts it | about 75 lines | SIMPLIFY |
| 11 | Drop the dirty-tree check; check the sha against `<RESULT>` with `git -C`. Ground rule 3 and the posting clones go | `handoff.py:74-78`, `mandates/*.md:12`, `mandates/conductor.md:31` | Low to medium. A BUILD posted from a dirty tree is caught by the Verifier's fresh clone. It touches Review Focus #2 and ruling R8. Confirm the inbox-by-directory behavior in Task 7 | about 250 words, 5 lines, 5 clones | SIMPLIFY |
| 12 | Fold MISMATCH into the reference BUILD evidence plus a mention of the Optimizer | `mandates/builder.md:39,82-92`, `mandates/optimizer.md:40`, `mandates/conductor.md:37` | Low. Changes the record set in `spec-protocol.md` | about 150 words | SIMPLIFY |
| 13 | Ledger: keep Stage started, Objective, Decisions, Outcome | `ledger-template.md:10-23`, `mandates/conductor.md:51` | Low. ADR-005 lists the other fields | about 12 lines, less Conductor work per wake | SIMPLIFY |
| 14 | Ground rules no longer byte-identical: shared core of 7, the rest moved to the seats that need them | Format spec rule 3, `mandates/*.md:9-21` | Low. Changes the format spec. Fewer simultaneous rules for cheap seats (IFScale, S) | about 800 words in total | SIMPLIFY |
| 15 | HANDOFF-measured FIX stall: use the single stall rule | `handoff.py:323-335`, 2 tests | Low. The plain 15-min rule still nudges the Builder | about 25 lines | SIMPLIFY |
| 16 | Cachet: freeze it; rehearse on Exposure stages 1–2 first; run Cachet only if time is left | ADR-008 (Proposed) | None to the kit. Loses a genericity data point for `FACTORY.md` | rehearsal hours | DECIDE |
| 17 | 4-seat Judge fallback (merge the Evaluator into the Verifier), prepared but not enabled | ADR-002, ADR-003 | Reverses a taken decision. Trigger it only on rehearsal evidence | about 1,460 words, PASS/FAIL protocol | KEEP for now, prepare the fallback |
| 18 | No-objective mode | Optimizer and Evaluator mandates | Untested on any planned run | about 150 words | KEEP and label untested |

**Combined effect of 1–15:**
- `handoff.py` goes from about 447 to about 320 lines;
- mandates go from about 7,150 to about 4,900 words;
- `setup.sh` goes from 186 to about 110 lines;
- tests go from about 1,090 to about 780 lines (Cachet excluded).

## 5. What is not over-engineered (credit)

- **ADR-001 shelving the lab.** A real simplicity decision, taken on a measured value estimate.
- **ADR-005 "deliberately smaller than `advance.py`".** No VM launcher, no watch process, no hook. Standard library only. No external watchdog in the judged run (`docs/research/2026-12-17-agent-liveness-stalls.md:25`), which is also the rule-safe choice.
- **The typed first line plus `@[[id]]` mentions.** Small, and they produce gate-2 evidence in the exact form the checker reads.
- **`post` never resends.** It avoids the duplicate-record family of bugs at no cost.
- **Reference-first delivery with a switch constant (ADR-006).** The cheapest possible insurance against a zeroed quarter.
- **The Verifier writes its acceptance list from the spec before reading code (ADR-004).** It targets the guide's most expensive rule, code written to the tests, directly.
- **The vocabulary tests.** The cheapest guard against a disqualifying gate-4 failure.
- **`wait`.** 31 lines, and the one liveness mechanism with observed evidence behind it (Ata's operator wake-ups).

## 6. The biggest risk is not complexity

Nothing here has run in a room. `next` and the post confirmation depend on room-message keys (`sender_id`, `inserted_at`, `content`) that are unverified (`progress.md:38`). `wait` depends on `inbox --wait` and ack behavior from an OpenCode seat, also unverified.

Recommendation:
1. Apply cut-now items 1–7 before Task 7. They shrink what Task 7 must verify.
2. Run the Band smoke and one live stage.
3. Let observed failures, not review rounds, decide which of items 10–15 and 17 to take.

Freeze rule-adding until there is a live trace. From now on, a new rule needs a room log line as its evidence.
