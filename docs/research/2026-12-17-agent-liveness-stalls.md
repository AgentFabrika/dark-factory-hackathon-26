# Liveness in event-driven agent teams: the silent-stall problem

Researched 2026-12-17 for issue #12. Marks: V verified first-hand, S secondhand (search summary; the primary was not read in full), M from memory.

## Naming the problem

The factory hits a **liveness failure by premature quiescence**:
- every seat is passive (it has ended its turn);
- no message is in transit;
- yet the work is not done.

In the distributed-systems literature this is the state that termination-detection algorithms look for: "no process is enabled and there are no messages in the channels" (Dijkstra–Scholten 1980; Chandy–Misra) [F1]. When that state is reached before the goal, it is a communication deadlock.

Two variants show up in our protocol:
- **Lost wake-up.** The record that should wake the next seat was never sent: a seat died mid-turn, or a record went UNCONFIRMED. It may also have been addressed to a seat that does not act on it, such as CONTRACT, which was never sent to the Conductor.
- **Idle versus dead.** An observer cannot tell a seat that is waiting from one that died. Users report the same for Claude Code agent teams: the TeammateIdle hook "does NOT address the lead's inability to distinguish idle from dead" [F5].

In LLM agent work, Magentic-One calls the same symptom a **stall** [F2]. MAST classes it under coordination failures such as step repetition and lost termination [E3].

## How others solve it

| Family | How it works | Examples | Fit for a Band room |
|---|---|---|---|
| 1. Central driver loop | One orchestrator owns the clock. It picks the next agent every step and keeps a progress ledger with a stall counter: when the counter exceeds a limit (2–3), it replans. | Magentic-One (`max_stall_count=3`, `max_reset_count=2`) [F2]; AutoGen and LangGraph runtimes (M) | Band seats are independent runtimes woken only by mentions, so no seat owns the clock. We can borrow the **stall counter and escalation ladder**, not the loop. |
| 2. External heartbeat and watchdog | A daemon outside the agents checks liveness on a timer (90 s to 5 min). It wakes, nudges, restarts or reroutes stuck agents. | Gas Town (a 3-min daemon heartbeat feeding triage and patrol agents) [F3]; desplega agent-swarm (90 s sweep, reroutes stale work) [F3]; clem (5-min watchdog restarts dead agents) [F4]; team-agents (30-min hang watchdog, 3 strikes, "doorbell" wake) [F3] | Technically the strongest. But a process outside the band that posts into the room risks counting as outside steering under the guide's single-dispatch rule. Ata's kit rejected it: "No observer, outside model, manual hint or hidden prompt is used to continue the run." **Development only, and disclosed.** |
| 3. In-band bounded wait | An agent holds its own turn open on a blocking receive with a timeout, then re-checks the state. | agentmail `wait` (blocks until inbox has a message or `timeoutSec`) [F6]; MCP Agent Mail `fetch_inbox`/`acknowledge_message` [F6]; Band `inbox --wait --timeout` (V, CLI help); Ata's 900 s foreground watch | Fits the rules: the band wakes itself. The costs are a long Conductor turn (tokens, context) and the harness's own tool timeout. |
| 4. Propulsion on wake | On every wake, an agent first checks for pending work in durable state and runs it. It never waits to be told. | Gas Town GUPP: "if there is work on your hook, you MUST run it" [F3] | Already present: "read the ledger first on wake" and `next`. It only helps once something has woken the seat. |
| 5. Wake-loop guard | Stops an agent that keeps being woken without progress, so a wait loop cannot spin. | team-agents (pauses a member woken repeatedly with no work, 15 min) [F3]; cc-ci-orchestrator (gates the wake loop on a completion marker) [F4] | Needed with family 3. `band inbox --wait` returns at once while the queue is non-empty, so the Conductor must `band ack` what it has handled. |
| 6. Owed-reply accounting | Every request creates a debt that its reply clears. Termination, or a stall, is detected when debts remain but nobody is active. | Dijkstra–Scholten deficit counting [F1] | Already present in spirit: `next_action` knows which seat owes which record. The `Expected next record` ledger field is the debt list. |

