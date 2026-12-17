# Exposure 3.6 · Unattended build

**Four stages closed in 5 h 02 min from a single dispatch.** The room recorded 116 text messages through closure and four follow-ups. The initial dispatch was the only user instruction. There were no later user messages or requests for human attention through closure. The coordinator sent its own reminders when a build or measurement was missing.

The final build passed 32 isolated sample checks and a separate 56-test suite. A subsequent [90-day comparison with 3.5](../../experiments/bench/reports/Exposure-35-36.md) found that a plan request and an exposure read missed the one-second deadline in separate quarters. Treat closure as evidence that the team completed its workflow. Quarter loss and deadline compliance need separate measurements.

## Trace by stage

Times are elapsed from dispatch, rounded to the nearest minute. Sample counts include earlier stages. Each closure required a build, a measurement and an independent acceptance for the same revision.

| Stage | Elapsed | Cumulative samples | Review history |
| --- | ---: | ---: | --- |
| 1 · Service and daily plans | 2 h 34 min | 8/8 | Three rejections before the fourth build passed |
| 2 · Ecosystems and dashboard | 3 h 20 min | 20/20 | First integrated build accepted |
| 3 · Dependencies and history | 4 h 00 min | 26/26 | One rejection, then a targeted query change |
| 4 · Amendments and accepted risk | 5 h 02 min | 32/32 | An updated build aligned the planner input with the service |

## What the reviewers caught

**Stage 1.** The first build passed all eight samples. On a state with 180,000 open exposures, 49 or 50 of 50 simultaneous summary requests exceeded one second in each of three trials. The service team reused a read connection and cached summaries. Two more reviews exposed problems with team pagination, including long identifiers. A partial index let the database seek directly to open exposures in page order.

**Stage 3.** The first build passed all 26 cumulative samples. Under concurrent historical reads, a team query filtered by ecosystem still timed out. The service team changed the query to seek by deployment. The replacement build arrived 3 min 15 s after rejection. Measurement and review ran again before closure.

**Stage 4.** The planner needed to know whether a risk acceptance was active on the plan day. The service added a boolean to its internal snapshot and kept the expiry date in the public response. The reviewer checked amendments, withdrawals, late scans, acceptance expiry and state transfer from stage 3.

A final read probe used 50 simultaneous connections on a state with 180,000 exposures. The slowest reported read took 866 ms. That probe covered reads. Computing a daily plan under a changing workload exercises a separate path.

## Handoff to 3.7

The batch runner waited for all four sessions to become dormant, checked the final report and dispatched the next team automatically. The 3.7 room received one initial instruction about twelve minutes after the 3.6 stage 4 closure. Its coordinator started in a fresh workspace. The [earlier planner experiment](../../experiments/bench/reports/Exposure-37-38.md) used a shared 3.5 service and cannot establish how this new team will perform.

## Limits

This is a reconstruction from handoffs, revision history and isolated check reports. It omits room messages and test inputs. A single unattended completion does not estimate how often a fresh team will finish. The published sample checks do not measure ranking or total loss over a quarter.
