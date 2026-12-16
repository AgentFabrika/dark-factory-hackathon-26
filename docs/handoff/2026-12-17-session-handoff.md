# Session handoff: five-seat factory (17 December 2026)

Read this first in a fresh session. Then execute the plan:
`docs/superpowers/plans/2026-12-17-five-seat-factory.md`. It is approved pending Irem's go; when she asks to start, use **superpowers:subagent-driven-development**, with **Sonnet** subagents implementing and reviewing.

Reply to Irem in Turkish. Write every document, commit and record in English.

## Who, what, when

- **Team:**
  - Irem (the user, Istanbul).
  - Ata (Melbourne, UTC+11). Ata owns branch `Ata` and his 4-seat factory.
- **Event:** Starfield x BAND Dark Factory hackathon. **Deadline: 21 December 2026.**
- **North star:** `/Users/iremoztimur/Projects/dark-factory-hackathon-2026/starfield-buildathon-2026/docs/participant-guide.md`. Re-read it before any decision. The rules that decide most entries:
  - code must come out of the Band room (no hand-built code, nothing carried in from offline work);
  - mandates must be generic (no track vocabulary; `harness check` scans `challenges/exposure/vocabulary.json`);
  - no human steering after the single dispatch;
  - never write code to the shipped tests;
  - stages are sequential and frozen once the next spec opens.
