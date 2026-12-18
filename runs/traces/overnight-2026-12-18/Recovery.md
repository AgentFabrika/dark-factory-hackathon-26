# Replay of the overnight failures · 18 December 2026

The original [room, quarter and queue records](README.md) are unchanged. The operator selected two existing revisions, replayed them in fresh development roots, and repeated two previously measured panel entries. No service code or room instructions changed during these replays. The tests cover the evaluation infrastructure. No agent received corrective advice or demonstrated an autonomous repair here.

## One decision per revision

[Container replay](recovery.csv) · [Worker](../../../infra/vm/evaluate.py) · [Tests](../../../infra/vm/test_rehearsal.py)

The 3.8 build returned a terminal startup failure in 69.46 seconds. Its stage claim remained null. The 3.7 control passed in 9.86 seconds. Resubmitting each request left one execution and one receipt per revision. Previously 319 errors accrued on one 3.8 revision. A negative receipt now gives the team a chance to repair the next revision. A positive one still requires complete, clean checks. Raw runner output stays private.

Reading the existing room with the lead sender check and the [stop parser](../../../infra/vm/room_state.py) now returns `stopped`. The original overnight record says `stalled`. The parser accepts a leading BAND mention and rejects quoted stop commands.

## Which requests finished

The [timing replay](timing-replay.csv) reused the corresponding [panel rows](quarters.csv). The 3.5 control repeated the same loss over 90 days. In the 3.7 stage 3 replay, the largest recorded response time was 0.25067 seconds. A POST timed out and the quarter failed. Recording only the slowest completed response concealed that distinction. Failed runs keep an empty loss and count against completion. This replay does not identify the cause inside the service.

## What moves forward

Keep 3.5 as the current Exposure reference. A candidate must close without operator help, pass every stage check, and finish every matched quarter within the service limits before comparing losses. Report performance by workload and include failures. Repeat the comparison with fresh inputs for finalists. A room closure alone earns no promotion.
