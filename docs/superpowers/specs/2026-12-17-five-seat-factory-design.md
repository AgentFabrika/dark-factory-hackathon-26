# Five-seat factory: design

Date: 17 December 2026. Branch: `irem`. Owner: Irem.
Planning model: Opus. Build model for factory tooling: Sonnet subagents.
Deadline: 21 December 2026.
Research basis: `docs/research/2026-12-17-factory-and-optimizer-research.md`, with citations in `docs/research/references.md` (cited as [A1] etc.).
Decision records for the team: `docs/adr/2026-12-17-five-seat-factory-adrs.md`.
North star: `starfield-buildathon-2026/docs/participant-guide.md`.

This design is independent of the factory on the `Ata` branch. Where it reuses an idea from there, the ADR file says so.

## 1. Intent

The task is to build a generic autonomous software factory: a set of coding-agent seats that takes one dispatched task plus a specification and delivers a working, spec-correct service stage by stage, with no human input.

It must also cope with specifications that embed an optimization problem: a decision policy inside the service, scored on unseen scenarios against a reference policy.

Success means:
1. A clean autonomous run through all four Exposure stages.
2. Evidence that the same mandates work on a different problem.
3. `FACTORY.md` and `mandates/` are enough for another team to stand the factory up.

## 2. Problem ontology (why five seats)

A specification of this kind has four layers. Each is verified differently.

| Layer | What it is | How it is verified | Typical failure |
|---|---|---|---|
| Contract | Interface behavior, rules, persistence, concurrency | Hidden spec-derived tests (pass/fail) | Code written to visible tests |
| Constraints | Latency, memory, resource limits | Measured gates at worst case | Typical-case timing only |
| Objective | Scalar score of a decision policy over a scenario distribution, relative to a reference policy | Score on unseen instances | Overfitting; gaming the evaluator |
| Experience | Human-facing states of a UI | Rendered inspection at the extremes | Only typical data checked |

The objective layer has its own lifecycle:
1. Formalize the decision model.
2. Implement the reference policy literally.
3. Build the evaluation and the instance pools.
4. Search.
5. Select and gate.
6. Integrate behind an interface, with a fallback.

The research has two firm lessons:
- **Keep a single writer per artifact** [A13], [A15], [A19].
- **Keep the scorer independent of, and hidden from, whoever optimizes against it** [B13], [A9], [B16], [B20].

Applied to the four layers, these give five roles.

## 3. Seats

| Seat | Owns (only writer of) | Never does |
|---|---|---|
| **Conductor** | The stage ledger; assignments; stage closure | Writes product code, judges evidence quality |
| **Builder** | The service: everything in the stage folder except the policy module and its interface tests | Edits the policy module; writes the acceptance suite |
| **Optimizer** | The policy module behind the agreed interface; its own training harness (outside the stage folder) | Reads the Evaluator's held-out instances or code; edits the service |
| **Verifier** | Spec-derived acceptance list and black-box checks (outside the stage folder); UI render checks | Reads implementation before writing the acceptance list; fixes code |
| **Evaluator** | Decision model write-up; literal reference policy; instance pools; the objective, latency and generalization gates (outside the stage folder) | Tunes the policy; shares held-out instances or scoring code with the Optimizer |

**When the spec has no quantitative objective**, the roles shift:
- The Optimizer becomes a second author for a module the Builder and Optimizer agree on, plus performance work.
- The Evaluator becomes a second verifier, focused on constraints (load, latency, restarts, resource limits).

The mandates state this conditional in generic terms, so the factory works for any spec.

Seat count: five is above the event minimum of three. The extra coordination cost [A15] is kept down by these rules:
- Disjoint write sets.
- One typed handoff per transition.
- No acknowledgement chatter.
- Verifier and Evaluator work in parallel on the same BUILD.

## 4. Stage protocol

```
ASSIGN ─► CONTRACT ─► BUILD ─► (VERIFY ∥ EVALUATE) ─► CLOSE
   │          │          ▲              │
   │          │          └── FIX (≤2) ──┘
   │          └ Builder+Optimizer interface, Verifier acceptance list,
   │            Evaluator decision model + reference policy
   └ Conductor pastes full task + spec, numbered parts, to all four seats
```

1. **ASSIGN.**
   - The Conductor sends the complete task and the current spec to every seat, in numbered parts with a shared digest. The guide requires the complete spec in each handoff.
   - Each seat confirms it received the full set by checking that digest against the parts; nothing is retranscribed.
