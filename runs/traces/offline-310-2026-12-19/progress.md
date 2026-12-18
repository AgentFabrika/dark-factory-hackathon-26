# Exposure 3.10 · offline, empty start

[Opening record](opening.json) · [Latest evidence](latest.json) · [Controller and tests](../../../infra/vm/offline310/README.md)

**Stage 1 blocked before independent review.** At 14:33 UTC on 18 December the only integrated revision was the empty starter `9ed42a1`. No BUILD or performance comparison had been recorded.

## Precheck timeout and author delivery

- At 14:12:46 UTC Proof reached the 1,550-second turn limit on its second attempt. It exited on SIGTERM after 1,550.09 seconds with 17 check files but no delivery receipt. The opening process failed. The relay permits a third attempt only after two output cutoffs. A cutoff followed by a timeout does not qualify.
- Tune delivered its first turn at 14:22:24 UTC after 58 steps. By 14:31 UTC Core had seven product files and thirteen check files. No Core receipt was present. File counts establish activity only.
- The main cycle was still active. Even if integration succeeds, the cycle requires Proof’s missing precheck before independent measurement. The failure occurred before any product verdict. No operator intervention occurred.

For the next trial, require a small executable precheck and its receipt before expanding coverage. Keep every final acceptance check in place.

## Earlier delivery risk

Core's first two responses hit the output limit at 13:52:46 and 13:57:38 UTC. Both exited with code zero and neither delivered. The relay began its third and last attempt for this turn at 13:57:38 UTC. At 14:02:17, Core had no product files. Tune had one product file and seven check files. Proof had ten check files. These counts describe work in progress only.

The relay needs both author deliveries before integration. If Core exhausts this turn, the running policy has no fourth attempt. The operator has made no changes to the running trial.

## Opening

- **Operator.** The relay sealed the matched and fresh panels at 13:41:30 UTC, before role work. Access checks covered all four roles. The operator supplied the stage brief, grouping and deferral guidance, ownership, repair policy, delivery checks and the 16-hour limit. Work began at 00:41:38 Melbourne time on 19 December. The cutoff is 16:41:38 that day.
- **Agents.** Flow returned the first interface contract in 204.02 seconds at 13:45:02 UTC. Core and Tune both received that contract and started in parallel at 13:45:33 UTC. Proof prepared checks separately.
- **Delivery failure.** Proof hit the output limit at 13:46:41 UTC after 303.48 seconds. Exit code zero did not establish delivery. The relay started a compact retry at 13:46:56 UTC. The retry was still unconfirmed at this checkpoint.

## Evidence still needed

A repair counts as evidence of adaptation only if a changed implementation improves a comparable check and preserves previous passes. A relay instruction alone proves no gain. Freeze requires BUILD, MEASURE, isolated pass, ACCEPT and CLOSE on one revision. After four freezes, evaluate the UI and compare all twelve matched quarters with 3.5. Keep unfinished cases and profile regressions visible. The fresh comparison is conditional. These are development measurements. Visual review and final selection remain open.
