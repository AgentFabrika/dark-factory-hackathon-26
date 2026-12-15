# R3Tune stage-4 mixed-amount decision protocol

Objective: `POST /counter/increment` accepts optional `by` (integer >= 1); absent/`{}`/`{"by":1}` adds 1; invalid `by` (0, negative, string, fraction, bool/null) must be rejected with no value movement; the page stays unchanged; 20 concurrent clients with `by` 1..20 move the counter by exactly 210 and no two receive the same returned value.

Decision question: should `increment(by)` hold one lock across validation-adjacent read, addition, and store (baseline), or split read and write into separate lock acquisitions with a small yield between them (alternative) to shorten lock hold time?

Reference model: a sequential integer model defines expected sequential results: increment(by) adds exactly by and returns the new value; invalid by raises without changing state. For a 20-client burst of by values 1..20 from seed S, an atomic implementation must return 20 distinct values, end at S+210, and the differences between the sorted returned values plus the first offset from S must be exactly the multiset 1..20; any duplicates or wrong final total are invalid outputs.

Baseline: `baseline_counter.py` Counter with one `threading.Lock` held over `self._value += by` and return; validation before the lock rejects bool/non-int with TypeError and integers <1 with ValueError without touching state.

Alternative: `alternative_naive.py` NaiveCounter with the same validation and public interface, but it reads the current value under the lock, releases the lock, yields 0.2 ms, computes current+by, then stores under the lock.

Hypothesis H1: the split read/write alternative preserves exact mixed-amount burst results (totals, distinct returned values, amount multiset) while potentially reducing lock hold time, with no regression beyond the baseline's latency.

Decision rule: choose the atomic single-lock baseline unless the split alternative passes every dev correctness check and every paired burst trial with exact totals and distinct responses and no worse latency. Any lost amount or duplicate returned value rejects the alternative immediately.

Reserved cases: reserved_cases.json is written before selection and run only after decision.json freezes the choice and deliverable stage-4/counter.py matches the chosen SHA.