2. **CONTRACT** (in parallel, time-boxed).
   - The Builder and Optimizer agree one interface: the input snapshot, the returned decisions and the fallback. If there is no objective, they agree a module split instead.
   - The Verifier writes the acceptance list from the spec only, before reading any code [A1], [D8].
   - The Evaluator writes the decision model (state, actions, constraints, information available at decision time, objective) and implements the reference policy exactly as the spec describes it.
   - Each posts one `CONTRACT` record.
3. **BUILD** (in parallel).
   - The Builder implements the service. Its first integrated commit ships the reference policy behind the interface, so a legal fallback always exists.
   - The Optimizer improves the policy under a time box, using train instances only, and hands its module commit to the Builder.
   - The Builder integrates and posts `BUILD <full sha>`.
4. **VERIFY ∥ EVALUATE** (on the same sha).
   - The Verifier runs its acceptance checks and the shipped checks in isolated mode, and posts `ACCEPT` or `REJECT` with reproducible evidence.
   - The Evaluator runs the objective on locked instances (paired against the reference) and the latency gate at maximum spec volume, and posts `PASS` or `FAIL` with evidence.
5. **FIX** (at most 2 rounds). A rejection names the failing evidence. The owning author adds a new commit, never an amend, and a fresh `BUILD` follows. Earlier verdicts never transfer to a new sha.
6. **CLOSE.**
   - The Conductor closes when ACCEPT and PASS reference the same sha, the tree is clean, and earlier stage folders are unchanged.
   - If the fix budget runs out, it ships the best sha that has ACCEPT and the reference policy, and records the shortfall as the stage outcome. It never waits for a human.
   - Then it copies the folder forward and opens the next spec.

**Anytime rule.** At every point, the latest ACCEPTed sha with the reference policy is shippable. Optimization can only replace it through a PASS.

## 5. Records and state

- **Room messages are the record of handoffs.** Each starts with a fixed first line, `<VERB> stage=<N> sha=<40 hex>`, followed by evidence. Allowed verbs: ASSIGN, CONTRACT, BUILD, ACCEPT, REJECT, PASS, FAIL, CLOSE, BLOCKED.
- **The ledger is a file** at the result repository root, `factory/ledger-<N>.md`, written by the Conductor only. It holds the requirement checklist and its status, the decisions with reasons, the current sha and the next expected record.

  Every seat reads the ledger first on wake. It is the resume point after a lost model call [A14], [D12].
- **A small CLI** (`factory/handoff.py`, built by us, disclosed in `FACTORY.md`):
  - validates the first line and the sha (it must exist, and the tree must be clean);
  - posts the message through `band send --body-file`;
  - re-reads the room to confirm delivery.
  - The Conductor also uses it to compute the next action from the room.

  It must stay small: Ata's experience showed plain-prose handoffs get missed, but heavy tooling adds its own failure points.
- **Stall rule.** If the expected record has not arrived within the stage's time box, the Conductor sends one targeted nudge naming the missing record. If it still does not arrive, the Conductor applies the anytime rule [A4].

## 6. Integrity rules (mandate text, generic)

- Never read, copy or derive behavior from test sources or fixtures beyond running them. Never branch on example values, seeds, instance identifiers or environment.
- The Optimizer uses only the instances it generated for training. It never sees the Evaluator's held-out pools or scoring code.
- Before approving, the Verifier diffs each BUILD for literals copied from visible tests and for branching on seeds or profiles.
- No seat asks the human anything. The question tool is disabled in the launcher where the runtime allows it.
- Disjoint write paths per seat. Never amend or force-push a commit another seat made.

## 7. Setup (reproducible)

`factory/setup.sh` creates the five seats with the Band CLI (`band agent create --transport opencode --runtime-model <id> --name <Seat> --cwd <result repo>`), installs each mandate as the seat's instructions (`band agent instructions`), and saves the team (`band team create`).

A fresh room is created and the team added with `band team add`. The operator then sends one dispatch.

Every mandate starts with `Harness:`, `Model:`, `Provider:` and `Effort:` lines.

## 8. Validation plan (development only, never judged)

1. **Offline:** unit tests for `handoff.py` (record parsing, sha checks, delivery confirmation against a fake transport). Run `harness check` against a mock result repo to test the mandate vocabulary scan and the headers.
2. **Problem B rehearsal.** We write a small synthetic two-stage spec with an embedded objective and its own simulator, for example a capacity-limited cache service scored on miss cost over request traces. The factory runs it in a dev room. This shows genericity and exercises the Optimizer and Evaluator roles cheaply.
3. **Exposure rehearsal** of stages 1–2 in a dev room, measured with the outcome metrics in §10.9.
4. **Judged run** in a fresh room and repo, after Ata agrees to the freeze.

