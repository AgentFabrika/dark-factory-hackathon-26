# How the agents built Exposure

**20 Dec · [BAND 3.13 review](band-313-2026-12-20/)** — four frozen stages passed public replay. The new quarter stopped after 88 of 90 days. The deck and video are discussion drafts.

**Development archive · 17 December 2026, 01:54 AEDT.** The three active Exposure rehearsals had each closed stages 1–3. None had closed stage 4 at capture. All three have a human message after dispatch. These records belong outside any fresh run.

[Follow one payment service through four stages](dev33/http/README.md) · [Read the architecture decisions](decisions.md) · [Inspect the R3 conversation](dev33/README.md) · [Open the event data](dev33/events.jsonl)

[Later rehearsal · Exposure 3.6](Exposure-36.md) closed all four stages after one dispatch. Its separate review found four issues that the sample checks missed.

[18 Dec · BAND results and failure traces](overnight-2026-12-18/) · 3.5 won all completed pairs. 3.7 closed four stages but timed out on replay. 3.8 stalled at startup.

[Factory5 logs and measurements](factory5/) · [Assisted Exposure through stage 4](factory5/cold-start/) · [Cachet evidence](factory5/cachet/)

## Start with a rejected build

The most informative moment came after the fourth implementation passed every published check. Times are in Melbourne on 17 December. The links go to the source events.

| Time | Who | What changed |
|---|---|---|
| [00:29:38](dev33/events.jsonl#L126) | R3Tune | Compared `a9e7dfc` to its starting policy. Loss fell by 49.74% on the development input and 65.26% on a reserved input. |
| [00:50:15](dev33/events.jsonl#L129) | R3Proof | An ordinary plan request took 1.1475 seconds with 180,000 exposures. Repeats took 1.12–1.20 seconds. The service returned 201 but missed its one-second deadline. |
| [00:50:42](dev33/events.jsonl#L130) | R3Flow | Kept the stage open and sent the problem back to both authors. The defect report arrived before the formal rejection. |
| [00:55:26](dev33/events.jsonl#L131) | R3Proof | Recorded REJECT despite 32/32 published checks, 82 unit tests, 5,920 service checks, 873 browser checks and 346 persistence checks. These counts measure different things. |
| [01:01:25](dev33/events.jsonl#L134) | R3Core | Reproduced the slow call. Building the planner input took 0.56 s, planning 0.43 s and validation 0.09 s. Those timings exclude some HTTP overhead. |
| [01:05:39](dev33/events.jsonl#L136) | R3Core | Changed the database query, covering index and validation cache in `bff0150`. Input preparation dropped to about 0.13 s. |
| [01:09:44](dev33/events.jsonl#L139) | R3Tune | Reused package and pair keys and deferred sorting until needed in `6fb6b2a`. No interface change. |
| [01:14:43](dev33/events.jsonl#L140) | R3Core | Published the replacement BUILD. The authors saw 83/83 unit tests and 0.411–0.474 s on repeated plans. The earlier measurement and decision cannot certify new code. |

## Nine rooms

Each linked folder contains a readable timeline, selected handoffs and a machine-readable event stream. Version numbers refer to team configurations. Stage numbers refer to product requirements.

| Room | What to inspect | Last recorded outcome at capture |
|---|---|---|
| [Toy 01](toy-01/) | Three roles and permission interruptions | First counter implementation reviewed |
| [Toy 02](toy-02/) | Independent counter checks | 128 additional checks recorded |
| [Toy 03](toy-03/) | Four roles, browser timing and concurrent increments | Four closures and 24 cumulative checks |
| [First Exposure](exposure/) | How the implementation and planner agreed on an interface | Accepted stage 1, missing closure |
| [3.1](dev31/) | Concurrent read performance and repeated handoff corrections | Stage 1 closed, stage 2 built |
| [3.2](dev32/) | Why a commit and a conversational handoff left the workflow waiting | Stage 1 open |
| [3.3](dev33/) | R3Core, R3Tune, R3Proof and R3Flow | Stage 4 replacement `6fb6b2a` built |
| [3.4](dev34/) | Historical reads, duplicate events and imported state | Stage 4 `2fbf413` rejected, repair `3f2f22b` followed by replacement BUILD `8b17842` |
| [3.5](dev35/) | Null validation and full HTTP timing | Stage 3 closed at `8a25031`, stage 4 work through `2816f81` |

## How to read the records

The 739 events comprise **598 BAND text entries, 107 Git commits, 18 isolated report summaries and 16 tool inputs naming sample paths**. The streams are chronological. The Markdown views select key events. UTC timestamps in JSON use the original event time, commit time or report completion time. Different clocks and one-second Git timestamps can obscure ordering. Follow commit IDs and explicit references when causality matters.

- **BAND** records use the display name, recognized role mentions, sequence within the text channel, and a SHA-256 of the original agent message. `to` only reflects structured mentions we recognized. Missing mentions do not establish that a message was private. The 3.x rooms and Toy 03 were matched to their local room bindings. The earliest rooms were identified by room names and result history.
- **Messages** retain operational text after removing identity markers and shortening paths. Human messages are timing markers only. Assignment parts keep their ordinal and digest. Duplicate specifications, permission prompts, internal notes and selected noisy or sensitive payloads have no body. No private reasoning, model sessions, credentials or raw tool output are included. Quoted historical commands are evidence, not setup instructions.
- **Git** records list reachable source commits, trees and changed files. They belong to the original per-room repositories. They are distinct from archive commits on this branch. In 3.3 a published `46381dc` was amended to `84b59e2`. The earlier announcement remains visible even though the commit left the branch history.
- **Harness** records project the top-level reviewer reports found under the development checks directory. A passing report can coexist with a rejection. Nested attempts, separate research runs and most earlier reports are outside this stream. See the [original summaries](../README.md).
- **Sample access** records come from completed OpenCode tool inputs explicitly naming a published sample path. They show that previous runs were not blind. They are a lower bound on references, not a count of cases read or evidence of a special-case solution. No hidden judge data was available.
- **Provenance** hashes permit comparison with originals held separately. The archive cannot establish authenticity on its own. A filtered trace cannot substitute for the full session export required for submission.

## Verify locally

From the archive root run the following with Python 3.12 on Linux. Neither command contacts BAND or a model provider.

```bash
python3 -B verify.py
python3 -B runs/traces/dev33/http/replay.py
```

The first command checks ordering and ties the 14 recorded closures to matching revisions and reports. The second replays 65 HTTP exchanges plus a forced process restart against four pinned Python implementations. The examples were created after the room built the code. They were never used to steer the agents.

[18 Dec · empty-start 3.9 outside BAND](offline-39-2026-12-18/) · separate from the earlier prebuilt-service comparison.
