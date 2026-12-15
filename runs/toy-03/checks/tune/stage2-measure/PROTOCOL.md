# R3Tune stage-2 page measurement protocol

Objective: the page at `/` must expose exactly one `[data-testid="counter-value"]` showing only the current integer and one `[data-testid="increment-button"]`; page load must read `GET /counter`; each click must send exactly one `POST /counter/increment` and display the returned value; reloading must show the server current value including increments by another client; all assets local.

Decision question: when the page's initial `GET /counter` is slow and the user clicks before it finishes, should the POST wait for that load read (baseline), or should the POST start immediately while ignoring the stale load response (alternative)?

Reference model: a real headless Chromium browser (local Chrome for Testing binary) against a controlled local HTTP server implementing the stage-2 endpoints. The server can delay `GET /counter` and capture the value at request arrival (stale response), and delay `POST /counter/increment`. Expected behavior is checked independently by the harness from the DOM, request log, and server state, never from page internals.

Baseline: R3Core's stage-2 page from commit d275f4c32ceb0d4720d7869dfd7de1d50c515637 (promise chain starts POST only after the load GET resolves).

Alternative: same markup/CSS; POST starts immediately and is serialized only against other clicks; a `hasIncremented` flag prevents the late load GET response from overwriting a newer click result.

Hypothesis H1: under a 400 ms delayed stale `GET /counter` and 20 ms POST, the alternative reduces click-to-displayed-value latency by at least 200 ms (median paired difference) versus baseline in a majority of 8 paired trials, with no correctness regression and no worst paired latency regression above 20 ms, while preserving exactly one POST per click and final displayed value equal to server state.

Decision rule: choose the alternative only if both candidates pass all dev correctness checks and H1 holds; otherwise keep the simpler baseline. No third alternative is compared unless the first comparison leaves an identifiable failure.

Reserved cases: reserved_cases.json is written before selection and run only after decision.json records the frozen choice and the deliverable index.html matches the chosen SHA.
