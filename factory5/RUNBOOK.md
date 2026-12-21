# Rehearsal runbook

Run from the repository root. `<WORKSPACE>` is the folder that will hold `band-work/`; `<RESULT>` is `<WORKSPACE>/band-work/result`; `<ROOM>` is the room id; `<KICKOFF>` is the kickoff checkout (default `<WORKSPACE>/starfield-buildathon-2026`).

1. Run the unit tests (they include the mandate vocabulary check):
   `(cd factory5 && /usr/local/bin/python3.12 -m unittest -v)`, so you stay in the repository root. The vocabulary test needs `../starfield-buildathon-2026` (the kickoff checkout) next to the repository. `tests/test_sandbox.py` probes the seat sandbox on this Mac; `FACTORY5_LIVE=1` adds one model call through it. Stop if any fail.
   The harness venv is done: `<KICKOFF>/.venv` holds the harness requirements and Chromium. Seats can read it but not write it. The launcher names its Python to every seat as `FACTORY5_BROWSER` when `<KICKOFF>/.venv/bin/python` exists. Run the tests once with `FACTORY5_CHROMIUM=1` before a rehearsal, so the headless Chromium test runs instead of being skipped.
   Then work through "Before a run: hygiene" below.
2. Run `sh factory5/setup.sh <WORKSPACE> [<KICKOFF>]` on a fresh `<WORKSPACE>`. It refuses if `factory5/seats.json` exists, if `/usr/bin/sandbox-exec` or OpenCode (`~/.opencode/bin/opencode`, or `FACTORY5_OPENCODE`) is missing, if a workspace path is a symlink, or if a seat already has state there (a reused workspace). It copies your OpenCode login into each seat's private state (and removes those copies if a later step fails) and registers each seat to start through `factory5/sandbox/seat`, without Docker unless `FACTORY5_DOCKER=1`. If a step fails: delete the created agents in Band Desktop, remove `seats.json`, rerun.
3. In Band Desktop, for each of the five seats: grant room-text-history read access and peer messaging. Do **not** grant `files_outside_workspace`: the sandbox bounds which files a seat reaches, and the grant would likely let a seat push any file you own into a room through the unconfined Band daemon. Grant it only if a seat reports a permission prompt. Open a normal terminal (not an agent session) and run `band agent access show --as <handle>` for each seat: it lists every grant with its value. Turn a grant on with `band agent access set --as <handle> --grant <name>=on` (`--chats all` widens chat access). If the command is refused, set the grant on the agent's page in Band Desktop instead. Set no git author: the launcher gives each seat its own (`Builder <builder@factory5.invalid>` and so on), so every commit names its seat.
4. Create a room in Band Desktop. Run `band team add --room <ROOM> "Five-seat factory"`. Find the room id with `band room list`. The `"room"` field of `factory5/seats.json` is for your own record (the tools take `--room`).
5. `setup.sh` already created the result repo. Check, before the dispatch: `git clone -q <RESULT> <TMP>/check && git -C <TMP>/check log --oneline` shows exactly one commit.
6. Fill a COPY of `factory5/TASK.md` (`{WORKSPACE}`, `{KIT}` = absolute path of `factory5`, `{SPEC_DIR}`, `{RESULT}`, `{STAGES}`, `{ROOM}`, `{CHECKS}`, `{SIMULATOR}`, `{SCORING}`) and send it once, as a single message. Start it with the Conductor's handle from `seats.json` (the real handle makes Band store the `@[[id]]` mention). `{CHECKS}` is the exact stage checks: Cachet: `{SPEC_DIR}/../sample_test.py` (sample checks); Exposure: `cd <KICKOFF> && <KICKOFF>/.venv/bin/python -m harness run --track exposure --repo <RESULT> --stage <N> --out <WORKSPACE>/band-work/checks/<new folder>` (`harness` is not installed in the seats' directories; use a new folder per run).
   `{SIMULATOR}` is the simulator the track publishes, or `none`. Cachet: `{SPEC_DIR}/../sim.py`. Exposure: `<KICKOFF>/challenges/exposure/test/world_<N>.py, the simulator the judges use, run with <KICKOFF>/.venv/bin/python from that folder. world_<N>.make_quarter(seed) makes a quarter; if the module has PROFILES, pass each one as profile=. world_<N>.World(quarter, world_<N>.Http(url), <N>).play() plays it against a running service and returns the result with its loss. world_<N>.audit(world) then checks the service's records. held.py in that folder turns a loss and the starting policy's loss into a score. A full-size quarter takes about a minute; make_quarter also takes smaller deployments, advisories and days, which play in seconds.`
   `{SCORING}` states how the track scores a policy, or `the specification only`. Exposure, from the participant guide: `three held quarters per stage, from fresh seeds; a quarter defaults to 90 days and can run up to 180. A quarter scores 0 at the starting policy's loss and rises towards 100 at no loss. It scores 0 if it loses more than the starting policy, breaks a rule, answers any request after 1 second, or misreports what it was told.`
