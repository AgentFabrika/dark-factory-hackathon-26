# Rehearsal runbook

Run from the repository root. `<WORKSPACE>` is the folder that will hold `band-work/`; `<RESULT>` is `<WORKSPACE>/band-work/result`; `<ROOM>` is the room id.

1. Run the unit tests (they include the mandate vocabulary check):
   `cd factory5 && /usr/local/bin/python3.12 -m unittest -v`. Stop if any fail.
2. Run `sh factory5/setup.sh <WORKSPACE>`. It refuses if `factory5/seats.json` exists. If a step fails: delete the created agents in Band Desktop, remove `seats.json`, rerun.
3. In Band Desktop, for each of the five seats: grant room-text-history read access and peer messaging (not settable from the CLI), and set a separate git author identity.
4. Create a room in Band Desktop. Run `band team add --room <ROOM> "Five-seat factory"`. Write the room id into the `"room"` field of `factory5/seats.json`.
5. `setup.sh` already created the result repo. Check: `git -C <RESULT> log --oneline` shows exactly one commit.
6. Fill a COPY of `factory5/TASK.md` (`{WORKSPACE}`, `{KIT}` = absolute path of `factory5`, `{SPEC_DIR}`, `{RESULT}`, `{STAGES}`, `{ROOM}`, `{CHECKS}`) and send it once, as a single message. Start it with the Conductor's handle from `seats.json` (the real handle makes Band store the `@[[id]]` mention). `{CHECKS}` is the exact stage checks: Cachet: `{SPEC_DIR}/../sim.py` (the simulator) and `{SPEC_DIR}/../sample_test.py` (sample checks); Exposure: `python -m harness run --track exposure --repo <RESULT> --stage <N> --out <OUT>` (`<OUT>`: a new folder per run).
7. Hands off. Do not answer, nudge or edit anything in the room or the result repo until the Conductor's last `CLOSE` (the ledger shows `outcome: all stages closed`); that `CLOSE` is its final report and ends the run.
8. Read the outcome: `python3 factory5/metrics.py --room <ROOM>`.
9. Check the result on a fresh clone: `git clone <RESULT> <TMP>`, then `harness run` on it (isolated mode where it applies).
10. Repeat for the next problem, each in a fresh room and a fresh result repo (new `<WORKSPACE>`, delete the agents and `seats.json` first):
    - Cachet stages 1-2 first (`factory5/problems/cachet/spec`; checks: `sample_test.py`, `sim.py`) as the genericity test.
    - Then Exposure stages 1-2.

## Observe in the first live room

Record each fact as seen or not seen (issues: #7 live smoke test, #10 read access, #12 stalls, #13 cut list).

- [ ] Do tagged seats wake? After step 6, look for the Conductor's `ASSIGN` record: `band room messages <ROOM> --type text --json`. (#7)
- [ ] Does `band send` from a seat carry that seat's identity? Check `sender_id` on a seat's record in the same output against its id in `seats.json`. (#7)
- [ ] Is the OpenCode question tool unavailable? Look in the seat's session log for any question to the human; none may appear. (#7)
- [ ] Real shape of `band room messages <ROOM> --type text --json`: top-level keys (`messages`, `has_more`, `next_cursor`), message keys (`sender_id`, `content`, `inserted_at`), the `inserted_at` format, and ordering. Compare with `BandTransport.history` in `factory5/handoff.py`. (#10)
- [ ] `band inbox --wait`: what it returns, whether it acks, and the id field name of `--json-lines`. Run it in a seat's clone and compare with `handoff.py wait`. (#12)
- [ ] OpenCode shell tool timeout versus the 100 s default of `handoff.py wait`. Look for a killed `wait` call in the Conductor's log. (#12)
- [ ] Real keys of `band agent create --json`: `setup.sh` prints that JSON only on failure, so read it from the failure output (or run `band agent create ... --json` once by hand). (#7)
- [ ] Forced stall (rehearsal only; never in the submitted run): after the Optimizer's `CONTRACT`, kill the Optimizer. Does the stage still close without a human (`NUDGED` then `CLOSE` in the room)? (#12)
- [ ] Do mentions work in both directions? Download the room as `room.json` into a copy of the result repo and run `python -m harness check <RESULT-COPY> --track exposure`; it reports whether two seats exchanged `@handle` messages both ways. (#7)
- [ ] Does the Conductor's long turn survive, or is it compacted? Check whether it still reads the ledger and resumes after a compaction notice in its log. (#12)
