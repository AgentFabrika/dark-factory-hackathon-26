# BAND run8 · Exposure · 21 December 2026 · factory5 (branch `irem`)

The final factory5 run: five seats, one human message, all four stages closed. Kit at `df9970d`.

[Room download, unchanged](room.json) · [Result tree at the last CLOSE](product/) · [Stage ledgers](product/factory/) · [Seats' Git history](agent-history.bundle)

## Run

- One dispatch at 02:04:25 UTC in a fresh room (`Exposure-10`) and a fresh result repository; no other human message. The room holds 1 human text message.
- Seats: Conductor, Builder, Optimizer, Verifier, Evaluator. All run OpenCode, `opencode-go/deepseek-v4.1-flash`, effort high.
- Delivery time (first to last seat message): 02:04:29 → 07:13:18 UTC, about **5 h 09 min**.
- Seats' Git history is unrewritten: 52 commits by Builder (16), Conductor (31) and Optimizer (5), plus the setup commit. Verifier and Evaluator do not commit by design.

| Stage | Closed (UTC) | Duration | Final sha | Records |
|---|---|---|---|---|
| 1 | 03:18:29 | 1 h 14 min | `cf1e5c01` | reference ACCEPT + PASS 0.0%, Optimizer HANDOFF, ACCEPT + PASS |
| 2 | 04:15:46 | 57 min | `6f5f50bb` | same; 1 nudge |
| 3 | 05:31:34 | 1 h 16 min | `bbf571d1` | same; 2 nudges |
| 4 | 07:09:16 | 1 h 38 min | `3c8e37e8` | latency FAIL, FIX round 1, ACCEPT + PASS; 2 nudges |

Record counts: 16 CONTRACT, 9 BUILD, 8 ACCEPT, 7 PASS, 1 FAIL, 1 FIX round, 4 HANDOFF, 5 NUDGED, 4 CLOSE, **0 REJECT**.
Work per seat (tool calls): Optimizer 495, Verifier 416, Builder 390, Evaluator 264, Conductor 229.

## Evaluator's measurement at each CLOSE (its own fresh seeds, change in loss vs the starting policy)

| Stage | Variant: mean (worst), instances | Slowest request at max volume |
|---|---|---|
| 1 | default +52.4% (+41.9), 10 · largest (300/20/100/600/180 d) +61.5% (+56.6), 10 | 86 ms |
| 2 | default +61.8% (+52.1), 10 · largest +68.2% (+62.0), 10 | 92 ms |
| 3 | standard +57.4% (+49.0), shared +68.3% (+57.0), staggered +72.2% (+62.8), 9 each · standard 180 d +57.9%, 1 | 206 ms |
| 4 | standard +59.7% (+51.2), shared +65.5% (+56.2), staggered +70.6% (+66.3), interrupted +66.4% (+58.4), 4 each · standard 180 d +55.9%, 1 | 443 ms |

No variant was worse than the reference on any instance. All latency was measured in a container limited to 2 CPUs and 3 GB.

## What the factory caught

- **Stage 4 latency (the catch worth showing).** The Evaluator played build `261871d` on a 180-day, maximum-volume quarter and found requests over the 1 s limit: `POST /plans` up to 1.21 s and `GET /exposures` 1.30 s, reproduced on a second run. On a held quarter, any one of them would score that quarter 0. It posted FAIL with the evidence, the Conductor sent FIX round 1, the Builder fixed it in `3c8e37e`, and the slowest request dropped to 443 ms. The Verifier accepted and the Evaluator passed it.
- **No built-in rejections.** Run7 was stopped because the Verifier made "beats the reference" an acceptance item and rejected every reference build (issue #24, fixed in `df9970d`). In run8, every reference build was accepted. Every stage closed on the Optimizer's build after ACCEPT and PASS.

## Not yet in this folder

- Dev-bench scores against Ata 3.13 on the same 13 private quarters, plus a 180-day maximum-volume latency stress test of both. These are running and will be added here and to issue #19.
- `usage.json` and the OpenCode spend, after the seats are stopped.
