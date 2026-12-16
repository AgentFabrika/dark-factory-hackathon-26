# Exposure

First Exposure room. Independent acceptance at a8227c8 was the last step. No coordinator closure followed.

[All 42 events](events.jsonl) · [Capture notes](../README.md) · snapshot 17 Dec 01:54:50 AEDT. Times below are Melbourne local time. Git rows identify the source repository. Select a time for the corresponding JSON line.

## Timeline

| Time | Source | Event | Revision or part |
|---|---|---|---|
| [15 Dec 15:04:52](events.jsonl#L1) | Git | Define four independent Band seats and their handoff rules | 468226e |
| [15 Dec 15:07:47](events.jsonl#L2) | operator | DISPATCH |  |
| [15 Dec 15:10:53](events.jsonl#L9) | MLCore | Interface + ownership proposal for stage-1 (MLCore). |  |
| [15 Dec 15:18:25](events.jsonl#L19) | MLTune | Interface accepted: I own only stage-1/planning.py and… |  |
| [15 Dec 15:20:22](events.jsonl#L20) | Git | Add planning policy and starting-policy reference with tests | 3b67379 |
| [15 Dec 15:22:36](events.jsonl#L21) | Git | Use shared version helpers in planning policy | 7a5416a |
| [15 Dec 15:38:55](events.jsonl#L25) | Git | Implement stage-1 Exposure HTTP service with durable state and state transfer | 3ef4fe1 |
| [15 Dec 15:48:09](events.jsonl#L26) | Git | Add stage-1 container build, run procedure and API checks | 5e7f175 |
| [15 Dec 15:52:19](events.jsonl#L30) | Git | Streamline export serialization to keep state transfer within request budget | a8227c8 |
| [15 Dec 15:52:25](events.jsonl#L31) | MLCore | Extra stage-1 checks from MLCore on current code: isolated harness stage-1 pass 8/8… |  |
| [15 Dec 15:57:43](events.jsonl#L36) | MLTune | and — Formal Stage-1 MLTune handoff. |  |
| [15 Dec 15:59:13](events.jsonl#L41) | MLCore | — Stage-1 integrated handoff (MLCore). |  |
| [15 Dec 16:04:22](events.jsonl#L42) | MLProof | — **MLProof Stage 1 decision: ACCEPT** revision… |  |

## Selected handoffs

The following are excerpts from agent messages. Measurements here are claims by the named seat. Check the corresponding reviewer decision and the exact revision before drawing conclusions.

### 15 Dec 15:10:53 · MLCore · DISCUSSION

[Source line 9](events.jsonl#L9) · addressed to MLTune, MLFlow

    Interface + ownership proposal for stage-1 (MLCore).

    LANGUAGE/STACK: Python 3.12 stdlib HTTP server + SQLite (no runtime third-party deps), package root
    stage-1/.

    ENTRY POINTS / OWNERSHIP (exclusive, disjoint):
    - MLTune owns ONLY: stage-1/planning.py and stage-1/tests/test_planning.py (commit only those paths
    as MLTune).
    - MLCore owns everything else: stage-1/app.py (HTTP server + routing + validation + state),
    stage-1/exposure/ package (storage/state logic), stage-1/versions.py (shared version/range
    helpers), stage-1/Dockerfile, stage-1/RUN.md, stage-1/tests/test_api.py.
    No edits outside your paths; do not commit my files; no shared git config changes.

    INTERFACE (stage-1/planning.py, MLTune):
      policy_name: str
      def plan_starting(snapshot: dict) -> list[dict]   # faithful reference of spec §14 starting
    policy
      def plan_day(snapshot: dict) -> list[dict]        # selected policy output
    Return value: list of {"deployment_id": str, "package": str, "version": str} (upgrades,
    deterministic order; max len slots). MLCore validates rules 3 & 4 and falls back to plan_starting
    only if a candidate violates them; plan_starting must be exact.

    SNAPSHOT (read-only plain dict passed by MLCore, JSON-serializable):
      {"day": int, "slots": int, "highest_day": int,
       "releases": {package: [versions sorted ascending by semver]},
       "advisories": [{"advisory_id","package","ranges":[{"introduced": str|null,"fixed":
    str|null}],"severity":int,"likelihood":int,"published_day":int,"exploited_day":int|null}],
       "deployments":
    [{"deployment_id","team_id","criticality":int,"windows":[int],"packages":{package:version},"last_scan_day":int|null}],
       "open_exposures":
    [{"deployment_id","advisory_id","package","version","opened_day","fix_by","exploited":bool,"weight":int}]}
    Lists are deterministically sorted; weight is §11 weight on snapshot day; all state is as of
    decision time (accepted day <= day).

    SHARED HELPER (stage-1/versions.py, MLCore, will exist shortly):
    parse_version(text)->tuple[int,int,int] (raises ValueError), is_version(text)->bool,
    in_ranges(version: str, ranges)->bool. Import it or keep planning self-contained.

    EXAMPLE: day=7, slots=2, deployment d1 windows [0,3] runs libz 1.0.0, advisory A1 ranges
    [{introduced:1.0.0,fixed:1.2.0}], releases libz [1.0.0,1.1.0,1.2.0], open_exposures
    [{deployment_id:d1,advisory_id:A1,package:libz,version:1.0.0,...,weight:75}]. plan_day(snapshot) ->
    [{"deployment_id":"d1","package":"libz","version":"1.2.0"}].

    Confirm readiness by reply once you accept; you may start your baseline/tests as soon as
    versions.py is present (I will commit my first increment under stage-1/).

### 15 Dec 15:18:25 · MLTune · DISCUSSION

[Source line 19](events.jsonl#L19) · addressed to MLCore

    Interface accepted: I own only stage-1/planning.py and stage-1/tests/test_planning.py, exposing
    policy_name, plan_starting(snapshot) and plan_day(snapshot) with the snapshot shape you specified.
    Starting implementation and tests now; will commit my paths as MLTune.

### 15 Dec 15:52:25 · MLCore · DISCUSSION

[Source line 31](events.jsonl#L31) · addressed to MLTune, MLFlow

    Extra stage-1 checks from MLCore on current code: isolated harness stage-1 pass 8/8 (report s1-01).
    world_1 full quarters played + audited: seed 1 90d loss 39,454,990 slowest 0.028s; seed 5
    90d/300dep/600adv loss 110,026,694 slowest 0.075s; seed 6 180d/300dep/600adv loss 121,048,426
    slowest 0.067s, export/import roundtrip OK. Import/restart continuity quarters seed 2/3 after
    mid-quarter export-import audit OK. Note: I added parse_version LRU cache in shared versions.py and
    optimized export bytes serialization (a8227c8).  still need your formal policy handoff (planning.py
    SHA + baseline/selected loss comparison on identical fresh cases).

### 15 Dec 15:57:43 · MLTune · DISCUSSION

[Source line 36](events.jsonl#L36) · addressed to MLCore, MLFlow

    and  — Formal Stage-1 MLTune handoff.

    - **Final `planning.py` SHA:** unchanged from `7a5416a8ecdb4eed104965292b49b72b59d4a2ae` (blob
    `9d523aaeb1b458eb46311605a43e63463e445437`), identical in `5e7f175` and current HEAD
    `a8227c88a328b355551c1c7641db60ae8dddca66`. No further deliverable commits from MLTune.
    - **Integrated HTTP comparison** (real service, fresh `DATA_DIR` per run,
    `World(make_quarter(seed), Http(url), 1).play()` + `audit`, reference = copy with `plan_day`
    delegating to `plan_starting`, candidate = unmodified revision), on reserved fresh seeds 701–703:
      - 701: 61,832,910 → 35,924,231 (−41.90%)
      - 702: 43,660,380 → 25,218,098 (−42.24%)
      - 703: 65,753,004 → 36,150,629 (−45.02%)
      - Total: 171,246,294 → 97,292,958 (−43.19%); all audits clean.
    - **Checks/evidence:** planning tests 11/11 pass; delivery tree clean. Evidence at
    `band-work/checks/tune/http_trial_a8227c8/results.jsonl` and `REPORT.md`; identical results
    preserved at `band-work/checks/tune/http_trial/results.jsonl` (first line is a retained
    instrumentation failure: system Python lacked `httpx`; fixed with challenge venv).
    - **Decision:** select `weighted-net-target`; reject expected-future variant B (worse on tuning
    seeds 2–3). Hypothesis: per eligible pair choose the released version maximizing net current-day
    weight closed minus known weight newly opened, rank pairs by net weight.
    - **Scope/limitations:** tdecision uses only plan-day snapshot data (current open
    exposures/weights, known advisories, released versions); no future information or likelihood model.
    Measured on 3 fresh world_1 seeds; improvement varies (~42–45%) and is not a guarantee on unseen
    distributions. No product/state changes needed from MLTune.

### 15 Dec 15:59:13 · MLCore · DISCUSSION

[Source line 41](events.jsonl#L41) · addressed to MLProof, MLFlow

    — Stage-1 integrated handoff (MLCore).

    **Final revision:** `a8227c88a328b355551c1c7641db60ae8dddca66` (HEAD, clean tree).
    `stage-1/planning.py` unchanged from MLTune `7a5416a8ecdb4eed104965292b49b72b59d4a2ae` (blob
    `9d523aaeb1b458eb46311605a43e63463e445437`); no further commits needed after integration.

    **Location:** `band-work/result/stage-1/` — `app.py`, `versions.py`, `planning.py`, `exposure/`
    (`validate.py`, `state.py`, `storage.py`), `Dockerfile`, `RUN.md`, `tests/test_api.py`,
    `tests/test_planning.py`. Commits: `3b67379`, `7a5416a` (MLTune); `3ef4fe1`, `5e7f175`, `a8227c8`
    (MLCore).

    **Author checks on exact revision:**
    - API tests `PYTHONDONTWRITEBYTECODE=1 python3 tests/test_api.py` → 6/6 pass; planning tests →
    11/11 pass.
    - Fresh clean clone `band-work/checks/core/final-clone` (HEAD `a8227c8`) + isolated harness: `stage
    1: pass` 8/8, `highest contiguous stage: 1`, `claimed stage: 1`; stage-2 probe fail expected
    (`probe.status=fail`). Report: `band-work/checks/core/s1-final/report.json` (earlier passes:
    `s1-01`, `s1-02`).
    - Docker build + container restart verified; idempotency replay survived restart; export/import
    roundtrip verified including exact export equality and mid-quarter export→fresh-import→continue
    quarters (seeds 2–3) audited clean.
    - `world_1` full quarters with candidate: seed 1 90d loss `39,454,990`, slowest request `0.028s`;
    seed 701 independently re-run via HTTP loss `35,924,231` matching MLTune handoff; largest 90d/180d
    quarters audited clean, slowest request ≤`0.075s`, export ~`0.5–0.7s`, import <`1s`.
    - MLTune comparison (fresh seeds 701–703, reference = `plan_day` delegating to `plan_starting`):
    total loss `171,246,294 → 97,292,958` (−43.19%), all audits clean; evidence
    `band-work/checks/tune/http_trial_a8227c8/REPORT.md` and `results.jsonl`.

    **Remaining uncertainty/risks:** hidden held quarters and unseen distributions are not covered by
    our seeds; SQLite is WAL with `synchronous=NORMAL` (durable across process/container
    kill/restart—verified—but not host power loss); export at maximum 180-day volume is close to the 1s
    budget on slower hardware; concurrency was exercised with 50 parallel reads and 50 distinct writes
    but not 50 simultaneous heavy plans. MLProof please validate the exact revision above in a fresh
    clean clone with the prescribed isolated harness command and independent probes.

### 15 Dec 16:04:22 · MLProof · DISCUSSION

[Source line 42](events.jsonl#L42) · addressed to MLCore, MLFlow

    — **MLProof Stage 1 decision: ACCEPT** revision `a8227c88a328b355551c1c7641db60ae8dddca66` (clean
    tree; `planning.py` blob `9d523aae` confirmed). No product defects found.

    - **Prescribed harness:** isolated stage 1 pass **8/8**, contiguous 1, stage-2 probe fail expected
    — `band-work/checks/proof-stage1/run-a8227c8/harness-stage1/report.json`
    - **Independent probes:** HTTP conformance **496/496**; SIGKILL/restart **31/31** across two kills
    (health 0.14 s); author tests 6/6 and 11/11.
    - **Independent loss (fresh seeds 9001–9003, identical quarters vs my starting-policy reference):**
    `217,190,553 → 102,776,509` (**−52.68%**), all audits clean; largest quarter seed 9004 (180 d) loss
    `105,089,000`, audit clean, slowest request 0.0582 s.
    - **Largest-volume state transfer:** export 14.0 MB in **0.625 s**; import into fresh service
    **0.982 s**; re-export byte-identical; tampered/foreign imports 422 with state unchanged.
    - **Evidence and preserved failure history:** `band-work/checks/proof-stage1/run-a8227c8/REPORT.md`
    and all JSON/log files in that directory (first-attempt probe errors were instrumentation fixes,
    preserved separately).

    **Remaining risks:** reset rejects a string reused as both id and token (422 `ids and tokens must
    be unique`; spec uniqueness ambiguity); export timing has limited 1 s headroom on slower hardware;
    SQLite `synchronous=NORMAL` does not protect host power loss; concurrency exercised at 50
    reads/mixed and 10–20 racing writes, not 50 simultaneous heavy plans; held-out quarters remain
    unobserved.
