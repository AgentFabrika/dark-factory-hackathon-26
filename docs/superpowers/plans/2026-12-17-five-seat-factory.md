# Five-Seat Factory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the five-seat factory kit: generic mandates, a small handoff and ledger CLI, scripted Band setup, a synthetic problem with an embedded objective, a metrics reader and `FACTORY.md`. Then rehearse it.

**Architecture:**
- Everything lives in a new top-level folder, `factory5/`, on branch `irem`. Ata's `factory/` folder is not touched.
- Seats talk through Band room messages whose first line is a typed record. `factory5/handoff.py` formats, validates, posts and confirms those records, and computes the Conductor's next action.
- Setup is a shell script over the Band CLI, driven by `seats.json`.
- Problem B is a self-contained two-stage spec plus a simulator, used only for development rehearsals.

**Tech Stack:**
- Python 3.12 standard library only, tested with `unittest`. No third-party test dependency, because seats run these tools too.
- POSIX `sh` for setup.
- Band CLI 0.6.3. OpenCode 2.5.1 with the OpenCode Go provider.

**Spec:** `docs/superpowers/specs/2026-12-17-five-seat-factory-design.md`. Decisions: `docs/adr/2026-12-17-five-seat-factory-adrs.md`.

## Global Constraints

- Mandates are generic. No mandate line may contain:
  - any term from `starfield-buildathon-2026/challenges/exposure/vocabulary.json` (identifier-shaped tokens, endpoint paths, test ids);
  - the words `exposure`, `advisory`, `deployment`, `patch`, `quarter`, `upgrade`, `release`, `scan` (case-insensitive).
- Every mandate starts with exactly these header lines, in this order: `Harness: OpenCode`, `Model: <id>`, `Provider: OpenCode Go`, `Effort: <level>`.
- Seat models:

  | Seat | Model |
  |---|---|
  | Conductor | `opencode-go/deepseek-v4-pro` |
  | Verifier | `opencode-go/deepseek-v4-pro` |
  | Builder | `opencode-go/deepseek-v4.1-flash` |
  | Optimizer | `opencode-go/deepseek-v4.1-flash` |
  | Evaluator | `opencode-go/deepseek-v4.1-flash` |

- Record verbs, exactly: `ASSIGN`, `CONTRACT`, `BUILD`, `ACCEPT`, `REJECT`, `PASS`, `FAIL`, `CLOSE`, `BLOCKED`.
- Record first line, exactly: `<VERB> stage=<N> sha=<40 lowercase hex>`. For `ASSIGN` use `sha=none`; for `BLOCKED` use the last known sha or `none`.
- Mentions in a record body use Band's tag form, `@[[<agent-uuid>]]`, one per addressed seat, on the second line.
- Time boxes: CONTRACT 20 min, optimization 45 min, stall nudge 15 min, stage budget 2 h, fix rounds ≤ 2 per stage (shared across REJECT and FAIL).
- Private seat material lives under `<WORKSPACE>/band-work/private/<seat>/`. The result repository is `<WORKSPACE>/band-work/result`. `<WORKSPACE>` is `/Users/iremoztimur/Projects/dark-factory-hackathon-2026` for rehearsals on this machine.
- No tool in `factory5/` contacts anything except the local Band CLI and git.
- Commits on `irem` end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. The Sonnet implementer uses the same trailer with its own model name.

## Review Focus

1. **Band send succeeds but the message never shows in a room read** (eventual consistency). `handoff.py post` must retry the read up to 5 times, 3 s apart, before reporting `UNCONFIRMED`, and must never resend automatically. Test it in Task 1.
2. **A seat posts a record for a sha that is not committed, or from a dirty tree.** `post` must refuse with exit code 2 and a one-line reason. Test it in Task 1.
3. **An old record arrives after a newer BUILD** (a stale ACCEPT or PASS for a previous sha). `next_action` must only count verdicts whose sha equals the latest BUILD sha. Test it in Task 2.
4. **A record body contains a fake first-line header** (a seat quoting another record). Only the first line is parsed, and only from seats in `seats.json` (matched by agent id). Test it in Task 2.
5. **A mandate edit reintroduces track vocabulary.** `test_mandates.py` must fail the build. It runs in Task 3, and again before any rehearsal from the runbook in Task 6.

