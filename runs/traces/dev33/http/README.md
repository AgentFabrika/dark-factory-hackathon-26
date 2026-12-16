# One payment service through four stages

These are **new HTTP recordings** against four original 3.3 revisions. The [room timeline](../README.md) shows how the agents wrote them. The examples below use invented package names and local role labels. They are separate from the distributed samples and the measured 90-day worlds.

Run `python3 -B runs/traces/dev33/http/replay.py` from the root. Python loads the original request handler on localhost, starts a fresh temporary SQLite database for each stage and compares status codes and response bytes with the recording. The JSON files include the full requests, parsed responses and SHA-256 of each response body. The dashboard has an HTML digest only. All credentials in these examples are synthetic role names.

## The two loops

**During construction**, Flow sends a specification. Core and Tune agree on the data passed to `make_plan(snapshot)`. Core owns the server and checks the plan. Tune writes the policy. Proof tests the committed result on another checkout. Flow checks that each record names the same commit before freezing a stage.

**During simulation**, the world publishes releases, reports installations and asks for a plan. Regular Python code answers the HTTP calls. The world decides what actually happens and reports changes. The language models do not pick individual updates during this loop.

## 1 · Why making a plan leaves the risk unchanged

[Requests and responses](stage-1.json) · [Service](stage-1/exposure/service.py) · [Store](stage-1/exposure/store.py) · [Planner](stage-1/exposure/planner.py) · `ab64767`

Two deployments belong to the same shop. `pay` has criticality 5 and `reports` has criticality 3. Both have maintenance windows every day. The feed publishes `ledger` 1.0.0 and 1.1.0. On day 0 the scanner reports 1.0.0 on both. The feed then posts this body to `/advisories`.

```json
{
  "advisory_id": "A7", "day": 1, "package": "ledger",
  "severity": 90, "likelihood": 100,
  "ranges": [{"introduced": "1.0.0", "fixed": "1.1.0"}]
}
```

The lower bound is inclusive. The fixed release is outside the affected range. Both exposures open on day 1. Severity 90 gives seven days, so each is due on day 8. With no overdue or exploitation multiplier, the daily weights are 5 × 90 and 3 × 90. The summary reports 720.

| Step | What the caller did | What the service returned |
|---|---|---|
| [9](stage-1.json#L287) | Asked for one slot on day 1 with key `first-plan` | 201. Update `pay` to 1.1.0. It removes 450 units if applied. |
| [10–11](stage-1.json#L313) | Killed the process, reopened the same database, retried the identical call | The same 201 and byte-identical response. |
| [12](stage-1.json#L347) | Reused the key but changed the request to two slots | 409. A different request cannot claim that receipt. |
| 13 | Queried current risk | Still 720. The plan alone has changed no installed software. |
| 14–15 | Reported a successful installation on `pay` on day 2 | Risk fell to 270. The other deployment still runs 1.0.0. |

Core serializes access with a reentrant lock. For a successful write, the database transaction records the state change and the original response together before replying. SQLite uses write-ahead logging and full synchronization. A retry checks the caller, key, path and canonical request body. A matching request gets the recorded bytes. This replay tests abrupt process termination after an acknowledged write. It does not simulate disk loss or power failure.

## 2 · One maintenance slot now serves two installations

[Recording](stage-2.json#L299) · [Planner](stage-2/exposure/planner.py) · [Version ordering](stage-2/exposure/versions.py) · [Dashboard](stage-2/exposure/dashboard.py) · `ac6db54`

The starting installations and weights stay the same. This time `ledger` belongs to `wren`. Here is the recorded response to the one-slot request.

```json
{"plan":{"day":1,"slots":1,"upgrades":[
  {"deployment_id":"pay","ecosystem":"wren","package":"ledger","version":"1.1.0"},
  {"deployment_id":"reports","ecosystem":"wren","package":"ledger","version":"1.1.0"}
]}}
```

For `wren`, `heron` and `crane` the shared unit is the ecosystem, package and target version. Both operations use the same unit. Under `plain` each operation costs its own slot. A different target also consumes another slot. The scanner later confirms both changes and the summary reaches zero.

At step 10 we also fetched `/dashboard`. The historical [review](../events.jsonl#L76) used Chromium to check the token prompt, error state, authorized summary, row order, ecosystem filters and refresh. The replay checks only the returned HTML bytes.

## 3 · A safe library upgrade needs a second package

[Recording](stage-3.json#L300) · [Exact stage 3 source already in the archive](../../../../experiments/bench/dev33/stage3/service) · `1ed42aa`

We focus on `pay` and introduce one top-level package. `checkout 1.0.0` requires `ledger >= 1.0.0` and `< 1.1.0`. Version 2.0.0 of checkout accepts `ledger >= 1.1.0` and `< 2.0.0`. The exposure lists `"via": ["checkout"]`.

| Request | Result |
|---|---|
| [Day 1, one slot](stage-3.json#L330) | Empty plan. Updating either package alone would break a requirement. |
| [Day 2, two slots](stage-3.json#L352) | Upgrade checkout to 2.0.0 and ledger to 1.1.0 together. |
| Day 3, scan both new versions | Current risk becomes 0. |
| Read `/summary?as_of=1` | Day 1 still shows 450. A successful patch cannot change what was installed two days earlier. |

Tune groups compatible changes and ranks them by gain per additional slot. Core independently checks the resulting versions, capacity and whether a valid repair was left out despite spare capacity. This is a heuristic. A locally good bundle can leave fewer useful choices tomorrow.

## 4 · When a plan fails or evidence arrives late

[Recording](stage-4.json) · [Historical replay](stage-4/exposure/service.py) · [Storage](stage-4/exposure/store.py) · [Planner](stage-4/exposure/planner.py) · `6fb6b2a`

Start with the same two-package deployment. Day 1 has capacity for both updates. We deliberately send no confirmation. The day 2 plan [offers the pair again](stage-4.json#L368). This models an operation that did not happen.

1. On day 3 operations [accepts A7 through day 5](stage-4.json#L403). The exposure remains visible. Its weight is zero and the plan is empty.
2. On day 6 the acceptance has expired. Risk returns to 450 and the plan again proposes both changes.
3. We advance the clock to day 9. A scan dated day 6 arrives, showing both updates actually happened then. The service can answer two different questions about day 6.
4. On day 10 the feed [amends A7](stage-4.json#L634). Version 1.1.0 is now affected too. Severity 80 gives `5 × 80 = 400`. The [withdrawal on day 11](stage-4.json#L691) returns risk to zero.

| Query | Risk | Interpretation |
|---|---:|---|
| [`as_of=6&known=6`](stage-4.json#L600) | 450 | What could the operator report at the end of day 6? |
| [`as_of=6&known=9`](stage-4.json#L617) | 0 | What do the records available by day 9 tell us about day 6? |

The service stores the event day and the sequence in which it accepted the report. It filters by the knowledge cutoff, then replays the eligible scans and advisory events in event-day order, using the acceptance sequence to resolve ties.

## What this replay proves

The files preserve the runtime Python sources. The `tree` field identifies the full original stage tree including tests and build files, which are outside these runtime snapshots. Stage 3 uses the existing copy with matching Git objects. Numbered stages start from fresh data so the effect of each rule is visible. The replay exercises neither cross-version import nor the maximum workload. For those, use the [separate review evidence](../README.md).
