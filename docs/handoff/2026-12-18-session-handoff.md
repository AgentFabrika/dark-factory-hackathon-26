# Session handoff, 18 December 2026

Branch `irem`, local only, nothing pushed. HEAD `ef5c684`. Tests: `cd factory5 && /usr/local/bin/python3.12 -m unittest` gives 202 OK, 2 skipped.

## Commits this session (after `0511e9c`)
- `68823d6` docs(runbook): share a disposable kickoff copy with Docker (isolated mode mounts the whole kickoff and the `--out` folder).
- `1117729` fix(mandates): long check runs pass `timeout: 3600000` to the shell tool (ADR-034). **Partly wrong, see problem 2.**
- `ef5c684` feat(factory): a fresh conversation for each peer at every stage (ADR-035): `handoff.py fresh` (Conductor runs it after `CLOSE`, before `ASSIGN`; uses `band sessions --json` and `band runtime new-conversation`), ground rule 1 now reads the ledger then `band-work/private/<seat>/notes.md` (from `notes-template.md`), updated before each record; `setup.sh` grants the Conductor delegation over the four peers; `tests/test_fresh.py`.

## Live run: exposure-run1 (18 Dec, stopped by the operator)
- Workspace `/Users/iremoztimur/Projects/dark-factory-hackathon-2026/exposure-run1` (disposable kickoff copy inside it), room `d4904dd2-26e5-4785-bf09-567b7cb706d5`, four-stage dispatch in `exposure-run1/TASK-exposure-READY.md`, Turkish operator guide `exposure-run1/EXPOSURE-RUN-TR.md`.
- Docker file sharing: only `exposure-run1/starfield-buildathon-2026` and `exposure-run1/band-work/checks` (plus `/private`, `/tmp` if the operator has not removed them yet).
- Stage 1 never closed. Copies of the seat databases for analysis: `/private/tmp/claude-501/-Users-iremoztimur-Projects-dark-factory-hackathon-2026/19a29118-2891-4d71-a225-b5313e3972b7/scratchpad/run1-dbs/` (scratch, may be cleared). Originals stay in `exposure-run1/band-work/private/<seat>/.seat/data/opencode/opencode.db`.
- Timeline (UTC): dispatch 11:12, ASSIGN 11:14, four CONTRACTs by 11:20. Builder's reference passed shipped checks 8/8 at 11:28, then waited. Optimizer HANDOFF 12:03 (44 of 45 min). BUILD 12:05, REJECT 12:12 (50 concurrent scans over 1 s), FIX, BUILD 12:20, ACCEPT 12:22. Evaluator measured the rejected sha from 12:06 in one blocking command (7 of 10 paired quarters by 13:00, about 7.5 min each). Nudge 12:38. Operator stopped at 13:00. Leftover Evaluator process and container were removed by hand (`band stop` does not kill seat children).
- Good: the Optimizer's policy lost 40-65% less than the Evaluator's own reference policy on 7 held-out quarters. The REJECT/FIX/ACCEPT loop took 17 min.

## Root causes found (systematic debug), fixes proposed, NOT built yet
1. **Serialized start (about 35 min idle).** The Builder mandate waits for the HANDOFF or 45 min before its first BUILD. `next_action` already refuses to close without the latest HANDOFF (ADR-011), so the prose wait is redundant. Fix: the Builder posts BUILD on the reference as soon as checks pass; the Verifier and Evaluator judge it while the Optimizer works; the HANDOFF gives a second BUILD.
2. **Evaluator measurement unbounded, slow, uninterruptible.** It estimated 5 min, it took about 75 min. One foreground command could not see the new BUILD or the nudge. ADR-034's 1-hour timeout made that possible. Fix (generic mandate rules): cascade (first 2 quarters plus a latency check, at most 10 min; clear loss means FAIL now); each command at most 10 min (`timeout: 600000`); check the ledger's current sha before each chunk and drop stale work. Keep `timeout: 3600000` only for the shipped harness checks (a stage-3 suite takes 800-900 s).
3. **Band reaper (not a time loss).** `band logs` shows `reaper stopped owned runtime reason=idle` after about 10 idle minutes; on the next wake the session "could not be restored", so the Builder, Verifier and Evaluator restarted mid-stage with a 60k-char room dump. They resumed correctly from the ledger and notes. Cause of the failed restore is not logged. Leave as is for now.
4. **Visibility.** Band mirrors tool calls into the room (collapsed under "Working · N agents" in Band Desktop). `band logs --as iremoztimur07/<seat> -f` follows one seat. Optional: add a "current command and age" line per seat to `watch.sh`.

Open decisions for the user: approve 1 and 2 (then ADR-036/037, tests, fresh workspace); whether to lengthen the 45-min optimization box (the guide sets no time limit; time only breaks ties; stages 3-4 are 70% of the Exposure score); whether to add the `watch.sh` line.

## Other facts worth keeping
- The guide (`starfield-buildathon-2026/docs/participant-guide.md`): a folder counts if it passes at least half of every suite up to its number (held-back files weigh 3); the chain must be unbroken; passing the next whole suite claims nothing; Exposure score = 3 held quarters per folder, stage N weighs N/10, scaled by check pass rate (100% full, 50% zero). The 2-hour stage budget, 2 fix rounds and 45-min box are ours (ADR-006), not the event's.
- The dispatch now carries the guide's own sentence "Run one check at a time, since parallel checks overload the machine and time out."
- Context design (researched): reset over compaction (Anthropic long-running harness, Amp handoff, Ralph loop); observation masking does not fit (tool output is 2-7% of our context; reasoning 31-53%, written files 14-18%); Band echoes the Conductor's own ASSIGN parts back (about 38k tokens in Cachet). Deferred: ASSIGN by reference (path, line range, sha256).
- Before any new run: fresh workspace (or new agents), reinstall rendered mandates, `band agent delegation grant --as iremoztimur07/conductor factory5-<seat>` for the four peers if setup ran before `ef5c684`, run `python3 factory5/handoff.py fresh --room <ROOM>` once as a smoke test, close Claude Code before sending.
- Standing rules: commit locally, never push; never touch `factory5/seats.json` or `band-work*/` results; the operator runs Band and OpenCode, not agents; mandates stay generic; reply to the user in their language, write documents in English.