---

### Task 1: Record format and posting (`handoff.py` core)

**Files:**
- Create: `factory5/handoff.py`
- Test: `factory5/tests/test_handoff.py`

**Interfaces:**
- Produces:
  - `VERBS: tuple[str, ...]`
  - `@dataclass(frozen=True) class Record: verb: str; stage: int; sha: str | None; body: str; sender_id: str; at: str`
  - `parse_first_line(line: str) -> tuple[str, int, str | None] | None`: returns `None` when the line is not a record.
  - `format_record(verb: str, stage: int, sha: str | None, mention_ids: list[str], evidence: str) -> str`
  - `check_sha(repo: Path, sha: str) -> str`: returns the full 40-hex sha. Raises `HandoffError` if the sha is unknown, ambiguous or not an ancestor of HEAD, or if the tree is dirty.
  - `class Transport` (protocol) with `send(room: str, body_file: Path) -> None` and `history(room: str) -> list[dict]`
  - `class BandTransport(Transport)`: shells out to `band send <room> --body-file <f>` and pages `band room messages <room> --type text --json [--cursor C]` until `has_more` is false. Messages are dicts with `sender_id`, `content`, `inserted_at`.
  - `post(transport, room, verb, stage, sha, mention_ids, evidence, *, tries=5, wait=3.0) -> str`: returns `"RECORDED"` or `"UNCONFIRMED"`.
  - CLI: `python3 factory5/handoff.py post --room R --verb V --stage N [--sha S] --to SEAT[,SEAT] < evidence.txt`. Seat names map to agent ids through `factory5/seats.json` (Task 4 writes the real file; tests use a fixture).
  - Exit codes: 0 recorded, 2 refused, 3 unconfirmed.

- [ ] **Step 1: Write the failing tests**

  Use `unittest`, with temporary git repos via `subprocess` and a `FakeTransport` that stores sent bodies and returns them from `history`. The fake can be told to hide them for k reads.

  - `test_parse_valid`: `parse_first_line("BUILD stage=2 sha=" + "a"*40) == ("BUILD", 2, "a"*40)`
  - `test_parse_assign_none`: `parse_first_line("ASSIGN stage=1 sha=none") == ("ASSIGN", 1, None)`
  - `test_parse_rejects`: `None` for `"build stage=2 sha=…"`, `"BUILD stage=x sha=…"`, `"BUILD stage=2 sha=abc"`, `"PASSED stage=1 sha=none"`, and for a leading space.
  - `test_format_layout`: the first line is the record, the second line is `"@[[id1]] @[[id2]]"`, and the evidence follows after a blank line.
  - `test_check_sha_full_and_prefix`: a 7-char prefix of the committed HEAD returns the full sha.
  - `test_check_sha_dirty_tree`: an untracked file in the stage folder raises `HandoffError("dirty tree")`.
  - `test_check_sha_not_ancestor`: a sha on another branch raises.
  - `test_post_recorded`: the fake shows the message → `"RECORDED"`, with exactly one send.
  - `test_post_unconfirmed_no_resend`: the fake hides for 10 reads, tries=3 and wait=0 → `"UNCONFIRMED"`, with exactly one send.
  - `test_evidence_must_not_contain_record_line`: evidence whose own line starts with a verb header raises `HandoffError`.

- [ ] **Step 2: Run them to verify they fail**

  Run: `cd factory5 && python3 -m unittest tests.test_handoff -v`
  Expected: errors on `ModuleNotFoundError: handoff`.

- [ ] **Step 3: Implement the interfaces above in `factory5/handoff.py`**

  - Regex: `^(ASSIGN|CONTRACT|BUILD|ACCEPT|REJECT|PASS|FAIL|CLOSE|BLOCKED) stage=([1-9][0-9]?) sha=([0-9a-f]{40}|none)$`
  - "Dirty" means `git status --porcelain` is non-empty.
  - Write the body to a `tempfile` in the system temp dir, with mode 0600 and one link, as `band send` requires.
  - Confirmation matches a message whose `content` starts with the exact first line and whose `inserted_at` is not earlier than the send time minus 5 s.

