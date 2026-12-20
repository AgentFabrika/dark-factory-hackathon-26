# Memory Leak · Dark Factory

**20 Dec · [BAND 3.13 review](runs/traces/band-313-2026-12-20/)** — four frozen stages passed public replay. The new quarter stopped after 88 of 90 days. The deck and video are discussion drafts.

**Earlier work in this private archive.** The [offline 3.11 build](runs/traces/offline-311-2026-12-19/progress.md) stopped before its first closure. The [four-seat BAND candidate](factory/FACTORY.md#how-to-evaluate-this-candidate) carries over its checks for a fresh room. [Install](factory/FACTORY.md#separate-integration-rehearsal) · [Verify a finished package](factory/FACTORY.md#review-an-exposure-entry) · [Shared comparison](experiments/bench/reports/Comparison-19.md). There is no judged result for this candidate.

Four coding agents work together in BAND to build and test a service in four stages. **Exposure** is the service. It decides which software updates a fleet should install each day. **Toy** is a counter app we used to rehearse the same workflow. The **lab** compares patching policies on identical sequences of events.

[Hackathon](https://starfieldlabs.ai/ai-hackathons/dark-factory-hackathon) · [Participant guide](https://github.com/band-ai/starfield-buildathon-2026/blob/eaa253c6a54a2c5bb65bc094519f5508f76f1979/docs/participant-guide.md) · [Stage 1 specification](experiments/lab/stage-1.md)

[18 Dec · BAND results and failure traces](runs/traces/overnight-2026-12-18/) · 3.5 won all completed pairs. 3.7 closed four stages but timed out on replay. 3.8 stalled at startup.

[Factory5 logs and measurements](runs/traces/factory5/) · [Assisted Exposure through stage 4](runs/traces/factory5/cold-start/) · [Cachet evidence](runs/traces/factory5/cachet/)

## Follow a real build

[Agent traces across nine rooms](runs/traces/README.md) · [Architecture decisions and open questions](runs/traces/decisions.md) · [Four HTTP examples](runs/traces/dev33/http/README.md)

In the 3.3 rehearsal the stage 4 service passed 32 published checks. The reviewer still rejected it for a 1.1475-second request. Follow the [defect, split repair and replacement build](runs/traces/README.md#start-with-a-rejected-build), then run the updated service locally against 65 recorded HTTP requests. The traces preserve interventions and rejected builds. They are development evidence.

## Where to start

| Goal | First step |
|---|---|
| See how a policy performs | Open the [offline viewer](experiments/lab/index.html) locally and step through three recorded scenarios. |
| Try an idea | Edit `CustomPolicy.plan(snapshot)` in [custom_policy.py](experiments/lab/custom_policy.py). Follow the [lab guide](experiments/lab/README.md). |
| Run the HTTP service | See the [stage 1 source](runs/exposure/stage-1) and [run instructions](runs/exposure/stage-1/RUN.md). |
| Inspect how the agents work | Read the [role instructions](factory/mandates), [stage checks](factory/advance.py) and [run history](runs/README.md). |
| Explore the planner | Start with [v4+](experiments/ascent/plus/planning.py), [training and search](experiments/ascent/README.md) and the [longer simulations](experiments/horizon/README.md). |
| Set up a rehearsal | Review the [environment](infra/README.md) and [factory procedure](factory/FACTORY.md). |

## Quick start

Use Linux, Git and Python 3.12. These checks run without a BAND session, Docker, a GPU or a model key.

```bash
git clone --branch Ata https://github.com/atacolak/dark-factory.git
cd dark-factory
python3 -B verify.py
python3 -B runs/traces/dev33/http/replay.py
(cd factory && python3 -B -m unittest -q)
(cd runs/exposure/stage-1 && PYTHONPATH=. python3 -B -m unittest discover -s tests -q)
(cd experiments/lab && python3 -B run.py --mine 11 12 13)
```

`verify.py` checks revisions, coverage and test counts in the archived reports. It compares the stage directories with their original Git trees, recalculates scores from losses, and reconstructs the 3.3 handoff from two patches to check the tree at closure. It runs offline.

The last command simulates three small worlds for 20 days each. Expect total losses of **681,852** for the baseline and **511,328** for the initial Exposure planner. The custom policy starts with the same code path as the planner, so their totals should match.

## What the service decides

New releases and advisories arrive daily. Each deployment has a maintenance schedule, and the fleet has a limited number of update slots. The service chooses a deployment, package and target version for each update. Open exposures incur a daily cost based on deployment importance, severity, active exploitation and overdue fixes.

Suppose two deployments compete for the last slot. One can be updated tomorrow. The other must wait a week. The first service ranks both by today's net benefit. Later experiments also estimate the cost of waiting.

- The [HTTP layer](runs/exposure/stage-1/app.py) handles authorization, validation and duplicate requests. The [storage layer](runs/exposure/stage-1/exposure) uses SQLite.
- The [original planner](runs/exposure/stage-1/planning.py) subtracts the risk each update introduces from the risk it removes, then ranks eligible updates by the difference.
- The [simulator](experiments/lab/world_1.py) generates events, applies actions and audits the final state. The same seed produces the same external events. Different actions change the state on later days.

## How a stage closes

| Role | Responsibility | Room record |
|---|---|---|
| MLFlow | Assign the current specification, compare evidence and open the next stage | `PART`, `CLOSE` |
| MLCore | Integrate the service, UI and planner into one revision | `BUILD` |
| MLTune | Develop the planner and compare the integrated version with an alternative | `MEASURE` |
| MLProof | Define acceptance criteria and run isolated tests and extra checks on a clean copy | `ACCEPT` or `REJECT` |

The coordinator checks BAND sender identities, a common commit across the three handoffs, a clean working tree, unchanged earlier stages and a cumulative test report. Rejection requires a new commit. The next specification stays closed until the room shows `CLOSE`. If delivery is uncertain, the tool reads the room history before retrying.

### What changed after each rehearsal

- **First Exposure run.** The coordinator's model call stopped after independent acceptance, before it posted closure. The coordinator can now start a command that waits for the remaining evidence and closes the stage when the checks pass. [Original](history/factory-v1) · [v2](history/factory-v2) · [v3](history/factory-v3) · [v3.6 candidate](factory)
- **3.2.** The developer announced `d68a843` in plain text. The evaluator saved results to disk. Neither a valid `BUILD` nor a `MEASURE` reached the room. After 15 minutes the coordinator remained in `WAIT_AUTHORS`. Tests on a previous revision could not establish acceptance of the new one.
- **3.3.** Each role submits its evidence and revision with `--post`. The tool verifies the sender, adds the full commit ID and recipients, and reads the room again to confirm delivery. The coordinator can request each missing record once. Replaying the 3.2 announcement triggered one request to the developer, suppressed a duplicate and kept the stage open.
- **3.4–3.5.** The 3.4 coordinator opened a question for the owner after kickoff. Work continued without an answer. The 3.5 launcher disabled that tool in fresh sessions, which we verified in a local ACP test. The [operator audit](factory/audit.py) checks BAND questions separately from human mentions.

## What the evidence supports

| Scope | Result | Evidence |
|---|---|---|
| First Exposure stage 1 · `a8227c8` | 8/8 isolated tests and independent acceptance. No coordinator closure. | [Report](runs/exposure/report-1.json) · [Review](runs/exposure/checks/mlproof-stage1/run-a8227c8/REPORT.md) |
| Development · `bdebe6f` | Stage 1 closed. 8/8 isolated tests and 922/922 extra checks. Requests over the time limit fell from 103/350 to 0/350. | [Replay](experiments/bench/dev31/README.md) |
| Third counter rehearsal | All four stages closed. The final cumulative run passed 24/24 isolated tests. | [Revisions and times](runs/README.md) |
| Exposure 3.3 · archived stage 1 | Operator-assisted closure at `ab64767`. Passed 8/8 isolated tests, 1,174 behavior checks and 62 persistence checks. | [Closure](experiments/bench/dev33/closure.json) · [198 simulations and service measurements](experiments/bench/dev33/README.md) |
| Stage 2 lab · `ea10a55` | One paired run went from 265.72 to 16.51 seconds. A copy with only a network setting changed passed 6/6 audits and averaged 60.68 points. Long IDs caused horizontal overflow on phones. | [Limits and replay](experiments/bench/dev33/stage2/README.md) |
| Stage 3 · development room 3.3 · `1ed42aa` | 26/26 cumulative published checks. In a separate replay, three fresh 90-day worlds passed the audit. Mean raw score 65.7 against a local baseline. | [Inputs, scores and replay](experiments/bench/dev33/stage3/README.md) |
| Four-seat mandate candidate | Offline tests cover stage transitions, role handoffs, recovery and duplicate suppression. These test the factory itself. | [Test scope](factory/FACTORY.md) |
| Planner · 36 fresh 90-day scenarios | v3 **54.78**, v4 **56.43**, v4+ **56.57**. Optimistic upper bound **70.29**. | [72 scenarios](experiments/ascent/Exposure-72.csv) |
| Long runs · 12 separate 120/180-day scenarios | v4+ **63.12**, adjusted policy **63.60**. Loss fell in 11 of 12 scenarios. | [Paired results](experiments/horizon/holdout.csv) |

For each scenario, the score is `100 × max(0, 1 − candidate loss / baseline loss)`. Round to one decimal place before averaging. Compare policies on the same scenarios. [Methods and limitations](experiments/README.md)

This private archive contains development evidence. It makes no claim of an official score or a completed submission. Start a scored run in a clean workspace. Keep prior outputs, measurements, research code and session history away from the new agents.