## 9. Non-goals and anti-goals

- **Non-goals:** replacing Ata's tooling in his running rooms; building the Exposure service by hand.
- **Anti-goals:**
  - any track vocabulary in mandates;
  - lab results or archive material reaching a seat;
  - a seat waiting on a human;
  - the Optimizer seeing held-out data;
  - more machinery than a fresh team can stand up from `FACTORY.md`.

## 10. Decisions after builder check (author's calls unless marked)

1. **Workspace layout and isolation.**
   - There is one result repository, shared by all seats. The Optimizer commits only its own named paths in the same tree (policy module and interface tests), and the Builder integrates them.
   - Private seat material lives outside the result repository, under `<WORKSPACE>/band-work/private/<seat>/`. This covers the Evaluator's held-out instance lists and scorer, the Optimizer's training harness and the Verifier's acceptance checks. None of it is submitted or graded.
   - Isolation from the Optimizer is instruction-level only. The Verifier audits access by searching for the private paths in diffs and logs.
   - `FACTORY.md` states this limitation plainly.
2. **Objective material.** The guide makes each stage's simulator and instance generator legitimate material once that stage opens. The Evaluator uses it for scoring, and the Optimizer uses it with its own seeds.
   - "Held-out" means instance identifiers the Evaluator draws and never posts.
   - The Evaluator's gates include the simulator's own consistency audit, since a misreport zeroes a scenario, alongside latency at maximum volume.
   - Mandates say "the evaluation material the specification provides", never its name.
3. **Verdict semantics.**
   - The Evaluator posts `PASS` when every gate holds for the sha: audit clean, latency within budget at maximum volume, and paired objective no worse than the reference on locked instances, per variant. Otherwise it posts `FAIL`.
   - CLOSE needs `ACCEPT` and `PASS` on the same sha.
   - If the optimized policy fails only the objective gate, the Builder switches the interface back to the reference policy (a configuration constant, not a code removal) and posts a new BUILD.
   - The fix budget is 2 rounds per stage, shared across REJECT and FAIL.
4. **Reference policy, written twice on purpose.** The Builder implements the reference inside the service from the spec. The Evaluator implements it independently in its private scorer. Equal objective results on the same instances verify both, which is a differential check [D5], [D7]. A mismatch is a REJECT-level finding routed to both authors.
5. **Addressing and wake-up.**
   - Every record carries the fixed first line and then a line of `@handle` mentions for the seats that must act. `handoff.py` adds the mentions, which also builds gate-2 evidence.
   - Seats wait by ending their turn and wake when addressed. This must be confirmed in the first rehearsal, before anything relies on it.
6. **Objective detection.** In ASSIGN the Conductor states whether the current spec defines a quantitative objective, which decides the Optimizer and Evaluator mode. No seat decides this on its own.
7. **Time boxes.** CONTRACT 20 min, optimization 45 min, stall nudge 15 min, and a stage budget of 2 h before the anytime rule applies. If the schedule slips, Problem B is cut before the Exposure rehearsal.
8. **Seat model (decided by Irem).** All seats run through OpenCode with the OpenCode Go provider:

   | Seat | Model |
   |---|---|
   | Conductor | `opencode-go/deepseek-v4-pro` |
   | Verifier | `opencode-go/deepseek-v4-pro` |
   | Builder | `opencode-go/deepseek-v4.1-flash` |
   | Optimizer | `opencode-go/deepseek-v4.1-flash` |
   | Evaluator | `opencode-go/deepseek-v4.1-flash` |

   The stronger model goes where coordination and judgment fail most often: not recognizing termination, and incorrect verification [A8]. Sonnet is used only by us, to build the factory tooling.
9. **How results are judged (decided by Irem).** No comparison with the previous factory. Each rehearsal is measured on outcome efficiency:
   - stages claimed on shipped checks in isolated mode;
   - human interventions (target 0);
   - wall-clock time per stage;
   - tokens per seat and spend;
   - Evaluator paired objective gain over the reference;
   - rejections that changed the work;
   - p99 latency at maximum volume.

## 11. Left to the builder

- Exact mandate wording within §3–§6.
- `handoff.py` internals.
- Problem B's exact domain and simulator.
- Time-box values. Starting points: CONTRACT 20 min, optimization 45 min per stage, stall nudge 15 min.
