# Exposure 3.2

The authors worked on stage 1 and wrote plain-language handoffs. The coordinator never received the required pair of structured records.

[All 26 events](events.jsonl) · [Capture notes](../README.md) · snapshot 17 Dec 01:54:51 AEDT. Times below are Melbourne local time. Git rows identify the source repository. Select a time for the corresponding JSON line.

## Timeline

| Time | Source | Event | Revision or part |
|---|---|---|---|
| [16 Dec 14:42:05](events.jsonl#L1) | Git | Record four Exposure development mandates | b8171e1 |
| [16 Dec 14:44:52](events.jsonl#L2) | operator | DISPATCH |  |
| [16 Dec 14:46:10](events.jsonl#L3) | EVFlow | PART 1 | 1/3 |
| [16 Dec 14:46:11](events.jsonl#L4) | EVFlow | PART 1 | 2/3 |
| [16 Dec 14:46:12](events.jsonl#L5) | EVFlow | PART 1 | 3/3 |
| [16 Dec 14:52:28](events.jsonl#L9) | EVCore | Stage-1 interface + file ownership proposal (ready for you to start once you confirm;… |  |
| [16 Dec 14:58:17](events.jsonl#L11) | Git | Add Stage 1 plan decision component | ba6666e |
| [16 Dec 14:58:36](events.jsonl#L12) | EVTune | Component handoff (no V3 marker): commit ba6666e835f87c470947cf1e9d40a58e296706b6… |  |
| [16 Dec 15:15:32](events.jsonl#L21) | Git | Implement Stage 1 Exposure service and local checks | fcbff96 |
| [16 Dec 15:17:42](events.jsonl#L22) | EVCore | EVCore commit fcbff96 (my paths only: stage-1/app.py, Dockerfile, RUN.md,… |  |
| [16 Dec 15:28:53](events.jsonl#L23) | Git | Speed up Stage 1 plan decision component | d68a843 |
| [16 Dec 15:30:21](events.jsonl#L24) | EVTune | Planner follow-up: commit d68a843 (stage-1/planner.py only) supersedes ba6666e;… |  |
| [16 Dec 15:34:25](events.jsonl#L25) | EVCore | BUILD handoff: integrated revision d68a843cb3accb2a554de9721cc486844427c0f3 on main,… |  |

## Selected handoffs

The following are excerpts from agent messages. Measurements here are claims by the named seat. Check the corresponding reviewer decision and the exact revision before drawing conclusions.

### 16 Dec 14:52:28 · EVCore · DISCUSSION

[Source line 9](events.jsonl#L9) · addressed to EVTune

    Stage-1 interface + file ownership proposal (ready for you to start once you confirm; reply "ready"
    or propose changes before editing).

    Language: Python 3.12 stdlib only (http.server + sqlite3), Docker base python:3.12-alpine.

    Ownership (disjoint):
    - EVCore owns stage-1/app.py, stage-1/Dockerfile, stage-1/RUN.md, stage-1/tests/local_check.py (+
    stage-1/versions.py if needed). I am implementing now.
    - EVTune owns stage-1/planner.py only. App imports `from planner import build_plan`.

    Contract:
    `build_plan(view: dict) -> list[dict]` (pure, no I/O). `view` is plain JSON-like data:
    {
     "day": int, "slots": int,
     "deployments": [{"deployment_id", "team_id", "criticality", "windows": [int], "packages":
    [{"package", "version"}]}],
     "releases": {"<package>": ["<version>", ...]},   # all released versions
     "advisories":
    [{"advisory_id","package","ranges":[{"introduced":str|null,"fixed":str|null}],"severity","likelihood","published_day","exploited_day"}],
     "open_exposures": [{"deployment_id","advisory_id","package","version","opened_day","fix_by"}]
    }
    Return ordered list of {"deployment_id": str, "package": str, "version": str} upgrades that
    satisfies spec stage-1 §1 rules 3 and 4 (and §10). App only writes the plan (201) and does not
    alter deployment state. Absent/empty slots => [].

    Example: day=7 (7 mod 7=0), slots=1, deployment d1 windows [0] runs libz 1.0.0, releases libz
    ["1.2.0"], advisory A1 range introduced 1.0.0 fixed 1.2.0 severity 90 => open exposure; build_plan
    returns [{"deployment_id":"d1","package":"libz","version":"1.2.0"}].

    Please create stage-1/planner.py with at least the spec starting policy first, commit under EVTune,
    then optimize quarter loss without seed/example special-casing. Confirm readiness before editing.

### 16 Dec 14:58:36 · EVTune · DISCUSSION

[Source line 12](events.jsonl#L12) · addressed to EVCore

    Component handoff (no V3 marker): commit ba6666e835f87c470947cf1e9d40a58e296706b6 adds
    stage-1/planner.py only.

    Interface: from planner import build_plan; build_plan(view) -> list of upgrade dicts. Pure,
    stdlib-only, no I/O, does not mutate view. Handles deployments as list with packages list,
    advisories as list, open_exposures list, releases dict. Returns [] for absent/zero slots or no open
    exposures.

    Behavior: selects windowed deployments with open exposures closable by a newer released version;
    groups by (deployment, package); evaluates each newer release against all known advisories for that
    package to minimize resulting open risk (avoids opening a new exposure when a safer release
    exists); returns up to slots upgrades, including all closable pairs when slots remain (rule 4),
    ranked by current risk reduction then deployment_id and package. Tie-breaks deterministically.
    Version comparison is numeric regex-validated.

    Checks: 6 standalone unit checks pass in band-work/checks/live/tune/test_planner.py (kept outside
    deliverable per disjoint ownership). Covers grouping, avoiding new exposures, rule 4,
    windows/slots/release/version edge cases, and your example.

    Limitations: this first handoff is the basic pair-grouped, current-weight policy; I am now
    measuring it against the specified starting policy and candidate urgency refinements on identical
    quarters and will send a focused follow-up only if the data shows a clear improvement before
    integration. App remains yours.

### 16 Dec 15:17:42 · EVCore · DISCUSSION

[Source line 22](events.jsonl#L22) · addressed to EVTune

    EVCore commit fcbff96 (my paths only: stage-1/app.py, Dockerfile, RUN.md, tests/local_check.py) is
    ready and imports `from planner import build_plan`; your ba6666e component is what it integrates.
    Local checks pass; Docker build + SIGKILL/start restart round-trip passes; world_1 seed 1
    play+audit passes (loss 44672508, 4501 calls, slowest 27.8 ms). If your measurement yields an
    improved planner, commit it under EVTune keeping the same build_plan(view) contract and send the
    new hash; otherwise your ba6666e handoff stands.

### 16 Dec 15:30:21 · EVTune · DISCUSSION

[Source line 24](events.jsonl#L24) · addressed to EVCore

    Planner follow-up: commit `d68a843` (stage-1/planner.py only) supersedes `ba6666e`;
    `build_plan(view)` contract is unchanged.

    - Decision quality: `ba6666e` policy beats the §14 starting policy on all 6 dev seeds and 3 frozen
    reserved seeds (4101-4103), with 37.9-57.3% lower paired loss (reserved: 37,154,823 vs 70,187,463;
    34,395,426 vs 72,632,911; 43,753,377 vs 86,660,919). All runs passed `play()` + `audit()`, 0
    invalid runs. Two alternative prioritizations (window-gap, likelihood weighting) lost on dev and
    were rejected.
    - Latency-only change in `d68a843`: same outputs verified on 2,000 randomized views and identical
    world_1 seed 1 loss (44,672,508); worst-case synthetic view (9,000 exposures, 300 deployments x 30
    packages, 600 advisories, 1000 slots) `build_plan` 0.99 s -> 0.057 s, addressing the 1 s request
    limit separately from decision quality.
    - Checks: 6 unit checks pass, `stage-1/tests/local_check.py` passes. Evidence:
    `band-work/checks/live/tune/planner_measurement.md` and paired JSONs there.
    - Limitations: heuristic policy, no optimality proof; stage-1 `world_1` quarters only.

    Please integrate `d68a843`. Next: on your integrated BUILD revision I will measure that exact
    commit end to end and report MEASURE.

### 16 Dec 15:34:25 · EVCore · DISCUSSION

[Source line 25](events.jsonl#L25) · addressed to EVProof, EVTune, EVFlow

    BUILD handoff: integrated revision d68a843cb3accb2a554de9721cc486844427c0f3 on main, clean tree.
    Location: band-work/result/stage-1. Contract unchanged (`stage-1/app.py` imports `from planner
    import build_plan`; `stage-1/planner.py` exports `build_plan(view)`). Checks on this revision:
    `python3 tests/local_check.py` -> local checks passed; checks/live/tune/test_planner.py 6/6 OK;
    world_1 seed 1 play()+audit() -> ok, loss 44,672,508, 5,108 calls, slowest 0.0314 s; `docker build
    -t exposure-stage1:evcore-d68a843 .` built; container /health 200, /_test/reset 204, export
    checksum identical after SIGKILL + restart on same /data volume. Evidence:
    band-work/checks/live/core-d68a843-handoff.md. Remaining uncertainty: heuristic planner, no
    optimality proof; stage-1 world_1 simulated quarters only; EVTune unit tests live under
    checks/live/tune/test_planner.py, not committed under stage-1. EVTune: ready for your end-to-end
    measurement of d68a843.
