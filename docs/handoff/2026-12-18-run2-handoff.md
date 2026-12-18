# Session handoff: after run2, before run3 (18 December 2026)

Branch `irem`, pushed. Tests: `cd factory5 && /usr/local/bin/python3.12 -m unittest` gives 202 OK, 2 skipped. Read this first, then `docs/superpowers/specs/2026-12-18-optimizer-and-stage-flow-design.md`.

## What this session built (all pushed)
- ADR-036 (#14): the Builder posts `BUILD` on the reference as soon as its checks pass; `next_action` no longer holds the Builder's stall nudge for 45 min.
- ADR-037 (#15): bounded Evaluator measurement: 2 instances per variant plus latency in at most 10 min, then 10-min chunks with a ledger sha check, every command under 10 min.
- ADR-038 (#17): the Optimizer measures headroom first and picks a method by the decision's shape (generic, research-backed).
- ADR-039: the Optimizer runs `deepseek-v4.1-flash`; all five seats share one model.
- `tools/compare/score.py` and #19: the shared comparison table with Ata (shared private seeds, one starting-policy build, `held.quarter_score`). Ata is tagged; waiting for his answer on the procedure, his external reference and who draws the seeds.
- Research: `docs/research/2026-12-18-optimizer-method-discovery.md` (method discovery, plus the #16 load-check addendum).
- Issues: closed #7, #10, #12, #13. Open: #8 (epic), #14, #15, #17 (built, not yet proven live), #16 (latency, watch item only), #18 (whole-body delivery confirmation), #19 (comparison table), #20 (run2 setup failures).
- Decision: Irem's `irem` and Ata's `Ata` architectures go on in parallel; the best autonomous result on the #19 table makes the judged run.

## Run2: what happened (exposure-run2, room exposure-4)
Workspace `/Users/iremoztimur/Projects/dark-factory-hackathon-2026/exposure-run2`. The dispatch names room id `92709c00-f7d7-4c01-8d2c-26f205a9c3e4`, but `watch.sh` got 404 on it; the room's real id was not confirmed. Agents are stopped. Keep the folder for analysis.

Timeline (local time, UTC+3):
| Time | Event |
|---|---|
| 18:25 | Conductor opened stage 1 and posted `ASSIGN` |
| 18:29-18:30 | Builder, Evaluator and Optimizer posted `CONTRACT` |
| **18:40** | **Builder `BUILD` on the reference (`358c3af`)**: 15 min after `ASSIGN`. In run1 the first `BUILD` came after 51 min. ADR-036 works. |
| 18:49 | Verifier `CONTRACT`, 24 min after `ASSIGN` (over its 20-min box) |
| 18:59 | **Verifier `REJECT` on a real defect**: plan carry-out written but never called (`service.py:731`). Conductor sent fix round 1 to the Builder. |
| 18:59 | **Optimizer `HANDOFF`** (`446d507`), 29 min after its `CONTRACT` (run1: 44 min) |
| 19:01 | Builder `BUILD` `4fa5714` with the optimized policy. Its commit message does not mention the REJECT fix. |
| ~19:05 | Evaluator's measurement container was killed by the operator's Docker restart; the agents were then stopped |

The factory side looked healthy: the first `BUILD` was early, the Verifier caught a bug the shipped checks pass, and the Optimizer handed off inside its box. Stage 1 did not close because of the operator-side problems below.

## Run2: what cost time (all operator side, tracked in #20)
1. **`setup.sh` left a half-done setup.** The previous run's team `Five-seat factory` was still saved. `band team create` failed, and the cleanup trap deleted every seat's OpenCode login copy. The agents, `seats.json` and mandates already existed, and the Conductor delegation step never ran. Result: "runtime startup failed on conductor". Repaired by hand: re-copied the logins (`opencode auth export | ... auth import --standalone`), granted delegation, recreated the team with `--agent` ids.
2. **Docker shared a deleted folder.** The kickoff copy was deleted and recreated after file sharing was set. Docker Desktop kept the old folder, so inside containers `/work` was empty, and every isolated check failed with `Directory '/work/challenges/exposure/test' not found` while host mode passed. The pre-run check only ran `echo`, so it missed this. A Docker Desktop restart fixed it, and killed the Evaluator's running measurement.
3. **Stopped agents do not wake on a mention.** After `band stop --all` the dispatch reached nobody ("No active session").
4. **Restarting agents in a room that already held a dispatch** made the Builder act before the Conductor.
5. **Room id.** The dispatch's room id could not be read by `watch.sh` (404). Take the id by hand from `band room list` and test it with `band room messages` before sending.
6. **`opencode serve --service`** (127.0.0.1:49374, no credentials) respawns after `pkill`. Its source was not found: no LaunchAgent names it.
7. Claude Code lost Band access after a restart (`Band access on this computer does not allow this command`). The operator runs every `band` command in Terminal.app.
8. The interrupted first dispatch (exposure-2) and the Optimizer model switch forced a full reset of agents and workspace.

## Run3: do it in this order
Use a **new workspace path** (`exposure-run3`) so nothing shared is ever recreated.

1. **Code first (#20):** make `setup.sh` refuse before creating anything when a team named `Five-seat factory` exists, and never delete login copies once agents exist. Add a test. Optionally #18.
2. **Clean up run2 (operator, Terminal.app):** `band stop --all`, then `band rm --as <handle> --agent-id <id>` for each seat in `factory5/seats.json`, then `band team list` and `band team delete <id>`, then `mv factory5/seats.json exposure-run2/seats-run2.json`. `band reconcile` must print `(no peers)` and `band team list` `(no teams)`.
3. **Workspace:** `mkdir -p exposure-run3/band-work/checks && cp -Rc starfield-buildathon-2026 exposure-run3/starfield-buildathon-2026`, then fill `TASK-exposure-FILL-ME.md` for run3 from run2's copy (`sed 's|exposure-run2|exposure-run3|g'`).
4. **Docker, after the folders exist:** File sharing must list only `exposure-run3/band-work/checks` and `exposure-run3/starfield-buildathon-2026`. Apply & restart. Check contents, not only reachability:
   - `docker run --rm -v <W>/starfield-buildathon-2026:/work:ro python:3.12-slim ls /work/challenges/exposure/test` lists files.
   - Mounting `/tmp`, `/private/var` and `<W>/band-work/private` fails.
5. **Setup:** `FACTORY5_DOCKER=1 sh factory5/setup.sh <W>`. It must end with "Setup done" and no error. Then check:
   - every `band-work/private/<seat>/.seat/data/opencode/opencode.db` has one `credential` row;
   - `band agent delegation list --as iremoztimur07/conductor` shows four ids;
   - `band team list` shows one team with 5 members.
6. **Room:** create it in Band Desktop, copy its id by hand from `band room list`, run `band team add --room <id> "Five-seat factory"` and `band room participants <id>` (you and five agents), and check `band room messages <id> --type text --json` answers without 404.
7. **Wake order, before any dispatch:** `band list` must show all five `running=true`. If any agent is stopped, `band restart --as <handle>` it now, while the room is still empty. Then `python3 factory5/handoff.py fresh --room <id>` prints four `fresh` lines.
8. Fill the dispatch: `sed "s|{ROOM}|<id>|" <W>/TASK-exposure-FILL-ME.md > <W>/TASK-exposure-READY.md`.
9. OpenCode Go usage screenshot. Close Claude Code. `pkill -f "opencode serve --service"`, then the `lsof` and token checks print nothing.
10. Paste the dispatch, replace the first line with a picked `@Conductor` mention, send once, and write nothing more. `sh factory5/watch.sh <id>`.
11. After the run: OpenCode Go screenshot, `band stop --all`, `docker ps`, `metrics.py`, `seat_usage.py`, then score with `tools/compare/score.py` once the #19 key exists.

Watch for in run3: first `BUILD` within about 15-20 min, Evaluator's first verdict within about 10-15 min of a `BUILD`, Optimizer `HANDOFF` by 45 min, Verifier `CONTRACT` inside 20 min (it was late in run2), and whether the `BUILD` after a `FIX` really carries the fix.

## Standing rules
- The operator runs Band and OpenCode; the user runs `band` commands in Terminal.app.
- Never touch `factory5/seats.json` or `band-work*/` results except through the steps above.
- Mandates stay generic; factory stays minimal until a live run shows a need (#16 is a watch item).
- Reply to the user in Turkish; write documents in English; conventional small commits; push when the user asks (this session pushed `irem`).