- [ ] **Step 4: Run the tests to verify they pass**

  Run: `cd factory5 && python3 -m unittest tests.test_handoff -v`
  Expected: all pass.

- [ ] **Step 5: Commit**

  `git add factory5/handoff.py factory5/tests/test_handoff.py && git commit -m "Add typed handoff records with sha checks and confirmed delivery"`

### Task 2: Conductor state machine (`next_action`) and the ledger

**Files:**
- Modify: `factory5/handoff.py` (add the functions below and a `next` CLI subcommand)
- Create: `factory5/ledger-template.md`
- Test: `factory5/tests/test_next_action.py`

**Interfaces:**
- Consumes: `parse_first_line` and `Record` from Task 1; `seats.json` mapping `{"seats": {"Conductor": {"id": …}, …}}`.
- Produces:
  - `records(messages: list[dict], seat_ids: dict[str, str]) -> list[Record]`: keeps only parsed messages from known seat ids, in `inserted_at` order.
  - `next_action(records: list[Record], stage: int, objective: bool, now: datetime, started: datetime) -> tuple[str, str]`: returns `(action, reason)`.

    Actions, exactly: `WAIT_CONTRACTS`, `WAIT_BUILD`, `WAIT_VERDICTS`, `NUDGE:<Seat>`, `CLOSE:<sha>`, `FIX:<sha>`, `SHIP_BEST:<sha>`, `NEXT_STAGE`.
  - CLI: `python3 factory5/handoff.py next --room R --stage N --objective yes|no --started ISO8601` prints `ACTION reason`. (`--objective` removed in #13)

**Rules `next_action` implements** (from spec §4, §10.3, §10.7):

- **Contracts.** After ASSIGN, the expected CONTRACT records are Builder, Optimizer and Verifier, plus Evaluator when `objective`. When `objective` is false, the Evaluator still posts CONTRACT as a constraint verifier, so the Evaluator is always expected.
- **Build.** While no BUILD exists after the contracts, the action is `WAIT_BUILD`.
- **Verdicts.** Only verdicts whose sha equals the latest BUILD sha count.
  - Required for close: `ACCEPT` from the Verifier and `PASS` from the Evaluator.
  - If either is `REJECT` or `FAIL` and fewer than 2 fix rounds are used, the action is `FIX:<sha>`.
  - Fix rounds = the number of distinct BUILD shas after the first.
- **Stall.**
  - If the expected record from a seat is missing more than 15 min after the last record, the action is `NUDGE:<Seat>`, at most once per seat per expected record.
  - If `now - started > 2 h`, or the fix rounds are exhausted, the action is `SHIP_BEST:<sha>`: the latest sha with an `ACCEPT`.
  - If no sha has an ACCEPT, the action is `SHIP_BEST:none`. The Conductor records BLOCKED.
- **Close.** A `CLOSE` record for this stage makes the action `NEXT_STAGE`.

- [ ] **Step 1: Write the failing tests**

  Build Record lists directly.

  - `test_wait_contracts_until_all`: Builder, Optimizer and Verifier have posted → `WAIT_CONTRACTS`. After the Evaluator also posts → `WAIT_BUILD`.
  - `test_close_requires_same_sha`: BUILD a, ACCEPT a, PASS b → `WAIT_VERDICTS`. Add PASS a → `CLOSE:a…`.
  - `test_stale_verdict_ignored`: BUILD a, ACCEPT a, PASS a, BUILD b → `WAIT_VERDICTS`.
  - `test_fix_then_budget`: BUILD a, REJECT a → `FIX:a`. BUILD b, FAIL b → `FIX:b`. BUILD c, REJECT c → `SHIP_BEST:` the latest accepted sha, or `none`.
  - `test_nudge_once`: the last record is 16 min old and the Evaluator is missing → `NUDGE:Evaluator`. After a record with body `NUDGED Evaluator` from the Conductor → `WAIT_CONTRACTS`.

    Nudges are recorded as `BLOCKED` records whose evidence starts with `NUDGED <Seat>`. They do not change the stage state.
  - `test_stage_budget`: started 2 h 1 min ago with BUILD a and ACCEPT a → `SHIP_BEST:a`.
  - `test_unknown_sender_ignored`: a valid header from a non-seat id has no effect.
  - `test_quoted_header_ignored`: a header in a body's third line has no effect.

- [ ] **Step 2: Run them to verify they fail**

  Run: `cd factory5 && python3 -m unittest tests.test_next_action -v`
  Expected: `AttributeError: next_action`.

- [ ] **Step 3: Implement `records` and `next_action`, and add the `next` subcommand**

  Write `factory5/ledger-template.md` with these sections:
  - `Stage`
  - `Objective: yes|no`
  - `Requirements` (checklist rows `- [ ] R<k>: <requirement> — owner — evidence`)
  - `Decisions` (`- <decision> — reason`)
  - `Current sha`
  - `Expected next record`
  - `Fix rounds used`

- [ ] **Step 4: Run the tests to verify they pass**

  Run: `cd factory5 && python3 -m unittest -v`
  Expected: all Task 1 and Task 2 tests pass.

- [ ] **Step 5: Commit**

  `git add factory5 && git commit -m "Add conductor next-action rules and the stage ledger template"`

### Task 3: Five generic mandates plus the mandate test

**Files:**
- Create: `factory5/mandates/conductor.md`, `builder.md`, `optimizer.md`, `verifier.md`, `evaluator.md`
- Test: `factory5/tests/test_mandates.py`

**Interfaces:**
- Consumes: the CLI commands from Tasks 1 and 2, exactly as written there; the time boxes and verbs from Global Constraints.
- Produces: mandate files named after the seats, as gate 1 requires (`conductor.md` for seat "Conductor").

**Content each mandate must carry** (design §3–§6, §10). Follow `docs/superpowers/specs/2026-12-17-mandate-format.md` (sections; 1,800-word bloat alarm). Short imperative sentences, because the seat model is cheap.

- **All mandates share:**
  - the header block;
  - "read the ledger first on wake";
  - "post records only through `python3 <KIT>/handoff.py post`";
  - "wait by ending your turn";
  - "never ask the human anything and never wait for a human";
  - "never amend or force-push another seat's commit";
  - "write only your own paths";
  - "never read, copy or branch on test sources, fixtures, example values, seeds or instance ids";
  - "escalate a real blocker once to the Conductor with evidence".

  `<KIT>` is the absolute kit path given in the dispatch, never hard-coded.
- **Conductor:**
  - Sends the complete task and current spec to all four peers in numbered parts, each with the same SHA-256 digest (digest removed in #13). States `Objective: yes|no` in ASSIGN.
  - Runs `handoff.py next` on each wake and acts on its output. Writes only the ledger.
  - Applies the anytime rule. Opens the next spec only after CLOSE. Copies the folder forward (removing any `.git`).
  - Never judges evidence quality itself.
- **Builder:**
  - Is the sole writer of the stage folder except the policy module and its interface tests.
  - Agrees the interface with the Optimizer in CONTRACT.
  - The first integrated commit ships the reference behavior described in the spec, behind a configuration switch.
  - Posts BUILD with the full sha, the run instructions and the tests run.
  - On FIX, adds a new commit and switches back to the reference policy when only the objective gate failed.
- **Optimizer:**
  - Owns the policy module. Uses only instances it generates itself, across the spec's stated variation.
  - Changes one consequential assumption at a time. Cascades cheap checks before full runs. Keeps the simpler candidate on a tie.
  - Stops at 45 min. Hands its module commit to the Builder in plain text with the interface contract.
  - Never reads `band-work/private/evaluator` or `band-work/private/verifier`.
  - **No-objective mode:** a second module author for the module agreed in CONTRACT, plus performance work.
- **Verifier:**
  - Writes the acceptance list from the spec alone, before reading code, and posts it in CONTRACT. Keeps its checks under `band-work/private/verifier`.
  - On BUILD, tests a fresh clone of the exact sha. Runs the published checks in isolated mode with a new output directory.
  - Diffs for literals copied from tests and for branching on examples. Renders UI states at narrow width when the spec has a UI.
  - Posts ACCEPT, or REJECT with the smallest reproducible failure.
- **Evaluator:**
  - Writes the decision model in CONTRACT. Implements the reference policy independently under `band-work/private/evaluator`. Draws held-out instance ids that it never posts.
  - On BUILD, runs the paired objective per variant, the consistency audit, and latency at maximum spec volume on constrained resources.
  - Posts PASS or FAIL with numbers. When its own reference and the service's reference disagree on the same instances, that is a FAIL routed to both authors.
  - **No-objective mode:** a constraint verifier for load, latency, restart and resource limits.

- [ ] **Step 1: Write the failing test `factory5/tests/test_mandates.py`**

  - `test_five_files`: exactly the five filenames above exist.
  - `test_headers`: lines 1–4 match `^Harness: OpenCode$`, `^Model: opencode-go/(deepseek-v4-pro|deepseek-v4\.1-flash)$`, `^Provider: OpenCode Go$` and `^Effort: (high|medium|max)$`. Conductor and Verifier name `deepseek-v4-pro`; the rest name `deepseek-v4.1-flash`.
  - `test_no_track_vocabulary`: import `harness.vocabulary` from the kickoff checkout (path via env `KICKOFF`, default `../starfield-buildathon-2026` relative to the repo root). For every line, no `terms_in(line)` term is in `for_track("exposure")`.
  - `test_no_track_words`: none of the eight banned words from Global Constraints appear (word-boundary, case-insensitive).
  - `test_shared_rules_present`: each file contains the phrases `handoff.py post`, `ledger`, `never ask the human`, and `end your turn`. (removed in #13)

- [ ] **Step 2: Run it to verify it fails**

  Run: `cd factory5 && python3 -m unittest tests.test_mandates -v`
  Expected: FAIL in `test_five_files`.

- [ ] **Step 3: Write the five mandates to the content above**

- [ ] **Step 4: Run the tests to verify they pass**

  Run: `cd factory5 && python3 -m unittest -v`
  Expected: all pass.

- [ ] **Step 5: Commit**

  `git add factory5/mandates factory5/tests/test_mandates.py && git commit -m "Add five generic seat mandates with vocabulary and header tests"`

### Task 4: Scripted setup over the Band CLI

**Files:**
- Create: `factory5/seats.example.json`, `factory5/setup.sh`
- Test: `factory5/tests/test_setup.py` (runs `setup.sh` with a fake `band` executable first on `PATH` that logs its argv to a file)

**Interfaces:**
- Produces:
  - `seats.json`, written by `setup.sh`, with the shape `{"room": null, "seats": {"<Seat>": {"handle": "<owner/handle>", "id": "<uuid>", "model": "<id>", "effort": "<lvl>"}}}`.
  - `setup.sh <WORKSPACE> [--dry-run]`. (removed in #13)

- [ ] **Step 1: Write the failing tests**

  - `test_dry_run_prints_five_creates`: `--dry-run` prints exactly 5 `band agent create` lines. Each has `--transport opencode`, `--runtime-model <model from seats.example.json>`, `--name <Seat>` and `--cwd <WORKSPACE>/band-work/result`. (removed in #13)
  - `test_installs_instructions`: with the fake `band` returning JSON `{"id":"<uuid>","handle":"x/y"}` for create, the log shows one `band agent instructions set` per seat, pointing at `factory5/mandates/<seat>.md`, then one `band team create "Five-seat factory"` with 5 `--agent` flags.
  - `test_refuses_existing_seats_json`: if `seats.json` exists, it exits 1 without calling `band`.

- [ ] **Step 2: Run them to verify they fail**

  Run: `cd factory5 && python3 -m unittest tests.test_setup -v`
  Expected: FAIL (no setup.sh).

- [ ] **Step 3: Implement `setup.sh`**

  - Read models from `seats.example.json`.
  - Create `band-work/private/{conductor,builder,optimizer,verifier,evaluator}` with mode 0700.
  - Before writing the instructions step, check the real flags with `band agent instructions set --help`. Use the copied (not live-linked) mode, so a mandate edit mid-run cannot change a running seat.
  - Pass `--runtime-effort` from the seats file.
  - Record the create output into `seats.json`.
  - Never send messages or create rooms.

- [ ] **Step 4: Run the tests to verify they pass**

  Run: `cd factory5 && python3 -m unittest -v`
  Expected: all pass.

- [ ] **Step 5: Commit**

  `git add factory5/setup.sh factory5/seats.example.json factory5/tests/test_setup.py && git commit -m "Add scripted five-seat setup over the Band CLI"`

### Task 5: Problem B, a two-stage spec with an embedded objective

**Files:**
- Create:
  - `factory5/problems/cachet/spec/stage-1.md`
  - `factory5/problems/cachet/spec/stage-2.md`
  - `factory5/problems/cachet/sim.py`
  - `factory5/problems/cachet/sample_test.py`
- Test: `factory5/tests/test_cachet_sim.py`

**Problem (fixed here so the spec author does not choose):**

- **Stage 1:** "Cachet", an HTTP service in front of a slow origin. It is told about object `size` and `fetch_cost`. Each period (a "tick") it receives a batch of requests and must answer `POST /admit {tick, capacity}` with the set of object ids to keep cached for the next tick, total size ≤ capacity.

  The objective is the total cost of misses over an episode: the sum of `fetch_cost` for requested objects not cached. The spec's reference policy keeps the most-requested objects of the previous tick by count, ties broken by lower id.

  Contract endpoints:
  - `POST /_test/reset`
  - `GET /health`
  - `POST /objects` (register: id, size, fetch_cost)
  - `POST /requests {tick, ids}`
  - `POST /admit {tick, capacity}` → `{tick, keep:[ids]}`, with one admit per tick and `409 already_admitted`
  - `GET /stats` → `{tick, objects, requests, last_cost}`

  Data survives a restart. The 1 s request limit and the 2 vCPU / 1 GiB limits are stated.
- **Stage 2:** adds object `expires_tick` (an expired object can't be kept, and requests for it cost 0) and per-object `pinned` (must always be kept). It also adds a dashboard at `GET /` showing capacity used, the top missed objects and an empty state.
- **The simulator** `sim.py` exposes:
  - `make_episode(seed: int, *, objects=500, ticks=200, profile="steady"|"bursty"|"drift") -> dict`
  - `class Http(base_url)`
  - `class Episode(episode, service).play() -> Result(cost:int, ticks:int)`
  - `audit(played) -> None`, which raises `SimError`.

  It enforces the capacity, pinned and expiry rules and the 1 s limit, and computes the cost. It is deterministic per seed. Popularity follows Zipf with profile-specific drift and bursts.
- `sample_test.py` holds 4 contract checks, one per surface, mirroring the organizer's sample style.

- [ ] **Step 1: Write the failing tests** (in-process: a tiny `FakeService` class implementing the reference policy, passed instead of `Http`)

  - `test_deterministic`: two plays of `make_episode(7)` give equal cost.
  - `test_capacity_enforced`: a service keeping objects whose total size exceeds capacity → `SimError` naming the tick.
  - `test_reference_cost_positive_and_beatable`: on seed 7, reference cost > 0, and a "keep by count × fetch_cost" variant costs less on at least 2 of the 3 profiles. This proves the objective has headroom.
  - `test_profiles_differ`: the three profiles give different request multisets for the same seed.

- [ ] **Step 2: Run them to verify they fail**

  Run: `cd factory5 && python3 -m unittest tests.test_cachet_sim -v`
  Expected: errors (no sim).

- [ ] **Step 3: Write `sim.py`, both spec files and `sample_test.py`**

  The specs use the same section style as the organizer's specs: scope, delivery and limits, contract, objective, reference policy. They mention `sim.py` as the stage's evaluation material.

- [ ] **Step 4: Run the tests to verify they pass**

  Run: `cd factory5 && python3 -m unittest -v`
  Expected: all pass.

- [ ] **Step 5: Commit**

  `git add factory5/problems factory5/tests/test_cachet_sim.py && git commit -m "Add Cachet, a two-stage practice problem with an embedded objective"`

### Task 6: Dispatch template, metrics reader, runbook and `FACTORY.md`

**Files:**
- Create: `factory5/TASK.md`, `factory5/metrics.py`, `factory5/RUNBOOK.md`, `factory5/FACTORY.md`
- Test: `factory5/tests/test_metrics.py`

**Interfaces:**
- Consumes: `records` from Task 2; `seats.json` from Task 4.
- Produces:
  - `metrics(messages: list[dict], seat_ids: dict[str,str], owner_ids: set[str]) -> dict` with these keys:
    - `stages_closed: list[int]`
    - `stage_minutes: dict[int, float]` (ASSIGN to CLOSE)
    - `human_messages_after_dispatch: int`
    - `rejections_changed_work: int` (a REJECT or FAIL followed by a different-sha BUILD)
    - `records_per_seat: dict[str,int]`
    - `nudges: int`
  - CLI: `python3 factory5/metrics.py --room R` prints JSON.

- [ ] **Step 1: Write the failing tests**

  - `test_counts_human_after_first`: the first owner message is the dispatch and is not counted; a second owner message counts as 1.
  - `test_rejection_changed_work`: BUILD a, REJECT a, BUILD b → 1.
  - `test_stage_minutes`: ASSIGN at 10:00 and CLOSE at 11:30 → 90.0.

- [ ] **Step 2: Run them to verify they fail**

  Run: `cd factory5 && python3 -m unittest tests.test_metrics -v`
  Expected: errors.

- [ ] **Step 3: Implement `metrics.py`, then write the three documents**

  - **`TASK.md`:** the single dispatch.
    - Placeholders: `{WORKSPACE}`, `{KIT}`, `{SPEC_DIR}`, `{RESULT}`, `{STAGES}`.
    - It says: build each stage from its own spec in order; read a spec only when its stage opens; keep earlier folders unchanged; one Dockerfile and RUN.md per stage; the evaluation material for stage N is in `{SPEC_DIR}/../` as named by the spec; no human input after this message.
    - No design choices.
  - **`RUNBOOK.md`:** the rehearsal sequence.
    1. Run the unit tests and `test_mandates`.
    2. `setup.sh`.
    3. Create a room in Band Desktop, run `band team add --room <id> "Five-seat factory"`, and write the room id into `seats.json`.
    4. Init a fresh result repo.
    5. Send `TASK.md` filled in for Cachet with `{STAGES}`=1–2.
    6. Hands off.
    7. Read `metrics.py`.
    8. Run `harness run` on the result in isolated mode where applicable.
    9. Repeat for Exposure stages 1–2 with a new room and a new result repo.

    It records what to observe:
    - Do seats wake when tagged?
    - Does `band send` from a seat's runtime carry that seat's identity?
    - Is the question tool unavailable?
  - **`FACTORY.md`:**
    - seats and models;
    - the four-layer rationale with the citations [A1], [A8], [A9], [A13], [A15], [B13];
    - the stage protocol diagram;
    - records and ledger;
    - setup steps;
    - the integrity rules and their limits (instruction-level isolation);
    - measured cost and time, as placeholders filled from rehearsals;
    - "what failed and what we changed" (empty, to be filled);
    - a pointer to the ADRs and to `docs/research/references.md`.

- [ ] **Step 4: Run the full suite**

  Run: `cd factory5 && python3 -m unittest -v`
  Expected: all pass.

- [ ] **Step 5: Commit**

  `git add factory5 && git commit -m "Add dispatch template, metrics reader, runbook and factory guide draft"`

### Task 7: Live smoke test on this machine (operator task, not a subagent)

- [ ] **Step 1:** Run `factory5/setup.sh /Users/iremoztimur/Projects/dark-factory-hackathon-2026` for real (`--dry-run` removed in #13). Expected: `seats.json` with 5 ids, and the team visible in `band team list`.
- [ ] **Step 2:** In a scratch room with the team added, have the Builder seat run `handoff.py post --verb BLOCKED --stage 1 --to Conductor` with the evidence `smoke`. Expected: `RECORDED`, and the Conductor wakes.
- [ ] **Step 3:** Fix any CLI-flag mismatch found, with tests, and commit.
- [ ] **Step 4:** Start the Cachet rehearsal per `RUNBOOK.md`.
