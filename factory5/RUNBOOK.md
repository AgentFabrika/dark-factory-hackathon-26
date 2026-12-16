# Rehearsal runbook

Run from the repository root. `<WORKSPACE>` is the folder that will hold `band-work/`; `<RESULT>` is `<WORKSPACE>/band-work/result`; `<ROOM>` is the room id; `<KICKOFF>` is the kickoff checkout (default `<WORKSPACE>/starfield-buildathon-2026`).

1. Run the unit tests (they include the mandate vocabulary check):
   `(cd factory5 && /usr/local/bin/python3.12 -m unittest -v)`, so you stay in the repository root. The vocabulary test needs `../starfield-buildathon-2026` (the kickoff checkout) next to the repository. `tests/test_sandbox.py` probes the seat sandbox on this Mac; `FACTORY5_LIVE=1` adds one model call through it. Stop if any fail.
   Once, outside any seat, prepare the harness venv: `cd <KICKOFF> && /usr/local/bin/python3.12 -m venv .venv && .venv/bin/pip install -r harness/requirements.txt && .venv/bin/python -m playwright install chromium`. Seats can read it but not write it.
   Required, once: restrict Docker Desktop's file sharing (see "Seats run in a sandbox").
2. Run `sh factory5/setup.sh <WORKSPACE> [<KICKOFF>]`. It refuses if `factory5/seats.json` exists, or if `/usr/bin/sandbox-exec` or OpenCode (`~/.opencode/bin/opencode`, or `FACTORY5_OPENCODE`) is missing. It copies your OpenCode login into each seat's private state and registers each seat to start through `factory5/sandbox/seat`. If a step fails: delete the created agents in Band Desktop, remove `seats.json`, rerun.
3. In Band Desktop, for each of the five seats: grant room-text-history read access, peer messaging, and access to files outside the workspace (`<WORKSPACE>/band-work/private/` and the posting clones), so no seat meets an approval prompt (a seat may not ask the human). The sandbox, not this grant, bounds which files a seat can reach. Open a normal terminal (not an agent session) and run `band agent access show --as <handle>` for each seat: it lists every grant with its value. Turn a grant on with `band agent access set --as <handle> --grant <name>=on` (add `--yes` for an Advanced grant such as `files_outside_workspace`; `--chats all` widens chat access). If the command is refused, set the grant on the agent's page in Band Desktop instead. Confirm afterwards with `access show` that no grant is left on "ask". Set a separate git author per seat in Band Desktop. `--git-author-name` and `--git-author-email` exist only on `band agent create`, and `setup.sh` does not pass them; `band agent edit` cannot change them.
4. Create a room in Band Desktop. Run `band team add --room <ROOM> "Five-seat factory"`. Find the room id with `band room list`. The `"room"` field of `factory5/seats.json` is for your own record (the tools take `--room`).
5. `setup.sh` already created the result repo. Check: `git -C <RESULT> log --oneline` shows exactly one commit.
6. Fill a COPY of `factory5/TASK.md` (`{WORKSPACE}`, `{KIT}` = absolute path of `factory5`, `{SPEC_DIR}`, `{RESULT}`, `{STAGES}`, `{ROOM}`, `{CHECKS}`) and send it once, as a single message. Start it with the Conductor's handle from `seats.json` (the real handle makes Band store the `@[[id]]` mention). `{CHECKS}` is the exact stage checks: Cachet: `{SPEC_DIR}/../sim.py` (the simulator) and `{SPEC_DIR}/../sample_test.py` (sample checks); Exposure: `cd <KICKOFF> && <KICKOFF>/.venv/bin/python -m harness run --track exposure --repo <RESULT> --stage <N> --out <WORKSPACE>/band-work/checks/<new folder>` (`harness` is not installed in the seats' directories; use a new folder per run).
7. Hands off. Do not answer, nudge or edit anything in the room or the result repo until the Conductor's last `CLOSE` (the ledger shows `outcome: all stages closed`); that `CLOSE` is its final report and ends the run.
8. Read the outcome: `python3 factory5/metrics.py --room <ROOM>`.
9. Check the result on a fresh clone: `git clone <RESULT> <TMP>`, then `<KICKOFF>/.venv/bin/python -m harness run` on it (isolated mode where it applies).
10. Repeat for the next problem, each in a fresh room and a fresh result repo (new `<WORKSPACE>`, delete the agents and `seats.json` first):
    - Cachet stages 1-2 first (`factory5/problems/cachet/spec`; checks: `sample_test.py`, `sim.py`) as the genericity test.
    - Then Exposure stages 1-2.

## Seats run in a sandbox

Band starts each seat as `factory5/sandbox/seat <seat> <WORKSPACE> <KICKOFF> acp`, which runs OpenCode under `sandbox-exec` with `factory5/sandbox/profile.sb` (deny by default).

- **Confined:** a seat reads system paths, the kit, `<KICKOFF>` and its own private folder; it writes `band-work/` (never another seat's private folder), files directly in `/tmp` (no listing) and its own state (`band-work/private/<seat>/.seat`: its own OpenCode database, config and temp). Your home folder (`~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.config/gh`, `~/Library`, Documents, Desktop, Downloads, shell history, your OpenCode database), other repositories, the ssh agent, launchd jobs, AppleEvents, the keychain and the pasteboard are refused.
- **Not confined:** outbound network is open (the model API; Seatbelt cannot filter domains). Each seat can read its copy of the OpenCode login. The Band socket is open (a seat can do anything its Band agent can). Docker is open, because the harness's isolated mode needs it.
- **Required: restrict Docker file sharing.** A container can mount any folder Docker Desktop shares, which by default includes all of `/Users`. Docker Desktop → Settings → Resources → File sharing: remove `/Users`, `/Volumes`, `/private`, `/tmp` and `/var/folders`, add `<WORKSPACE>/band-work` and `<KICKOFF>`, then Apply & restart. Never test this by mounting your home folder.
- **Without Docker:** for a run that does not need it, run setup as `FACTORY5_NO_DOCKER=1 sh factory5/setup.sh ...` (the seats start with `--no-docker`). To relax another rule, edit `profile.sb` and rerun `tests/test_sandbox.py`.
- **Unsafe opt-out:** `FACTORY5_NO_SANDBOX=1 sh factory5/setup.sh ...` registers unconfined seats.
- **If a seat misbehaves**, look for denials: `log show --last 10m --style compact --predicate 'sender == "Sandbox"' | grep -v -e imagent -e studentd`. Band's own `band runtime sandbox-support` is about Docker Sandboxes (`sbx`), which this factory does not use.

## Observe in the first live room

Record each fact as seen or not seen (issues: #7 live smoke test, #10 read access, #12 stalls, #13 cut list).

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
- [ ] Does the harness run from a seat with `<KICKOFF>` read-only (no writes into the checkout), and does its isolated mode work with the restricted Docker file sharing? (#7)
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

## Submission (after the judged run)

- The result repo root needs `README.md`, `FACTORY.md`, `mandates/` (the repo templates with placeholders, not the rendered copies), `room.json` and `usage.json`.
- Copy the kit docs into the result repo, or turn `FACTORY.md`'s relative links into absolute GitHub URLs.
- The guide says to write `README.md` and `FACTORY.md` yourself; Irem owns the final text.
- Run `<KICKOFF>/.venv/bin/python -m harness check <RESULT> --track exposure` before submitting.
