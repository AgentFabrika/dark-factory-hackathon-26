# R3Tune stage-3 backlog decision protocol

Objective: stage-3 keeps the stages 1-2 API and page unchanged and requires that 20 clients increment together with all 20 requests returning 200, exact consecutive response values, exact final count, and no transport errors or 5xx responses; bursts repeat from zero and nonzero seeds.

Question: under a simultaneous 20-client new-connection burst, does increasing the HTTP listen backlog from Python's default request_queue_size=5 to 128 remove the ~1s accept-queue tail observed in the baseline while preserving exact burst semantics?

Reference model: the frozen R3Core stage-2 server handler and Counter are loaded read-only from the frozen stage-2 folder. Baseline server class is `http.server.ThreadingHTTPServer` (request_queue_size=5). Alternative server class is `BurstHTTPServer(ThreadingHTTPServer)` from `concurrency.py` with request_queue_size=128. Both are exercised on localhost against identical burst inputs; expected results are derived from the requirement (status 200, responses seed+1..seed+20 once each, final read seed+20, no errors) independent of server implementation.

Hypothesis H1: BurstHTTPServer reduces burst accept tails: over 10 paired 20-client bursts with fresh connections and alternating order, the alternative has zero bursts with client latency >200ms and zero >500ms, while the baseline has at least one >500ms burst; the alternative preserves all exact results and has no paired latency regression >50ms.

Decision rule: choose BurstHTTPServer only if both candidates pass all dev correctness scenarios and H1 holds; otherwise keep the simpler default server and recommend no concurrency change. No third alternative is compared unless this comparison leaves an identifiable failure.

Reserved cases: reserved_cases.json is written before selection and run only after decision.json records the frozen choice and the deliverable matches the chosen SHAs.