- **Rubric:**

  | Criterion | Weight |
  |---|---|
  | Factory | 25% |
  | Exposure score | 30% (stage N weighs N/10; capped at the organizers' planner mark; scaled by the share of checks passed) |
  | Agent Teamwork | 25% (autonomy plus real distributed work) |
  | App/UI | 20% |

## Repositories and branches

- Kickoff (read-only): `/Users/iremoztimur/Projects/dark-factory-hackathon-2026/starfield-buildathon-2026`
- Team repo: `/Users/iremoztimur/Projects/dark-factory-hackathon-2026/dark-factory` (origin `git@github.com:atacolak/dark-factory.git`).
  - Branch `Ata`: Ata's work. **Never modify it.** Keep it fast-forwarded with `git fetch` then `git pull --ff-only origin Ata` while on `Ata`.
  - Branch `irem`: our work, cut from `Ata` at `c8d9bae`. Local only, **not pushed**. Commits so far:

    | Commit | What |
    |---|---|
    | `2967d0a` | Research, references, both design docs, ADRs |
    | `eaa450f` | Seat models and outcome metrics |
    | `ae38eff` | Implementation plan |
- Rehearsal workspace convention: `<WORKSPACE>=/Users/iremoztimur/Projects/dark-factory-hackathon-2026`, with `band-work/result` (result repo) and `band-work/private/<seat>/` (private seat material).
- Commit identity used so far: `git -c user.name="Irem Oztimur" -c user.email="iremoztimur07@gmail.com"`. Trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Sonnet subagents use their own model name in the trailer.

## Files to read (in order)

1. `docs/superpowers/plans/2026-12-17-five-seat-factory.md`: what to build next (7 tasks).
2. `docs/superpowers/specs/2026-12-17-five-seat-factory-design.md`: the approved design. §10 holds the post-review decisions.
3. `docs/adr/2026-12-17-five-seat-factory-adrs.md`: ADR-001 to ADR-010, written so Ata and his agents can follow our reasoning.
4. `docs/research/2026-12-17-factory-and-optimizer-research.md` and `docs/research/references.md`: 79 sources, each marked V (verified), S (secondhand) or M (from memory).
5. `docs/superpowers/specs/2026-12-17-optimizer-lab-design.md`: the **shelved** offline lab. Kept as evidence only.

## State of Ata's factory (context, not a baseline to compare against)

- **Seats:** MLFlow (coordinator), MLCore (integrator), MLTune (planner author and measurer), MLProof (reviewer). All on OpenCode with `deepseek-v4.1-flash`. Tooling: `factory/advance.py` (heavy), a VM launcher, `audit.py`.
- **Outcome:** development rooms closed stages 1–3, and stage 4 got close. **Every room needed some human intervention.** No clean autonomous 4-stage run exists.
- **Known risks from his traces:**
  - The slowest stage-3 call was 836 ms against the 1 s limit.
  - A stage-4 build was rejected at 1.15 s.
  - The stage-4 empty-plan fallback is unmeasured.
- **His offline research** (stage-1 simulator only): evolutionary weight search gained most; an oracle-imitation approach gained less. It cannot ship.
- **Irem's decision:** do not benchmark against Ata's factory. Judge our results on outcome efficiency only (design §10.9).

## Decisions made this session (with reasons)

1. **The offline RL/optimizer lab is shelved** (ADR-001). A devil's-advocate review estimated its value at about 0.2–0.5 rubric points: offline results can't ship, the score is capped, and 2 reps per variant can't separate mandates. The research is reused as cited justification in `FACTORY.md`.
2. **Five seats mapped to the four layers of a spec** (ADR-002/003): contract, constraints, objective, experience.

   | Seat | Model | Role |
   |---|---|---|
   | Conductor | `opencode-go/deepseek-v4-pro` | Ledger and records; writes no code |
   | Builder | `opencode-go/deepseek-v4.1-flash` | Sole writer of the service |
   | Optimizer | `opencode-go/deepseek-v4.1-flash` | Policy module only; train instances only |
   | Verifier | `opencode-go/deepseek-v4-pro` | Spec-first acceptance list; black-box and UI checks |
   | Evaluator | `opencode-go/deepseek-v4.1-flash` | Decision model; independent reference policy; held-out instances; objective, audit and latency gates |

   The main reason for the Evaluator: optimizers game scorers they can see [B13], [A9], [B20], [B16].
3. **Objective mode.** In ASSIGN, the Conductor states `Objective: yes|no` for the current spec.
   - With no objective, the Optimizer becomes a second module author and does performance work, and the Evaluator becomes a constraint verifier.
   - A single decider keeps the seats from splitting the protocol.
4. **Anytime delivery** (ADR-006). The reference policy ships first, behind a config switch. An optimized policy replaces it only on an Evaluator PASS.
5. **Reference policy written twice on purpose.** The Builder writes it in the service and the Evaluator writes it privately. Agreement on the same instances acts as a differential check.
6. **Records:**
   - The first line is `<VERB> stage=<N> sha=<40hex|none>`. Verbs: ASSIGN, CONTRACT, BUILD, ACCEPT, REJECT, PASS, FAIL, CLOSE, BLOCKED.
   - The second line carries `@[[agent-uuid]]` mentions.
   - Only `factory5/handoff.py` posts records. The Conductor alone writes `factory/ledger-<N>.md` in the result repo.
   - This is deliberately lighter than Ata's `advance.py` (ADR-005).
7. **Time boxes:** CONTRACT 20 min, optimization 45 min, stall nudge 15 min, stage budget 2 h, fix rounds ≤ 2 per stage (shared across REJECT and FAIL).
8. **Isolation is instruction-level only:** private dirs under `band-work/private/<seat>/`. `FACTORY.md` must state this limitation.
9. **Genericity test** (ADR-008): "Cachet", a synthetic two-stage cache-service problem with an embedded objective (miss cost) and its own simulator. It runs before an Exposure stage 1–2 rehearsal.
10. **Setup is scripted with the Band CLI** (ADR-009).

## Verified environment facts

- **Python:** `/usr/local/bin/python3.12` exists. The default `python3` is 3.15.
- **Docker:** 29.3.0.
- **OpenCode v2.5.1:** at `~/.opencode/bin/opencode` (**not on PATH**). It is logged in with an OpenCode Go subscription. Models include `opencode-go/deepseek-v4.1-flash`, `deepseek-v4.1-flash-fast`, `deepseek-v4-pro`, `claude-haiku-5-5` and `glm-5.4`. A smoke test with deepseek-v4.1-flash answered "PONG". Ata's rooms used OpenCode 1.19.6, so note the version difference.
- **Band 0.6.3:** `band preflight` passes and the daemon is running. Useful commands:
  - `band agent create --transport opencode --runtime-model <id> --runtime-effort <lvl> --name <Seat> --cwd <dir>`
  - `band agent instructions set|show|clear` (check `set --help` for flags)
  - `band team create <NAME> --agent <uuid>… [--guidelines-file]` and `band team add --room <id> <TEAM>`
  - `band send <room> --body-file <f>` (the temp file must be mode 0600 with one link)
  - `band room messages <room> --type text --json [--cursor C]` returns `{messages, has_more, next_cursor}`. Each message has `inserted_at`, `sender_type`, `sender_id`, `message_type`, `content` and `mention_names`.
  - A mention in content is written `@[[<agent-uuid>]]`.
  - `band status --json` returns the peer identity.
- **Not yet verified, so Task 7 must check:**
  - a seat's `band send` carries that seat's identity;
  - tagged seats wake;
  - the OpenCode question tool can be disabled. Ata used a launcher for this.

## Rejected or deferred

- Comparing factories head to head: rejected by Irem.
- The factory freeze and the choice of judged-run factory: to be agreed with Ata later. Irem explicitly did not want to discuss the freeze tonight.
- Haiku as a proxy for experiment 2: moot, since the lab is shelved.

## Next steps

1. When Irem says go, execute the plan with subagent-driven development: tasks 1–6 by Sonnet implementer plus Sonnet reviewer, then a whole-branch review.
2. Task 7 together with Irem, because room creation happens in Band Desktop on her screen:
   - setup dry run, then the real run;
   - a smoke record in a scratch room;
   - then the Cachet rehearsal per `factory5/RUNBOOK.md`;
   - then an Exposure stage 1–2 rehearsal in a fresh room and repo.
3. Fill `factory5/FACTORY.md` with the measured numbers from `metrics.py`.
4. **Before 21 December:** agree with Ata which factory makes the judged run. Use a fresh room, fresh repo and empty memory. Then:
   - download `room.json`;
   - `usage.json`, and report OpenCode spend manually;
   - `harness check` on a fresh clone;
   - video and presentation.

## Memory and records

- **Claude Code memory** (`~/.claude/projects/-Users-iremoztimur-Projects-dark-factory-hackathon-2026/memory/`):
  - `participant-guide-north-star`
  - `rl-pipeline-direction`

  The second one still describes the lab as the direction. Update it: the lab is shelved, and the five-seat factory is the direction.
- **Notion (IREM.OS):**
  - Project "Starfield Dark Factory hackathon": https://app.notion.com/p/438b9e26bd45817194dfd6a9ac6ccffb
  - Session record: https://app.notion.com/p/438b9e26bd4581339f05ee3fdd0447c4 (Session ID `6d450d54-68cf-4fff-8e3a-581f1d523a66`)
- **Still open:** Irem has not answered whether to enable automatic session capture for this folder (`python3 ~/.claude/irem-os/memory.py enable "Starfield Dark Factory hackathon"`). Ask once.
