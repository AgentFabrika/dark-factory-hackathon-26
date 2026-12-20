# BAND 3.13 · Exposure · 20 December 2026

**Private review for İrem.** The four stages closed in BAND and passed a clean replay of the published checks. The frozen planner did **not** finish one fresh 90-day quarter. There is no official score or paired result against the irem branch.

> **İrem, bunlar yalnızca birlikte inceleyebilmemiz için hazırlanan taslaklar.** PDF, PowerPoint, örnek video ve konuşma metni yarışmaya göndereceğimiz içerikler değil. Asıl sunumu ve videoyu Ata ile İrem birlikte hazırlayacak. Aşağıdaki kod, Git geçmişi ve ölçümler gerçek 3.13 koşusuna ait.

[Full BAND transcript](product/room.json) · [Usage and run timeline](run.json) · [OpenCode counters](product/FACTORY.md#resource-use) · [Organizer usage file](product/usage.json) · [Paired measurements](development.json) · [Isolated replay](replay/summary.json)

[Factory design and runtime](product/FACTORY.md) · [Four mandates](product/mandates/) · [Stage 4 source](product/stage-4/) · [Original Git history](agent-history.bundle)

## How to audit this run

1. Download [room.json](product/room.json) with the **Raw** button. This is the original full export, including tool events and internal agent records. Keep it private. Its SHA-256 is `57025c28239c37631bad4f3f25a1577b26774e2490e83f12e6ca47e8d1add043`. The file contains 7,058 distinct events. The owner's two events were joining and sending the initial assignment. All 149 text events matched the BAND history by ID, sender, timestamp and content. The other 148 texts came from the four registered agents. This checks what the room recorded.
2. Search the transcript for a build revision in the table below. Inspect its verdict and the next revision in the [original Git history](agent-history.bundle). The [four original harness reports](replay/) use the final repository revision and retain the suite digests and per-suite counts. The [summary](replay/summary.json) is marked `preview` because only the published checks ran.
3. Use [development.json](development.json) to compare control and candidate losses, calls and peak request times within each pair. Stage 4 reduced total loss from 69,576,151 to 34,466,843 across 20 pairs. It won 18 and tied 2. Both full 90-day development runs were candidate-only. The [separate post-freeze result](run.json) includes an incomplete quarter and a timed-out diagnostic. Keep those outcomes separate.

## What changed after rehearsal

The previous coordinator could stop while a requested fix was still in progress. In 3.13 the agents had to bring that fix back for a new build and verdict. The team changed the operating rules before dispatch. The agents made the implementation changes during the run.

One owner assignment started four fresh seats in a fresh room and repository. The recorded text counts were 1 owner message and 148 agent messages. No attention requests were recorded. The final closure followed dispatch by about **6 h 33 min**. The first reference package took 32 min 25 s. The first integrated build took 1 h 02 min 31 s. The package receipt alone does not prove that the service ran.

## What passed

| Stage | Frozen revision | Public replay | Paired development trials | Reduction in cumulative exposure |
|---|---|---:|---:|---:|
| [1](product/stage-1/) | `8f412edc` | 8/8 | 6 | 45.29% |
| [2](product/stage-2/) | `590bcd97` | 20/20 | 6 | 52.34% |
| [3](product/stage-3/) | `39020247` | 26/26 | 6 | 56.74% |
| [4](product/stage-4/) | `4212f576` | 32/32 | 20 | 50.46% |

Each closure linked the integrated build, measurement, acceptance and isolated checks to one revision. All four folders still match the trees at closure. A separate clean replay at `4212f576` with [the original kickoff](https://github.com/band-ai/starfield-buildathon-2026/tree/eaa253c6a54a2c5bb65bc094519f5508f76f1979) claimed all four stages. The public checks are cumulative. The paired trials compare against our own implementation of the starting policy on development scenarios. Those scenarios vary by stage. Loss measures risk accumulated over time.

## Why Stage 4 took five builds

| Integrated build | Retained public report | Room decision |
|---|---|---|
| `4f057bde` | 32/32 | REJECT |
| `d2545c85` | Unverified | REJECT |
| `a9310ad3` | 32/32 | REJECT |
| `68245ead` | 32/32 | REPAIR, then REJECT |
| `4212f576` | 32/32 | MEASURE, ACCEPT and CLOSE |

The clearest review example is the change after `68245ead`. Commit `640daac` tightened import ordering and request dates in the [state engine](product/stage-4/exposure/engine.py) and added [regression tests](product/stage-4/tests/test_api.py). The final commit changed the [planner](product/stage-4/exposure/planner.py). The agents measured and reviewed the combined result before closure. The reviewer had separate responsibility but shared the same model as the other three seats.

## What failed after freeze

We tried one new interrupted-upgrade scenario with two CPUs, 3 GiB of RAM and a one-second request limit. Only one service ran at a time. The frozen service completed **88/90 days** and the reference completed **56/90**. Both stopped before audit. The candidate quarter counts as **zero**. Partial losses cannot establish a gain.

A diagnostic replay of that same scenario timed out on `POST /plans` at **1,004.36 ms** after 78 days. The original two errors did not identify the failing endpoint. The diagnostic does not count as an additional trial. The next thing to examine is plan latency near the deadline. The frozen source remains unchanged.

The dashboard matched the first 50 API rows across 60 filter checks on Stages 2–4 at 320, 390, 768 and 1440 pixels. Refresh preserved the selected filter. Invalid access hid the fleet. The due-day number still needs a clearer label.

## Review material only

- [PDF](drafts/Memory-Leak.pdf) and [editable PowerPoint](drafts/Memory-Leak.pptx) outline a possible story.
- [21-second product clip](drafts/Exposure-Demo.mp4) shows the frozen dashboard with synthetic data. It has no room footage or narration.
- [Possible script and shot list](drafts/Memory-Leak-Video.md) suggests how the two presenters could show an actual handoff, a rejection and its repair. The speakers have not recorded or approved these lines.

The team will create the final presentation and video. The [repository notes](product/README.md) and [factory notes](product/FACTORY.md) are working drafts too. The offline package check passed with the full export. The private review contains the original transcript and workspace metadata. Review them before any public release.

## Inspect the original 24 commits

Download the [Git bundle](agent-history.bundle) as a file. From its directory, run the commands below with Git. The archive commit on the Ata branch and the product revisions are distinct.

```sh
git clone agent-history.bundle exposure-313
cd exposure-313
git fsck --full
git rev-list --count HEAD
git rev-parse HEAD
git diff --stat 68245ead 640daac
git diff --stat 640daac 4212f576
```

Expect 24 commits ending at `4212f576e2772524fb1713e767198d677f909903`. The bundle preserves the original history. The [source view](product/) adds the team documents, transcript and usage file alongside the original mandates and frozen stages. The original 24 commits remain in the bundle.
