# R3Tune stage-1 measurement protocol

Question: for the shared Counter state, is delaying mutation through a single-worker actor queue better than a direct single-lock implementation under concurrent HTTP-handler-like calls?

Reference: a sequential integer model is the oracle for sequential operations. Concurrent increments must return each integer from 1..N exactly once for N increments; reset must synchronously replace prior state, so a read immediately after reset while increments are running must be >= the seeded value.

Hypothesis H1: Under 8-thread mixed contention, the delayed actor queue reduces p99 operation latency by at least 10% versus the direct lock baseline, while preserving all correctness invariants.

Decision rule: choose actor only if it passes all correctness checks and H1 holds in a majority of paired trials with no paired p99 regression worse than 10%. Otherwise keep the simpler direct-lock baseline. Compare no third alternative unless the baseline shows an identifiable correctness or latency failure.

Inputs: paired trials use identical per-thread operation lists for both implementations (same seeds), alternating execution order by fixed RNG seed. Workload operations are 75% increment, 15% get, 10% reset with values 0..1,000,000. Inputs and timing are recorded in selection_results.json.

Reserved validation: reserved_cases.json was written before selection and is run only after decision.json freezes the choice.
