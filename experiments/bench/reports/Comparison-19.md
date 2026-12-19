# Comparing the two factories · issue 19

**Proposed procedure, awaiting agreement.** [Issue 19](https://github.com/atacolak/dark-factory/issues/19) requests comparable results from two independent architectures. It does not require shared prompts. The [five-seat format](https://github.com/atacolak/dark-factory/blob/634bdd6/docs/superpowers/specs/2026-12-17-mandate-format.md) is a separate design choice. No judged run, private draw or winner is recorded here.

## Can the archived reference serve as the baseline?

It is a candidate. In the [assisted cold start](../../../runs/traces/factory5/cold-start/README.md), the external planner and the service's reference switch agreed on all eight completed 90-day comparisons. The archived service and policy digests, common input commitments, audit results and losses are checked by `python3 -B verify.py`. The two arms share service logic, including the eligibility projection and, in stages 3 and 4, the legal bundle selector. They can share a bug.

| Stage | Archived build and measurements | External and switch losses in profile order | Coverage |
| --- | --- | --- | --- |
| 1 | [3aa0f85d](../../../runs/traces/factory5/cold-start/stage-1/3aa0f85d.json) | 63,930,983 | standard |
| 2 | [73770dda](../../../runs/traces/factory5/cold-start/stage-2/73770dda.json) | 54,759,041 | standard |
| 3 | [9724c9f9](../../../runs/traces/factory5/cold-start/stage-3/9724c9f9.json) | 132,216,263 / 235,873,989 / 366,866,690 | standard / shared / staggered |
| 4 | [ee72b84c](../../../runs/traces/factory5/cold-start/stage-4/ee72b84c.json) | 262,370,048 / 291,021,663 / 429,716,041 | standard / interrupted / staggered |

The [local policy checks](../test_issue19_reference.py) exercise both implementations against hand-derived answers on nine constructed states. They cover tie order and the oldest fix, separate and shared capacity, and risk acceptance through expiry. Both paths matched all nine. These checks do not cover full histories, dependency chains, or a 90-day stage 4 shared workload. Reproduce at the repository root with `python3 -B -m unittest -q experiments.bench.test_issue19_reference`.

## Proposed agreement

1. Let the irem operator draw the private cases and the Ata operator supply the reference. Keep values, keys, errors and underlying cases outside Git and agent workspaces. Commit only the digest of the private draw before scoring. Use identical key bytes for both sides and compare the published digests.
2. Use the issue's **13** cases (3, 3, 3, 4), including both shared and interrupted in stage 4. The [earlier development panel](../../../runs/traces/overnight-2026-12-18/README.md) has 12. Average within each stage before applying weights 0.1, 0.2, 0.3 and 0.4. Report each profile separately. This estimate has no organizer cap or check-rate adjustment.
3. For each stage, use the archived source at the revision above, in a disposable copy. The external build substitutes that stage's `reference.py` for `planner.py`. The switch build uses the original planner with `reference=True`. [Verification code](../../../verify.py) records the exact assembly and hashes. Check the starting-policy specification and compare both paths with a separately implemented reference on the same private cases. Require matching audited loss on every case. If either reference times out, fails or disagrees, stop before scoring and investigate. Never discard that case or choose a new draw to improve the result.
4. Use the [shared scorer](https://github.com/atacolak/dark-factory/blob/bb3189d/tools/compare/score.py) with a pinned kickoff. Verify the stage, profile coverage, full duration and digest before each pass. Use one service at a time with 2 CPUs and 3 GiB. Publish only aggregates. Broken candidate quarters score zero. Track timeouts separately because the slowest completed response can miss a timed-out request.
5. Compare uninterrupted BAND runs with zero post-dispatch human input. Require a clean package check and a continuous isolated chain. Report stage checks, estimated stage scores, weighted estimate, broken quarters, slowest calls, delivery time, human inputs and spend by seat. Keep missing evidence unknown. Neither the assisted baseline nor a local relay qualifies as a BAND entry.

## Check the two scorer outputs

After the independent eligibility and reference checks, run the [paired reader](../compare19.py) on the operator machine. Supply the four published key digests and each side's four private JSON reports in stage order, using the scorer revision above.

```sh
python3 -B -m experiments.bench.compare19 --hashes "$H1" "$H2" "$H3" "$H4" \
  --ata "$A1" "$A2" "$A3" "$A4" --irem "$I1" "$I2" "$I3" "$I4"
```

The reader checks coverage, digests, paired starting losses and the scorer's summaries. It weights unrounded stage means, keeps zeroes for broken quarters and counts where Ata lost more or broke against a completed comparison. It trusts the scorer for individual points. It cannot establish 90-day duration, reference correctness, timeout causes, room autonomy or chain integrity from the JSON alone. Check these separately. A partial chain receives no full-panel estimate.

## Evidence for the next rehearsal

[Run 2 on irem](https://github.com/atacolak/dark-factory/blob/bb3189d/docs/handoff/2026-12-18-run2-handoff.md) reported a first reference build in 15 minutes versus 51 in run 1. The build contents and conditions changed. The evaluator was interrupted and the stage never closed. This observation motivates early startup checks. It does not establish a 36-minute gain in accepted delivery time. Neither side has supplied a complete matched row for issue 19 here.
