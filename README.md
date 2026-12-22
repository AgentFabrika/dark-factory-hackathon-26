![Memory Leak: the five agents of our factory](docs/media/cover.jpg)

# Memory Leak: a five-agent software factory

Five coding agents in one Band room built a four-stage backend service from its specs, after one message from a human. Nobody wrote or edited the service code by hand. This repository is our submission to the Exposure track of the Starfield × BAND Dark Factory buildathon.

| | |
|---|---|
| **Stage reached** | All four stages closed |
| **Time** | 5 h 05 min, from the dispatch to the last close |
| **Model spend** | $7.14 for all five agents, on DeepSeek V4.1 Flash |
| **Result** | 52–72% less loss than the spec's starting policy, on seeds only the Evaluator saw |
| **Bad result caught** | A stage 4 build that passed the shipped checks but took up to 1.3 s to answer. It was sent back and closed at 443 ms |

**Team Memory Leak:** Irem Oztimur ([IremOztimur](https://github.com/IremOztimur)) and Ata Çolak ([atacolak](https://github.com/atacolak))

**Submitted run:** run8, 21 December 2026, Band room `Exposure-10`, 02:04 to 07:09 UTC

**Go to:** [How it works](#how-the-factory-works) · [The run](#the-submitted-run) · [Dashboard](#the-dashboard) · [Run a stage](#run-a-stage) · [Factory write-up (`FACTORY.md`)](FACTORY.md) · [Room log (`room.json`)](room.json)

## Video

[![Watch the project video on YouTube (4:38)](docs/media/video.jpg)](https://www.youtube.com/watch?v=UBU_j_ct_L4)

## The problem

Exposure is the backend a security team would use to keep a fleet of deployments patched. It tracks which software each deployment runs and which published advisories that software is exposed to. Each day it picks the upgrades to make with the maintenance slots available. The organizers' harness plays the outside world: a feed publishes releases, advisories and exploit flags, teams deploy on their own, a scanner reports what runs where, and operations asks the service for one patch plan a day.

Each stage adds to the previous one:

| Stage | Adds |
|---|---|
| 1 | Deployments, releases, advisories, scans, exposures with fix-by days, the daily patch plan |
| 2 | Four package ecosystems with their own version rules, upgrades that share a slot, an operations dashboard |
| 3 | Releases that require other packages, top-level packages behind an exposure, reading the past |
| 4 | Amended and withdrawn advisories, late scans, accepted risk, upgrades a team fails to carry out |

A stage is judged on two things. The shipped and hidden checks test the API. Simulated quarters of up to 180 days measure how much loss the service's plans leave, compared with a simple starting policy the spec describes. So the factory has two jobs: build a correct service, and write a planning policy that loses less than the starting one without breaking a rule or answering a request after one second.

## How the factory works

Each agent has a seat in the Band room. A seat owns one kind of work and is the only writer of its files. The seat that writes the policy never sees the seeds or the scorer used to judge it.

| Seat | Owns |
|---|---|
| Conductor | Assigns each stage, keeps the stage ledger, sends failed work back to its owner, closes the stage |
| Builder | The service in `stage-N/`, except the planning policy |
| Optimizer | The planning policy module, tuned on the stage's simulator |
| Verifier | Checks each build against the spec: tests, a written acceptance list, a code audit, screenshots of the dashboard |
| Evaluator | Measures the policy against its own copy of the starting policy, on seeds nobody else sees, and times the slowest request |

All five run in OpenCode with `opencode-go/deepseek-v4.1-flash`. Their instructions are the five files in [`mandates/`](mandates/). They are written for any service spec; the problem itself arrives only in the dispatch.

```mermaid
flowchart LR
    A[ASSIGN<br/>Conductor] --> C[CONTRACT<br/>all four seats]
    C --> B[BUILD<br/>Builder]
    B --> V[ACCEPT / REJECT<br/>Verifier]
    B --> E[PASS / FAIL<br/>Evaluator]
    V -->|reject| F[FIX<br/>back to the owner]
    E -->|fail| F
    F --> B
    V -->|accept| X{both on<br/>the same commit?}
    E -->|pass| X
    X -->|yes| K[CLOSE<br/>Conductor]
    K --> A
```

Seats talk to each other in the room with short records that start with a fixed word: `ASSIGN`, `BUILD`, `ACCEPT`, `FAIL`, `CLOSE`. A script in the kit ([`factory5/handoff.py`](factory5/handoff.py)) posts a record only after checking that the commit it names exists. It also reads the room and tells the Conductor its next step, so the Conductor does not have to judge when work is finished. A stage closes only on a commit that both the Verifier and the Evaluator approved.

## The submitted run

The dispatch, the only human message in the run, being sent to the Conductor. The Conductor starts reasoning and calling tools within seconds:

![The dispatch being sent to the Conductor in room Exposure-10](docs/media/run8-dispatch.gif)

| Stage | Closed (UTC) | Took |
|---|---|---|
| 1 | 03:18 | 1 h 14 min |
| 2 | 04:15 | 57 min |
| 3 | 05:31 | 1 h 16 min |
| 4 | 07:09 | 1 h 38 min |

The run took 5 h 05 min from dispatch to the last `CLOSE`, and the five seats spent $7.14 in model tokens. Every stage shipped the Optimizer's policy. On its own seeds the Evaluator measured 52–72% less loss than the starting policy across all variants, and no instance was worse than the starting policy.

### A bad result it caught

In stage 4 the two reviewing seats disagreed. The shipped checks and the Verifier passed the first build. The Evaluator failed it: on a 180-day quarter at full volume, two endpoints took up to 1.3 s. The Conductor sent the evidence back to the Builder, the Builder rewrote the slow path, and the next build passed both seats with its slowest request at 443 ms. [`FACTORY.md`](FACTORY.md) section 5 has the timeline from `room.json`.

### Development bench

On our own development bench (13 quarters with our seeds, not the judges' held ones), run8's stage folders scored 54.0, 57.1, 65.2 and 62.3 for stages 1 to 4. The method and raw numbers are in [`docs/bench/`](docs/bench/).

Four seats working at once, each in its own state: the Conductor and Builder calling tools, the Verifier and Evaluator reasoning (an earlier development room, not the submitted run; sped up 4x):

![Four seats working at once in a development room](docs/media/seats-working.gif)

## The dashboard

Stage 2 adds an operations dashboard served by the service at `/dashboard`. These are the Verifier's screenshots of the final stage-4 build (`3c8e37e`), taken during the run:

![Dashboard at 1280 px with all ecosystems loaded](docs/media/dashboard-1280.png)

| 360 px, filtered to one ecosystem | Wrong token |
|---|---|
| <img src="docs/media/dashboard-360.png" width="240" alt="Dashboard at 360 px"> | <img src="docs/media/dashboard-error-1280.png" alt="Dashboard rejecting a wrong token"> |

## How to read this repository

| Path | What it is | Written by |
|---|---|---|
| `stage-1/` … `stage-4/` | The service at each stage: Dockerfile, `RUN.md`, source | Builder and Optimizer; the Conductor copies each closed folder forward |
| `factory/ledger-N.md` | The Conductor's ledger for stage N: requirements, records, outcome | Conductor, during the run |
| [`room.json`](room.json) | The full Band room, downloaded unchanged | Band |
| [`mandates/`](mandates/) | The five seat mandates, with their `Harness:` and `Model:` lines | Us |
| [`factory5/`](factory5/) | The kit: setup script, record tool, templates, sandbox, tests | Us |
| [`FACTORY.md`](FACTORY.md) | How the factory works and how to stand it up | Us |
| [`usage.json`](usage.json) | Token usage from `harness usage` (empty: the seats ran on OpenCode, which it does not read; see `FACTORY.md` section 6) | `harness usage` |
| [`docs/adr/`](docs/adr/) | The design decisions, ADR-001 to ADR-042 | Us |
| [`docs/bench/`](docs/bench/), [`tools/compare/`](tools/compare/) | Development bench scores and the script that produced them | Us |

Every commit under `stage-*/` and `factory/` was made by a seat under its own name (`Builder <builder@factory5.invalid>` and so on). The Git history was not rewritten. `FACTORY.md` section 8 lists the few commits that are not the seats'.

## Run a stage

From the repository root, for any stage:

```sh
docker build -t exposure-stage4 stage-4
docker run --rm -p 8000:8000 -e PORT=8000 exposure-stage4
curl -s http://127.0.0.1:8000/health
open http://127.0.0.1:8000/dashboard
```

Each `stage-N/RUN.md` gives the stage's own details, including how to run it without Docker.

## Stand up the factory

You need macOS (for the seat sandbox), OpenCode with an OpenCode Go login, Band Desktop with the Band CLI, Docker and Python 3.12. Then:

```sh
cd factory5 && python3.12 -m unittest && cd ..
sh factory5/setup.sh <WORKSPACE>
```

Then create a room, add the team and send one dispatch filled from [`factory5/TASK.md`](factory5/TASK.md). [`FACTORY.md`](FACTORY.md) section 3 covers the permissions, environment switches and how to point the factory at a different problem.