7. Hands off. Do not answer, nudge or edit anything in the room or the result repo until the Conductor's last `CLOSE` (the ledger shows `outcome: all stages closed`); that `CLOSE` is its final report and ends the run.
8. Read the outcome: `python3 factory5/metrics.py --room <ROOM>`.
9. Check the result on a fresh clone: `git clone <RESULT> <TMP>`, then `cd <KICKOFF> && <KICKOFF>/.venv/bin/python -m harness run ...` on the clone, isolated mode only. Never run `git` inside `<RESULT>` itself (hygiene item 2).
10. Repeat for the next problem, each in a fresh room and a fresh result repo (new `<WORKSPACE>`, delete the agents and `seats.json` first):
    - Cachet stages 1-2 first (`factory5/problems/cachet/spec`; checks: `sample_test.py`, `sim.py`) as the genericity test.
    - Then Exposure stages 1-2.

## Before a run: hygiene

1. **A seat can read the arguments and environment of every process you run** (macOS lets any process you own read them; the sandbox cannot stop it). So before starting seats: quit other Claude Code sessions and any MCP servers or shells that export tokens; restart `opencode serve --service` from a shell without `GITHUB_PERSONAL_ACCESS_TOKEN`; stop Ollama and other local servers for the run (a seat reaches any loopback service); rotate any token that was exposed while seats ran.
2. **Never run `git` inside `<RESULT>` while seats run, or before inspecting it.** A seat can plant `core.fsmonitor` or hooks that would run unconfined as you. Inspect a `git clone` of it instead, and run the harness on a clone in isolated mode only.
3. **A fresh `<WORKSPACE>` per run.** No reuse; `setup.sh` refuses a workspace that already holds seat state.
4. **Pull Docker images before the run,** outside the sandbox (Docker's credential store needs the keychain, which seats cannot reach).
5. **Docker is off for seats by default.** A run on a spec whose checks build an image needs `FACTORY5_DOCKER=1` at setup; otherwise no seat checks the image build, as happened in the Cachet run. The harness's isolated mode mounts two folders: the whole kickoff checkout (read-only) and the output folder of the check. A seat's own container could mount a shared folder writable, so give each run its own copy:
   - Before setup: `mkdir -p <WORKSPACE>/band-work/checks && cp -Rc <KICKOFF> <WORKSPACE>/starfield-buildathon-2026`. `setup.sh <WORKSPACE>` uses that copy by default. Point `{SPEC_DIR}` and `{CHECKS}` at it.
   - Docker Desktop → Settings → Resources → File sharing: only `<WORKSPACE>/starfield-buildathon-2026` and `<WORKSPACE>/band-work/checks`, then Apply & restart. Never share `band-work` itself: a container could read every seat's private folder.
   - After setup, mounting `<WORKSPACE>/band-work/private` with `docker run -v` must fail.
   - Run the final check yourself with the original `<KICKOFF>`, never with the copy: a seat could have changed it.
   - Build the runner image once before the run: `docker build -t df-harness-runner -f <KICKOFF>/harness/Dockerfile <KICKOFF>/harness`.

## Seats run in a sandbox

Band starts each seat as `factory5/sandbox/seat --no-docker <seat> <WORKSPACE> <KICKOFF> acp` (`--docker` with `FACTORY5_DOCKER=1`), which runs OpenCode under `sandbox-exec` with `factory5/sandbox/profile.sb` (deny by default).

- **Confined:** a seat reads system paths, the kit, `<KICKOFF>` and its own private folder; it writes `band-work/` (never another seat's private folder, and the `private/` folder itself cannot be renamed), regular files directly in `/tmp` (no listing, no folders) and its own state (`band-work/private/<seat>/.seat`: its own OpenCode database, config and temp). Your home-folder files (`~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.config/gh`, `~/Library`, shell history, your OpenCode database), user preferences, other repositories, your terminals (`/dev/ttys*`), the ssh agent and every other Unix socket except Band's, launchd jobs, AppleEvents, the keychain and the pasteboard are refused. The launcher starts the seat with a clean environment (only `HOME`, `USER`, `LANG`, a fixed `PATH`, the seat's own state folders, OpenCode settings and Band's `JAM_*` variables), refuses symlinks in the seat's folders, and denies the OpenCode question tool.
- **Not confined:** the arguments and environment of your other processes (hygiene item 1). Outbound network is open (the model API; Seatbelt cannot filter domains), so loopback services you run are reachable; listening is not confined either (a seat can open a port). Each seat can read its copy of the OpenCode login. The Band socket is open: a seat can do anything its Band agent can, including the Human API (`band room ...`). A seat can plant git config or hooks in `<RESULT>` (hygiene item 2). `sandbox-exec` is deprecated by Apple.
- **Docker** is off unless `FACTORY5_DOCKER=1` at setup (the seats start with `--docker`); see hygiene item 5. To relax another rule, edit `profile.sb` and rerun `tests/test_sandbox.py`.
- **Unsafe opt-out:** `FACTORY5_NO_SANDBOX=1 sh factory5/setup.sh ...` registers unconfined seats.
- **If a seat misbehaves**, look for denials: `log show --last 10m --style compact --predicate 'sender == "Sandbox"' | grep -v -e imagent -e studentd`. Band's own `band runtime sandbox-support` is about Docker Sandboxes (`sbx`), which this factory does not use.

## Observe in the first live room

Record each fact as seen or not seen (issues: #7 live smoke test, #10 read access, #12 stalls, #13 cut list).

- [ ] Does the Verifier describe what its screenshots show? Read its `ACCEPT` or `REJECT` for a description of the screenshots it took.
- [ ] Do tagged seats wake? After step 6, look for the Conductor's `ASSIGN` record: `band room messages <ROOM> --type text --json`. (#7)
- [ ] Does `band send` from a seat carry that seat's identity? Check `sender_id` on a seat's record in the same output against its id in `seats.json`. (#7)
- [ ] Is the OpenCode question tool unavailable? Look in the seat's session log for any question to the human; none may appear. (#7)
- [ ] Real shape of `band room messages <ROOM> --type text --json`: top-level keys (`messages`, `has_more`, `next_cursor`), message keys (`sender_id`, `content`, `inserted_at`), the `inserted_at` format, and ordering. Compare with `BandTransport.history` in `factory5/handoff.py`. (#10)
- [ ] `band inbox --wait`: what it returns, whether it acks, and the id field name of `--json-lines`. Run it in a seat's clone and compare with `handoff.py wait`. (#12)
- [ ] OpenCode shell tool timeout versus the 100 s default of `handoff.py wait`. Look for a killed `wait` call in the Conductor's log. (#12)
- [x] Real keys of `band agent create --json` (Band 0.6.3): `created.peer.agent_id` and `created.peer.handle`; `setup.sh` reads them (#7).
- [ ] Does Band start the seat through `--spawn-command` with the spawn args in order, and does ACP work through the launcher? `ps -o pid,command | grep sandbox/seat` while a seat runs; the seat answers in the room. (#7)
- [ ] Does Band's runtime tooling (its MCP server, `band send` with a `/tmp` body file, `handoff.py`) work inside the sandbox? Check the Sandbox denials (above) after the first `ASSIGN`. (#7)
- [ ] Does Band set `OPENCODE_CONFIG_CONTENT` itself? If so the launcher's question-tool deny is not applied. (#7)
- [ ] Does Band's spawn environment work with the clean-env launcher? The seat finds `band` (fixed `PATH`, `HOME`) and Band's `JAM_*` variables reach it. (#7)
- [ ] Is the question tool denied? No seat shows a question to the human. (#7)
- [ ] Did any seat hit a Band permission prompt (for example files outside the workspace)? Grant that one only if so. (#7)
- [ ] Does the harness run from a seat with `<KICKOFF>` read-only (no writes into the checkout), and does its isolated mode work with `FACTORY5_DOCKER=1` and file sharing limited as in hygiene item 5? (#7)
- [ ] Forced stall (rehearsal only; never in the submitted run): after the Optimizer's `CONTRACT`, kill the Optimizer. Does the stage still close without a human (`NUDGED` then `CLOSE` in the room)? (#12)
- [ ] Do mentions work in both directions? Download the room as `room.json` into a copy of the result repo and run `<KICKOFF>/.venv/bin/python -m harness check <RESULT-COPY> --track exposure`; it reports whether two seats exchanged `@handle` messages both ways. (#7)
- [ ] Does the Conductor's long turn survive, or is it compacted? Check whether it still reads the ledger and resumes after a compaction notice in its log. (#12)

## Fault injection in the first rehearsals

Rehearsal only, never in the submitted run. Each line: inject, observe, and add handling only if it breaks the factory.

1. Put a `band` wrapper that runs `sleep 600` on one seat's PATH for one post. Does the OpenCode shell kill it? Does the seat resend?
2. Compare a record's `inserted_at` with the poster's `date -u`. Clock skew over 5 s, or a false `RECORDED`?
3. The Verifier posts its `CONTRACT` after the first `BUILD`. Does it still give a verdict?
4. A seat posts the same `STUCK` twice. Does the Conductor answer twice, or loop?
5. Revoke the Conductor's room-history grant for one loop. What happens on `next` exit 2?
6. Measure `ASSIGN` to `CONTRACT` per seat. Act only if it is over 20 min.
7. Run the Verifier's and the Evaluator's checks on one `BUILD` at the same time. A latency `FAIL` that passes on rerun justifies handling.
8. Inject a `STUCK` and check that `wait` prints it (the Conductor's inbox scope is per working directory).
9. Kill the Optimizer after `CONTRACT` (listed above; rehearsal only).

## Fresh conversations between stages
After each `CLOSE` the Conductor runs `handoff.py fresh`, which gives the four peers a new conversation (ADR-035). Each peer resumes from the ledger and its own `band-work/private/<seat>/notes.md`. `setup.sh` grants the Conductor delegation over the peers. If a workspace was set up before that, grant it once by hand: `band agent delegation grant --as <conductor handle> factory5-<seat>` for builder, optimizer, verifier and evaluator. A failed `fresh` line in the ledger means that seat kept its old conversation; the run goes on.

## When the run ends

You do this, not the seats. OpenCode records tokens and times by itself while a seat works, so nothing extra runs during the run.

1. **Before the dispatch:** note the OpenCode Go usage page (time, spend, percentage) and take a screenshot. Use that account for nothing else until the run ends.
2. **After the last `CLOSE`:** note the same page again. The difference is the run's spend. OpenCode itself records a cost of 0 on this plan.
3. Stop the seats. Keep `<WORKSPACE>/band-work/private`: it is the only record of the seats' tokens. Never publish it: it holds copies of your login.
4. `python3 factory5/seat_usage.py <WORKSPACE>` prints model, tokens and active time per seat. Paste it into `FACTORY.md`, section 8, and add the spend.
5. `cd <KICKOFF> && .venv/bin/python -m harness usage <WORKSPACE> --out <RESULT-CLONE>/usage.json`. OpenCode seats do not appear in it; commit it anyway. It lists the sessions it counted: leave out your own with `--exclude <session id>`. The file holds the full path of the workspace, including your macOS user name.
6. Download the room as `room.json`. Pick one handoff and fill "One handoff, start to finish" in `FACTORY.md`: time, from and to, sha, what was checked, result. Use it in the presentation and the video too.

## Submission (after the judged run)

- The result repo root needs `README.md`, `FACTORY.md`, `mandates/` (the repo templates with placeholders, not the rendered copies), `room.json` and `usage.json`.
- Copy the kit docs into the result repo, or turn `FACTORY.md`'s relative links into absolute GitHub URLs.
- The guide says to write `README.md` and `FACTORY.md` yourself; Irem owns the final text.
- Run `<KICKOFF>/.venv/bin/python -m harness check <RESULT-CLONE> --track exposure` on a fresh `git clone` of the result before submitting (never `git` inside `<RESULT>` itself).
