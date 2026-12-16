# Architecture decisions and evidence

[Traces](README.md) · [Follow a real request](dev33/http/README.md) · [Current operator procedure](../../factory/FACTORY.md)

There are three separate things here. **The factory** organizes people and coding agents. **The service** is the software those agents produced in each room. **The research lab** tries policies on copies of the simulator. Success in one does not establish success in the others.

## 1. How the team changed

| Problem | What happened | Decision and remaining cost |
|---|---|---|
| A reviewer can approve code while the room is still stuck | The [first Exposure room](exposure/) ended after an independent acceptance. A model call failed before the coordinator closed it. | Give Flow a bounded foreground command that checks the room and closes only when all evidence agrees. This still depends on a running process. |
| Three people were doing several different jobs | The [first two counter runs](../README.md) separated planning, building and review. In [Toy 03](toy-03/) a fourth seat compared alternatives, including an actor versus a lock. The actor never won the paired p99 trials. | Keep one lock for that counter. Keep a separate measuring author for Exposure. Four seats completed the toy, but we did not isolate the effect of seat count on Exposure. |
| A normal chat message looks complete to a human | In [3.2](dev32/) Core announced `d68a843` while Tune saved results to disk. Flow could not match the required BUILD and MEASURE. | In 3.3 each author submits evidence through `--post`. The tool checks identity, adds the revision and recipients, and verifies delivery. An author can still fail to invoke it. |
| One author can replace a revision the other just announced | [R3Core published `46381dc`](dev33/events.jsonl#L19). [R3Tune amended it](dev33/events.jsonl#L21). The first commit disappeared from the current ancestry. | Preserve the bad announcement in the trace. Later candidates verify ancestry and freeze earlier folders. Changes after a rejection require another commit and fresh review. |
| An agent may need waking up | The [first recovery](dev33/events.jsonl#L35) followed a rejected build. A second [intervention](dev33/events.jsonl#L116) occurred in stage 4. The other active rooms also have post-dispatch operator messages. | Add a bounded repair watch and check prior receipts before retrying. Treat these rooms as assisted. A clean autonomous four-stage Exposure run remains unproven. |
| A waiting coordinator can accidentally contact the owner | 3.4 opened an owner question. The 3.5 launcher disabled the question tool, but a status mention remained possible. | Keep the question restriction, use silent waiting and audit attention separately. An unavailable question tool does not prevent a human mention in ordinary text. |

## 2. How an implementation passes between agents

The following concrete example uses the [3.3 timeline](dev33/). The current candidate differs from the historical room.

1. **R3Flow** distributes numbered parts of the current requirements. Each peer verifies the assignment. R3Flow owns stage closure. It does not implement the product.
2. **R3Core** proposes Python 3.12, SQLite and a plain Python interface. **R3Tune** agrees to own `planner.py` and its checks. They settle the shape of the input before changing separate files. See the [initial proposal](dev33/events.jsonl#L7) and [stage 3 dependency example](dev33/events.jsonl#L85).
3. **R3Core** commits an integrated tree. Its server supplies the day, slots, installed packages, releases, exposures and constraints to `make_plan(snapshot)`. **R3Tune** returns proposed upgrades. The server validates them before storing a response.
4. **R3Tune** compares candidates or measures performance. **R3Proof** checks a fresh checkout and can reject it even if every published check passed. A performance trace, a correct result and a paired loss comparison answer different questions.
5. **R3Flow** checks the revision and report, then closes the stage. The next stage starts with a copy of the predecessor. In 3.3 the first three closures were at [19:05:18](dev33/events.jsonl#L51), [20:10:48](dev33/events.jsonl#L77) and [21:40:56](dev33/events.jsonl#L105) Melbourne time on 16 December.

## 3. Service decisions that survived a test

### Stage 1 · Preserve a write and its reply together

The [store](dev33/http/stage-1/exposure/store.py#L202) uses a SQLite write-ahead log and full synchronization. The [mutation path](dev33/http/stage-1/exposure/service.py#L442) records the response in the same transaction as a successful change. A shared lock keeps competing requests from both applying the same operation. The trade-off is serialization. [3.1](../../experiments/bench/dev31/README.md) reduced slow calls from 103/350 to zero by caching repeated reads. That result belongs to a different implementation.

At `84b59e2`, 8/8 public checks passed. [Proof found](dev33/events.jsonl#L32) a 1.85–2.79 s planning request and four malformed imports returning 500. Tune merged affected intervals, grouped by deployment and package and combined equal contributions. Core repaired import validation and added a covering index. [Proof retested `ab64767`](dev33/events.jsonl#L50) and measured 0.541 s, four correct 422 responses, no mutation on failed import and 62 persistence checks.

### Stage 2 · Spend a slot on a target, then assign deployments

One entry per deployment overcounts capacity for shared upgrades. [Tune's implementation](dev33/http/stage-2/exposure/planner.py) groups eligible operations by ecosystem, package and target version where sharing is legal. It updates the remaining benefit when an installation already has a better choice. Plain packages keep their own per-installation cost. Core handles version parsing, access and the dashboard. [Measurement](dev33/events.jsonl#L74) found 48.02% less loss on one paired 90-day input.

An alternative room exposed a subtle validation bug. In [3.5](dev35/events.jsonl#L75), omitting the ecosystem correctly selected plain, but sending an explicit JSON null also succeeded. Proof rejected the build even after 20/20 public checks. The [replacement](dev35/events.jsonl#L90) distinguishes absence from an invalid value.

A [separate stage 2 lab](../../experiments/bench/dev33/stage2/README.md) changed one TCP setting. A paired run fell from 265.72 s to 16.51 s with identical loss. Only one pair completed. The same lab found horizontal overflow with long IDs. A browser-only layout experiment does not establish that the shipped dashboard was repaired.

### Stage 3 · Compute compatible changes together

Choosing the best individual update can violate another package's requirements. Tune generates compatible bundles and scores their gain per additional slot. Core validates the resulting package set. [The first sparse-dependency benchmark](dev33/events.jsonl#L93) took 101.5 s with dependencies and 0.029 s when those requirements were removed. Repeated checks of unchanged combinations dominated the search.

[Tune cached compatibility checks and validated just the changed part](dev33/events.jsonl#L96). The same synthetic input produced 4,593 upgrades in roughly 0.40–0.43 s. This measured the planner alone. [Proof's separate HTTP stress test](dev33/events.jsonl#L103) measured 0.802 and 0.826 s. A 2.501 s setup outlier still warrants investigation.

The room closed this stage with no paired starting-policy loss in the measurement. The [later external replay](../../experiments/bench/dev33/stage3/README.md) used three fresh 90-day worlds and averaged 65.7 raw points. The shared-window case scored 51.9. One seed per profile cannot identify the cause. The next candidate explicitly requires a paired comparison. [3.4](dev34/events.jsonl#L154) already demonstrated a three-pair measurement in another room.

### Stage 4 · Separate when an event happened from when we learned it

[Core's historical replay](dev33/http/stage-4/exposure/service.py#L1690) filters by what was known and sorts by event day and acceptance sequence. Tune excludes temporarily accepted risks from the active decision. The [worked example](dev33/http/README.md) shows risk 450 and 0 for the same day under different knowledge cutoffs.

In 3.3 this richer state made preparation expensive. [The rejection and repair](README.md#start-with-a-rejected-build) split the work between Core and Tune. The authors' replacement measurements show a speed improvement. Independent sign-off was outstanding at capture. The [fallback path](dev33/http/stage-4/exposure/service.py#L1557) can return an empty plan if validation and the starting policy both fail. We have not measured how often this path executes or shown that an empty plan would be legal in every such state.

In [3.4](dev34/events.jsonl#L179), a historical read before the first scan returned future data, a second exploit flag under a new key succeeded and imported history was incorrectly restricted. The team committed a repair. [Tune also found](dev34/events.jsonl#L186) repeated linear scans through risk acceptances. Core used the existing index in [the replacement build](dev34/events.jsonl#L190). A faster lookup in isolation still needs a full HTTP run. In [3.5](dev35/events.jsonl#L134), timing the full request helped distinguish an earlier 1.122 s call from the repaired 180-day run, where the slowest call took 0.6966 s.

## 4. What we tried outside BAND

| Experiment | Observation | Decision |
|---|---|---|
| [Stage 1 priority search](../../experiments/ascent/README.md) | On 36 fresh scenarios the v3 policy averaged 54.78, v4 averaged 56.43 and v4+ averaged 56.57. The small tree ensemble added only 0.14 over v4. | Keep the measured policy as a lab comparator. A larger classifier showed no development advantage. No evidence here establishes gains in the stage 4 service. |
| [Longer runs](../../experiments/horizon/README.md) | A feature learned for a 90-day horizon stayed active too long. Removing its extra weight beyond 90 days moved the mean from 63.12 to 63.60 on 12 held-out 120/180-day cases. | Test more durations. An endpoint assumption can bias a policy even if it never reads a seed. |
| [3.3 service replay](../../experiments/bench/dev33/stage3/README.md) | All three audits passed. Each world used the published generator. | Keep service correctness, decision loss and timing separate. No claim about hidden scenarios or contest ranking. |

## 5. What remains untested

| Priority | Question | Smallest useful next experiment |
|---|---|---|
| 1 | Does the repaired stage 4 build retain correctness at full volume? | Recheck the exact commit independently. Include a sparse and a dense dependency graph, late events and import continuity. Keep timeouts and failures in the record. |
| 2 | Does the factory finish without intervention? | Run from a fresh room, repository and empty memory. Verify all four handoffs, no follow-up operator messages or owner questions, and a clean rebuild. |
| 3 | Are shared maintenance windows the weak point? | Freeze two policies. Run identical new inputs across several seeds per profile. Track paired loss, worst regression and missed deadlines. Do not tune on this panel. |
| 4 | Would another model improve the team? | Compare DeepSeek with an Astra configuration in a separate rehearsal. Hold tasks, machine, roles and time budget fixed. Compare autonomous completion and product behavior before spend. No paired Astra or Kimi run is present here. |
| 5 | What is still fragile? | Exercise narrow screens with maximum-length legal IDs, instrument planner fallback counts and test read contention alongside expensive planning. Distinguish simulated process failure from physical storage failure. |

These experiments are proposals. Results from an earlier room, including any laboratory implementation, stay outside a new team's workspace.