## Recommendation for the five-seat factory

1. **Keep family 3 as the primary mechanism** (ruling R12): the Conductor holds a bounded in-band wait in WAIT states.
   - The wait must be shorter than the harness's shell-tool timeout. OpenCode's bash tool has its own timeout (M, value unverified), so Task 7 must measure it and size `--timeout` below it.
2. **Add the family 5 guard.**
   - The Conductor runs `band ack <id>` on each message it has handled, so `inbox --wait` blocks again.
   - After K empty waits in a row (suggested K = 3), it re-runs `next` and acts on the result. It never loops more than the stage budget allows.
3. **Turn the single nudge into a Magentic-style ladder** (family 1, borrowed). One expected record per seat moves through these steps:

   | Step | Trigger | Action |
   |---|---|---|
   | 1 | 15 min without the record | nudge |
   | 2 | 15 min more | re-route to a peer that can do the work. For the Builder's module, the Builder ships the reference policy. |
   | 3 | 2 h stage budget | `SHIP_BEST` |

   This keeps the stall counter in `handoff.py`, where it is tested, not in prompt text.
4. **Use family 2 only as a development watchdog**, and disclose it in `FACTORY.md`. Never run it in the judged run.
5. **Verify in Task 7 (#7)**:
   - `inbox --wait` from an OpenCode seat, and its ack semantics;
   - the shell-tool timeout;
   - a forced stall: kill the Optimizer after CONTRACT and expect the reference BUILD and a stage close with no human.

## Sources

| Id | Source | Link · mark |
|---|---|---|
| F1 | Dijkstra & Scholten, *Termination detection for diffusing computations*, 1980 (EWD687a); survey of termination detection (UTA notes) | https://www.cs.utexas.edu/~EWD/transcriptions/EWD06xx/EWD687a.html · https://ranger.uta.edu/~weems/NOTES4351/TDtaxonomy.pdf · S |
| F2 | Magentic-One, arXiv 2411.04468; Microsoft Agent Framework, Magentic orchestration | https://arxiv.org/abs/2411.04468 · https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/magentic · S |
| F3 | GitHub projects: gastownhall/gastown, desplega-ai/agent-swarm (heartbeat crash-recovery runbook), mateusz-szczyrzyca/team-agents, mehmetcanfarsak/AgentSwarm, franciscocarloserra/local-multi-agent-swarm; GUPP write-ups | https://github.com/gastownhall/gastown · https://github.com/desplega-ai/agent-swarm/blob/main/runbooks/heartbeat-crash-recovery.md · https://github.com/mateusz-szczyrzyca/team-agents · https://github.com/mehmetcanfarsak/AgentSwarm · https://github.com/franciscocarloserra/local-multi-agent-swarm · https://daviderutigliano.github.io/portfolio-website/posts/2026/01/gas-town-the-industrial-revolution-of-vibe-coding/ · S |
| F4 | clem (5-min watchdog); cc-ci-orchestrator `agents.py`; Claude Code issue on unattended multi-agent runtimes going silent despite `/loop` cadence | https://awesome.ecosyste.ms/projects/github.com%2Fjahwag%2Fclem · https://git.autonomic.zone/recipe-maintainers/cc-ci-orchestrator/src/branch/main/cc-ci-plan/agents.py · https://claudeissues.com/issue/53610-feature-multi-agent-runtime-needs-mechanical-enforcement-9-gaps-that-defeat-unat · S |
| F5 | Claude Code agent teams: TeammateIdle hook, idle versus dead | https://github.com/anthropics/claude-code/issues/29271 · https://dev.to/nwyin/reverse-engineering-claude-code-agent-teams-architecture-and-protocol-o49 · https://dev.to/uenyioha/porting-claude-codes-agent-teams-to-opencode-4hol · S |
| F6 | MCP Agent Mail; agentmail `wait` tool | https://github.com/Dicklesworthstone/mcp_agent_mail · https://github.com/meetdave3/agentmail · S |
| — | Ata's kit, `factory/FACTORY.md` lines 107, 119, 133, 174 (branch `Ata`) | V |
