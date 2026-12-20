# Memory Leak · Exposure

> **Working notes for team review.** The team will write the final documents. See the [3.13 results and original history](../README.md).

Team Memory Leak · Ata and İrem · Dark Factory Hackathon 2026 · BAND run 3.13

Exposure helps an operations team choose which software upgrades to make with limited maintenance slots. The simulator measures the daily risk left on the fleet. Critical deployments, severe advisories, active exploitation and overdue fixes raise that risk. The loss is a sum of weighted exposure over time, with no dollar conversion.

## Start with a rejected build

Find `4f057bde` in the BAND room and in Git. All 32 published checks passed on that Stage 4 build. NXProof rejected it. Compare the subsequent import validation changes with the accepted revision `4212f576`. In particular, `640daac` tightened ordering and request history checks and added regression tests. The four seats closed the stage on their fifth integrated build.

- [FACTORY.md](FACTORY.md) explains how we configured the seats, what they cost and why a correction needs a new review. Its appendix contains the runtime tools.
- [mandates/](mandates/) contains all four role instructions. Search the [unaltered BAND export](room.json) for each full Git revision to match review to code.
- The [organizer usage report](usage.json) covers Codex and Claude Code. All four seats ran OpenCode, so the file records zero supported sessions. See [the measured usage](FACTORY.md#resource-use).
- Each stage is a self-contained service. The table shows cumulative published checks in a clean isolated replay of `4212f576`. Earlier stage trees are identical to the versions closed in the room.

| Folder | What changed | Closure | Checks |
|---|---|---|---:|
| [stage-1](stage-1/RUN.md) | Fleet state, patch plans and durability | `8f412edc` | 8/8 |
| [stage-2](stage-2/RUN.md) | Four ecosystems, shared upgrade slots and dashboard | `590bcd97` | 20/20 |
| [stage-3](stage-3/RUN.md) | Dependencies, compatible bundles and past state | `39020247` | 26/26 |
| [stage-4](stage-4/RUN.md) | Revisions, late scans, accepted risk and failed upgrades | `4212f576` | 32/32 |

## Run the final service

From the repository root, run the following in a terminal with Docker.

```sh
docker build -t memory-leak-exposure-4 ./stage-4
docker run --rm --cpus 2 --memory 3g -p 127.0.0.1:8080:8000 -e PORT=8000 memory-leak-exposure-4
```

Open http://127.0.0.1:8080/dashboard. The page starts empty. Use the operations token of a fleet you have initialized through the event simulator. The service needs no external assets. The Stage 4 RUN.md still uses the previous stage's heading and Docker tag. Its build context is the current directory. The distinct tag above avoids replacing the Stage 3 image.

## Reproduce the checks

Use the [organizer checkout](https://github.com/band-ai/starfield-buildathon-2026/tree/eaa253c6a54a2c5bb65bc094519f5508f76f1979) with its Python 3.12 environment and Docker. From that checkout, set ENTRY to the absolute path of this product directory in a fresh clone. OUT must not exist.

```sh
python -m harness check "$ENTRY" --track exposure
python -m harness run --track exposure --repo "$ENTRY" --all --mode isolated --out "$OUT"
```

The public suite covers a subset of the specification. In a separate 90-day simulation after the freeze, the final service stopped after 88 days. A diagnostic replay hit the one-second plan deadline. See [the evaluation limits](FACTORY.md#evaluation-limits) before interpreting development results.
