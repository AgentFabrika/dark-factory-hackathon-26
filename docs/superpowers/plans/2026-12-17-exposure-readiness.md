# Exposure Readiness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Put the approved decisions ADR-011 to ADR-026, ADR-028 and ADR-029 into the five-seat kit, so it can rehearse the judged track.

**Architecture:** Rules that a seat broke in the live run move into `next_action` in `factory5/handoff.py`. The seat launcher supplies the Git identity and the browser path. Everything else is short, generic mandate text, checked by the existing mandate tests.

**Tech Stack:** Python 3.12 standard library, `unittest`, POSIX `sh`, Markdown.

**Spec:** `docs/adr/2026-12-17-five-seat-factory-adrs.md`, ADR-011 to ADR-032.

## Global Constraints

- Run tests from `factory5/` with `/usr/local/bin/python3.12 -m unittest`. Other Python versions give false failures. Baseline: 161 tests, OK, 2 skipped, about 34 s.
- Standard library only. No new files except where a task names one.
- Mandates are generic: no track vocabulary, no hint about any particular problem or solution. `tests/test_mandates.py` enforces part of this.
- At most 1,800 words per mandate; at most 12 ground rules, byte-identical in all five mandates.
- Every record a mandate sends to a seat needs a row in that seat's table. Table rows have exactly 3 cells.
- Deferred decisions ADR-027, ADR-030 and ADR-031 and the rejected ADR-032 are not built.
- Never touch `factory5/seats.json` (the operator's live file), `band-work*/`, the `Ata` branch or `~/.jam`. Never run `band` or `opencode`.
- Commits: conventional, one per task, body line `Refs #8`, last line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Do not push. Do not add `.DS_Store`.

## Review Focus

1. The Builder posts a reference `BUILD` after a `HANDOFF` without taking the module (this happened in the live run): the stage must not close on it. Task 1.
2. The Optimizer never hands off: the stage must still close on the reference build. Task 1.
3. A `FAIL` on an old build arrives after the next `BUILD`: it must not use up a fix round. Task 1.
4. The kickoff checkout has no venv: the seat must still start, without the browser variable. Task 2.
5. A seat without a browser must not pass an interface item unseen. Task 5 (mandate text).

---

### Task 1: Closing, shipping and counting rules (ADR-011, ADR-019, ADR-028)

**Files:**
- Modify: `factory5/handoff.py` (constants near line 209, `next_action`)
- Modify: `factory5/FACTORY.md` section 3 (CLOSE and "next step is computed" paragraphs, one or two sentences)
- Test: `factory5/tests/test_next_action.py`

**Interfaces:**
- Produces: `next_action(recs, stage, now, started) -> tuple[str, str]`, unchanged signature and unchanged set of actions. New module constant `HANDOFF_GRACE = timedelta(minutes=10)`. The reason of a `FIX` contains `optimization box open` or `optimization box closed` when the stage has an objective. Task 4 relies on those exact words.

**Rules to implement:**

1. *Objective stage:* a stage has an objective when the body of any of its `ASSIGN` records has a line that is exactly `Objective: yes`.
2. *Optimization pending* is true only in an objective stage inside the 2 h budget, and only when one of these holds:
   - There is no Optimizer `HANDOFF` yet, and the time since the Optimizer's `CONTRACT` is at most `OPTIMIZATION + HANDOFF_GRACE`.
   - There is a `HANDOFF`, the body of the latest `BUILD` record does not contain the sha of the latest `HANDOFF`, and that `HANDOFF` is at most `2 * STALL` old.
3. Where `next_action` returns `CLOSE:<sha>` today, it returns `WAIT_BUILD` while optimization is pending. If the pending `HANDOFF` is older than `STALL` and the Builder was not nudged since it, return `NUDGE:Builder` instead. The reason names the seat awaited.
4. *Fix rounds:* count a build only if the previous distinct build sha had a `REJECT` or `FAIL` as a final verdict at the moment this build was posted.
5. *`SHIP_BEST`:* the latest built sha whose final verdicts are `ACCEPT` and `PASS`; else the latest with a final `ACCEPT` and no final `FAIL`; else `none`. "Final" is the last verdict of each seat on that sha.

- [ ] **Step 1: Write the failing tests** in `NextActionTests`, with this helper next to `contracts()`:

```python
def objective():
    """An objective stage: ASSIGN says so, and all four contracts are in by minute 3."""
    return [rec("ASSIGN", "Conductor", None, 0, "@[[b0]]\n\npart 1/1\nObjective: yes\nspec")] + contracts()


def good(sha, at, module="none yet"):
    return [rec("BUILD", "Builder", sha, at, f"\n\nModule: {module}"),
            rec("ACCEPT", "Verifier", sha, at + 1), rec("PASS", "Evaluator", sha, at + 2)]


def handoff_rec(sha, at):
    return rec("BLOCKED", "Optimizer", sha, at, "@[[b0]]\n\nHANDOFF module")
```

```python
    def test_objective_stage_waits_for_the_handoff(self):
        r = objective() + good(A, 5)
        self.assertEqual(act(r, 8)[0], "WAIT_BUILD")
        self.assertEqual(act(r, 1 + 55)[0], "WAIT_BUILD")       # Optimizer CONTRACT is at minute 1
        self.assertEqual(act(r, 1 + 56)[0], f"CLOSE:{A}")

    def test_no_objective_closes_at_once(self):
        r = [rec("ASSIGN", "Conductor", None, 0, "\n\npart 1/1\nObjective: no")] + contracts() + good(A, 5)
        self.assertEqual(act(r, 8)[0], f"CLOSE:{A}")

    def test_build_without_the_module_does_not_close(self):
        r = objective() + [handoff_rec(C, 4)] + good(A, 5)
        self.assertEqual(act(r, 8)[0], "WAIT_BUILD")
        r += good(B, 9, module=f"{C}, files unchanged")
        self.assertEqual(act(r, 12)[0], f"CLOSE:{B}")

    def test_untaken_handoff_nudges_the_builder_then_lets_go(self):
        r = objective() + good(A, 5) + [handoff_rec(C, 10)]
        self.assertEqual(act(r, 10 + 15)[0], "WAIT_BUILD")
        self.assertEqual(act(r, 10 + 16)[0], "NUDGE:Builder")
        r.append(rec("BLOCKED", "Conductor", A, 27, "\n\nNUDGED Builder"))
        self.assertEqual(act(r, 10 + 18)[0], "WAIT_BUILD")
        self.assertEqual(act(r, 10 + 31)[0], f"CLOSE:{A}")

    def test_only_the_latest_handoff_counts(self):
        r = objective() + [handoff_rec(C, 4)] + good(A, 5, module=C) + [handoff_rec("d" * 40, 9)]
        self.assertEqual(act(r, 10)[0], "WAIT_BUILD")

    def test_budget_ends_the_wait(self):
        r = objective() + good(A, 5) + [handoff_rec(C, 110)]
        self.assertEqual(act(r, 121, 0)[0], f"CLOSE:{A}")

    def test_optimization_build_is_not_a_fix_round(self):
        r = contracts() + good(A, 5) + [rec("BUILD", "Builder", B, 10), rec("FAIL", "Evaluator", B, 11),
                                        rec("BUILD", "Builder", C, 12), rec("FAIL", "Evaluator", C, 13)]
        action, reason = act(r, 14)
        self.assertEqual(action, f"FIX:{C}")
        self.assertIn("fix round 2 of 2", reason)
        d = "d" * 40
        r += [rec("BUILD", "Builder", d, 15), rec("FAIL", "Evaluator", d, 16)]
        self.assertEqual(act(r, 17)[0], f"SHIP_BEST:{A}")

    def test_late_failure_on_an_old_build_is_not_a_fix_round(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("BUILD", "Builder", B, 6),
                           rec("FAIL", "Evaluator", A, 7), rec("REJECT", "Verifier", B, 8)]
        self.assertIn("fix round 1 of 2", act(r, 9)[1])

    def test_ship_best_prefers_accept_and_pass(self):
        r = contracts() + good(A, 5) + [rec("BUILD", "Builder", B, 50), rec("ACCEPT", "Verifier", B, 55),
                                        rec("FAIL", "Evaluator", B, 56)]
        self.assertEqual(act(r, 121, 0)[0], f"SHIP_BEST:{A}")

    def test_ship_best_never_ships_a_failed_or_withdrawn_build(self):
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Verifier", A, 6),
                           rec("FAIL", "Evaluator", A, 7)]
        self.assertEqual(act(r, 121, 0)[0], "SHIP_BEST:none")
        r = contracts() + [rec("BUILD", "Builder", A, 5), rec("ACCEPT", "Verifier", A, 6),
                           rec("REJECT", "Verifier", A, 7)]
        self.assertEqual(act(r, 121, 0)[0], "SHIP_BEST:none")

    def test_fix_reason_names_the_optimization_box(self):
        r = objective() + [handoff_rec(C, 4), rec("BUILD", "Builder", A, 5, f"Module: {C}"),
                           rec("FAIL", "Evaluator", A, 6)]
        self.assertIn("optimization box open", act(r, 7)[1])
        self.assertIn("optimization box closed", act(r, 1 + 46)[1] if act(r, 1 + 46)[0].startswith("FIX")
                      else act(r + [rec("BLOCKED", "Conductor", A, 22, "\n\nNUDGED Builder")], 1 + 46)[1])
```

The box in the `FIX` reason is open while the time since the Optimizer's `CONTRACT` is at most `OPTIMIZATION`, without the grace.

Also change the end of `test_fix_then_budget`: after `r.insert(... ACCEPT on A at minute 5 ...)` the final verdict on A is still `REJECT`, so the expected action becomes `"SHIP_BEST:none"`.

- [ ] **Step 2: Run `/usr/local/bin/python3.12 -m unittest tests.test_next_action`.** Expected: the new tests fail, the old ones pass, except the changed line.
- [ ] **Step 3: Implement the five rules** in `next_action`. Keep it one function with small local helpers, as today.
- [ ] **Step 4: Run the same command.** Expected: all pass. Then the full suite once.
- [ ] **Step 5: Update `FACTORY.md` section 3** so it states rules 2, 4 and 5 in plain words.
- [ ] **Step 6: Commit** `fix(handoff): close on the optimized build and never ship a failed one`

---

### Task 2: Git identity and browser path per seat (ADR-020, ADR-023)

**Files:**
- Modify: `factory5/sandbox/seat` (the final `exec` and the line or two before it)
- Modify: `factory5/RUNBOOK.md` (step 3 git author sentences, step 1 Chromium line)
- Test: `factory5/tests/test_sandbox.py`

**Interfaces:**
- Produces: the environment variable `FACTORY5_BROWSER`, the absolute path of `<READONLY>/.venv/bin/python`, set only if that file is executable. Task 5's mandate text uses the name.
- Produces: `GIT_AUTHOR_NAME` and `GIT_COMMITTER_NAME` = the seat name with a capital first letter (`Builder`), `GIT_AUTHOR_EMAIL` and `GIT_COMMITTER_EMAIL` = `<seat>@factory5.invalid` (`builder@factory5.invalid`).

- [ ] **Step 1: Write the failing tests** in `SandboxTest`:

```python
    def test_git_author_is_the_seat(self):
        out = self.allowed("cd \"$TMPDIR\" && git init -q r && cd r && git commit -q --allow-empty -m x"
                           " && git log -1 --format='%an <%ae>|%cn <%ce>'")
        who = "Builder <builder@factory5.invalid>"
        self.assertEqual(out.strip().splitlines()[-1], f"{who}|{who}")

    def test_browser_python_is_named_when_present(self):
        names = lambda r: dict(l.split("=", 1) for l in r.stdout.splitlines() if "=" in l)
        r = self.seat(FACTORY5_OPENCODE="/usr/bin/env")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("FACTORY5_BROWSER", names(r))
        py = self.kick / ".venv" / "bin" / "python"
        py.parent.mkdir(parents=True)
        py.write_text("#!/bin/sh\n")
        py.chmod(0o755)
        r = self.seat(FACTORY5_OPENCODE="/usr/bin/env")
        self.assertEqual(names(r)["FACTORY5_BROWSER"], str(py))
```

Add the four `GIT_*` names and `FACTORY5_BROWSER` to the allowed set in `test_clean_environment`. In `test_headless_chromium_screenshot`, start the script with `"$FACTORY5_BROWSER"` instead of the literal path, so the test proves what a seat will do.

- [ ] **Step 2: Run `/usr/local/bin/python3.12 -m unittest tests.test_sandbox`.** Expected: the two new tests fail.
- [ ] **Step 3: Implement** in `sandbox/seat`. The script is POSIX `sh` with `set -eu`; paths may contain spaces.
- [ ] **Step 4: Run `FACTORY5_CHROMIUM=1 /usr/local/bin/python3.12 -m unittest tests.test_sandbox`.** Expected: OK, and the Chromium test runs instead of being skipped.
- [ ] **Step 5: Update `RUNBOOK.md`:** the launcher sets one Git author per seat, so the operator sets nothing; seats find the browser through `FACTORY5_BROWSER`; run the tests with `FACTORY5_CHROMIUM=1` before a rehearsal.
- [ ] **Step 6: Commit** `feat(sandbox): give each seat its git identity and the browser path`

---

### Task 3: Models (ADR-026, ADR-020)

**Files:**
- Modify: `factory5/seats.example.json`, the `Model:` header line of `factory5/mandates/{conductor,optimizer,verifier}.md`, `factory5/FACTORY.md` section 2
- Test: `factory5/tests/test_mandates.py` (`SEATS`), `factory5/tests/test_setup.py` (around line 140)

Final assignment: Optimizer `opencode-go/deepseek-v4-pro`; Conductor, Builder, Verifier and Evaluator `opencode-go/deepseek-v4.1-flash`; effort `high` for all.

- [ ] **Step 1: Change the expectations** in both test files. Add to `MandateTests` a check that `seats.example.json` gives each seat the model and effort in `SEATS` (with the `opencode-go/` prefix).
- [ ] **Step 2: Run `/usr/local/bin/python3.12 -m unittest tests.test_mandates tests.test_setup`.** Expected: failures that name the old models.
- [ ] **Step 3: Change the config, the headers and the `FACTORY.md` table.** Replace the paragraph below the table ("The stronger model sits on...") with: the stronger model sits on the Optimizer, because policy search is the open-ended reasoning task and has the smallest context; the Conductor's next step is computed and verdicts rest on executable checks; the Verifier must read screenshots, which pro does not accept; this is a judgement, not a measured gain; fallback as in ADR-026.
- [ ] **Step 4: Run the same command.** Expected: OK.
- [ ] **Step 5: Commit** `feat(factory): move the stronger model to the optimizer`

---

### Task 4: The optimization loop in the mandates (ADR-012 to ADR-018)

**Files:**
- Modify: `factory5/mandates/optimizer.md`, `evaluator.md`, `builder.md`, `conductor.md`
- Modify: `factory5/FACTORY.md` where it describes `CONTRACT`, the Optimizer's training data or who receives `PASS`
- Test: `factory5/tests/test_mandates.py`

**Interfaces:**
- Consumes: the words `optimization box open` and `optimization box closed` in a `FIX` reason (Task 1).

The quoted text below is the content to use. Fit it into the existing sentences; small wording changes are fine, the meaning is not.

- [ ] **Step 1: Write the failing tests** in `MandateTests`:

```python
    def test_pass_reaches_the_optimizer(self):
        to = [t for v, t, _e, _c in posts(read("evaluator.md")) if v == "PASS"]
        self.assertEqual(to, [["Conductor", "Builder", "Optimizer"]])

    def test_optimizer_contract_states_the_decision_model(self):
        ex = next(e for v, _t, e, _c in posts(read("optimizer.md")) if v == "CONTRACT")
        for field in ("Unknown:", "Learned over time:", "Committed:"):
            self.assertIn(field, ex)

    def test_optimizer_owns_the_input_snapshot(self):
        self.assertNotIn("yours stands: the Optimizer adapts", read("builder.md"))
        self.assertIn("The Optimizer decides the input snapshot", read("builder.md"))
        self.assertIn("Your input snapshot stands", read("optimizer.md"))
```

- [ ] **Step 2: Run `/usr/local/bin/python3.12 -m unittest tests.test_mandates`.** Expected: the three new tests fail.
- [ ] **Step 3: Edit `optimizer.md`.**
  - `ASSIGN` row: before the interface, state the decision problem. Ask for every fact the spec lets the service know when it decides, including the history of earlier steps.
  - `CONTRACT` from the Builder row: "Adopt its call, return type, fallback and file split. Your input snapshot stands."
  - `CONTRACT` from the Evaluator gets its own row: "Compare its decision model with yours. Settle every difference from the spec before your first hand-off." Posts nothing. The Verifier's row stays "Read it."
  - New row, `PASS`: "Compare its numbers with your claim. A large gap means your instances differ from the real ones: correct them before the next stage." Posts nothing.
  - `CONTRACT` template, after `Interface:`: `Unknown: <what is not known when deciding>`, `Learned over time: <what earlier steps reveal about it>`, `Committed: <what a choice now rules out later>`.
  - Replace the list under "Optimizing (`Objective: yes`)" with these steps:
    1. Build a fast simulator in your own process first. If the spec ships an instance generator, use it, with fresh seeds and every variant it offers. Otherwise build one from the ranges the spec states. Add your own stress cases.
    2. Try at least three different kinds of policy before you tune any. Kinds: a fixed rule, a score with tunable weights, an estimate of future value, and planning a few steps ahead.
    3. Compare every candidate with the reference behavior on the same instances. Report the mean relative change per variant and the worst case, never one sum over all instances.
    4. Find where value is lost. On small instances, compare your decisions with the best plan in hindsight, or with the best policy you tried. Group the loss by cause. The largest group picks the next experiment.
    5. Log one line per experiment in your private folder: idea, cause it targets, result per variant, kept or not. Keep a change only if the mean improves and no variant gets worse. On a tie, keep the simpler one.
    6. Stop after two rounds without gain, or at 45 min. Use the time: the stage stays open for you. Hand off once, with your best version, even if it only equals the reference.
    7. Carry the simulator and the log into the next stage.
  - Ownership line: the spec's evaluation material may be read for its generator. Never use the seeds or ids it ships.
  - `HANDOFF` template `Result:` line: `Result: per variant, mean change <percent>, worst <percent>, on <count> instances; kinds of policy tried: <list>`.
- [ ] **Step 4: Edit `evaluator.md`.**
  - "Measuring a build" step 2: "at least 10 fresh paired instances per variant, new ones for every build. Report the mean relative change, the worst case and how many got worse. If 10 do not fit in your time, run 5 and add more only when the result is close."
  - A build also fails if it breaks a rule of the spec, exceeds a time limit or reports something untrue. Keep the existing `FAIL` rules.
  - `PASS` goes to `Builder,Optimizer,Conductor`, three mentions in the example. The objective line in the `PASS` and `FAIL` examples becomes `Objective per variant: <variant>: mean change <percent>, worst <percent>, <k> of <n> worse; claimed <percent>`.
- [ ] **Step 5: Edit `builder.md`.** `CONTRACT` from a peer row: "Read it and build to it. The Optimizer decides the input snapshot: pass every field it asks for that the spec lets the service know. You decide the call, the return type, the fallback and the files. If a field is too large to pass within the time limit, pass a running summary that the Optimizer defines." Builder's own `CONTRACT` line: `Input snapshot: <fields the module receives, at least those the Optimizer asks for>`. `Module:` line in `BUILD`: always the latest `HANDOFF` sha once the module is in the tree.
- [ ] **Step 6: Edit `conductor.md`,** the `FIX:<sha>` row's owner rule: Builder for the service; for a policy module failure, the Optimizer; for a `FAIL` on the objective gate alone, the Optimizer while the reason says `optimization box open`, otherwise the Builder; both if unclear. Make the Builder's `FIX` row and the Optimizer's `REJECT`/`FAIL` row agree with it.
- [ ] **Step 7: Run the mandate tests, then the full suite.** Expected: OK. Read all four mandates once for sentences that now contradict each other, the ground rules included (rule 9 on seeds must still hold).
- [ ] **Step 8: Update the matching lines in `FACTORY.md` and commit** `feat(mandates): model the problem, search wider and measure fairly`

---

### Task 5: Seeing and checking the app (ADR-020, 021, 022, 024, 025, 029)

**Files:**
- Modify: `factory5/mandates/verifier.md`, `builder.md`, `evaluator.md`, and ground rule 7 in all five mandates
- Modify: `factory5/RUNBOOK.md` (hygiene item 5)
- Test: `factory5/tests/test_mandates.py`

**Interfaces:**
- Consumes: `FACTORY5_BROWSER` (Task 2).

- [ ] **Step 1: Write the failing tests** in `MandateTests`:

```python
    def test_accept_lists_what_was_not_run(self):
        ex = next(e for v, _t, e, _c in posts(read("verifier.md")) if v == "ACCEPT")
        self.assertIn("Not run:", ex)

    def test_rejections_say_what_the_spec_allows(self):
        for name, verb in (("verifier.md", "REJECT"), ("evaluator.md", "FAIL")):
            ex = [e for v, _t, e, _c in posts(read(name)) if v == verb and e]
            self.assertTrue(any("Allowed:" in e for e in ex), name)

    def test_ui_seats_know_the_browser(self):
        for name in ("verifier.md", "builder.md"):
            self.assertIn("$FACTORY5_BROWSER", read(name), name)
```

- [ ] **Step 2: Run `/usr/local/bin/python3.12 -m unittest tests.test_mandates`.** Expected: the three new tests fail.
- [ ] **Step 3: Edit `verifier.md`.**
  - Acceptance list: test the rules every valid result must obey. Check an exact output only where the spec fixes it, or with the switch on the reference behavior.
  - "Checking a build" step 6 becomes: "If the spec has a user interface: `$FACTORY5_BROWSER` is a Python with Playwright and Chromium. Take a screenshot of every state the spec names, plus the empty state, at 360 px and 1280 px width. Open each image and look at it. Reject on overflow, overlap, missing elements, console errors, unreadable text, a state the user cannot recognise, or an action without feedback."
  - Add: reading the code is not a substitute. An interface item that was not rendered is not passed. If the browser does not start, post `STUCK`.
  - `ACCEPT` example, last line: `Not run: <checks you could not run and why | none>`. Reword "Every item ran to completion. Nothing was skipped." so that it agrees.
  - `REJECT` example, after `Expected:`: `Allowed: <every result the spec permits here> (spec <section>)`.
- [ ] **Step 4: Edit `evaluator.md`:** the `FAIL` example gets the same `Allowed:` line.
- [ ] **Step 5: Edit `builder.md`.** New short subsection `### If the spec has a user interface`, after "Building":
  - Use one spacing scale, one type scale and one small set of colours. Make the most important information the most prominent.
  - Never show a status by colour alone: add text or a shape.
  - Give loading, empty and error states their own clear message. Confirm every action.
  - No sideways scrolling at 360 px; use the space at 1280 px. Every control works with the keyboard and shows focus.
  - Load nothing from another host. Keep page code apart from service logic.
  - Before `BUILD`, take screenshots with `$FACTORY5_BROWSER` (a Python with Playwright and Chromium) at both widths and look at them.
- [ ] **Step 6: Edit ground rule 7,** identically in all five mandates: after the existing text, add "If your runtime offers a no-reply tool (`jam_no_reply`), end every turn with it: your closing text would otherwise be posted to the room." Check that the Conductor's "never end your turn" rule still reads correctly.
- [ ] **Step 7: Edit `RUNBOOK.md` hygiene item 5:** a run on a spec whose checks build an image needs `FACTORY5_DOCKER=1`; otherwise the image build goes unchecked by any seat, as happened in the Cachet run.
- [ ] **Step 8: Run the mandate tests, then the full suite.** Expected: OK, every mandate at most 1,800 words. If one is over, cut repetition first.
- [ ] **Step 9: Commit** `feat(mandates): judge the page from screenshots and report what was not run`
