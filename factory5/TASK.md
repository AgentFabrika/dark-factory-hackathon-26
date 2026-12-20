@<Conductor handle from seats.json>

Build a service in stages {STAGES}, in this room (room id: {ROOM}).

- Kit: {KIT}. Workspace: {WORKSPACE}. Result repository: {RESULT}.
- Specs: {SPEC_DIR}, one file per stage (`stage-<N>.md`).
- Stage checks: {CHECKS}
  Run them in isolated mode where the spec allows. They are for wiring and verifying, not for reading to fit the code to them.
- Simulator: {SIMULATOR}
  It is stage material, not a test source. Open a stage's simulator only when that stage opens. The Optimizer and the Evaluator use it to tune and to measure, each with its own fresh seeds, on every variant.
  The result is scored on instances nobody here has seen. The decision policy decides only from what the service has been told, never from how the simulator makes its instances.
- Scoring: {SCORING}

How to work:
1. Build the stages in order. Each stage is built from its own spec, starting from the previous stage's code.
2. Read a stage's spec only when that stage opens. Do not read, ask for or act on a later spec before the folder before it is final.
3. Once a stage is closed, keep its folder unchanged.
4. Each stage folder (`stage-<N>/`) holds its complete service: one Dockerfile, one RUN.md and the source.
5. Build to the specification, not to the shipped tests.
6. Save wall-clock time: run independent work in parallel, such as reviewing while checks run. Avoid repeating work another seat has already verified. Run one check at a time, since parallel checks overload the machine and time out. Exception: in-process simulations that measure no latency may use up to 3 low-priority processes.
7. No human input follows this message. Nobody will answer questions or give approvals: decide from the specs and record a blocker if you cannot proceed.

The run ends at your last `CLOSE`, which is your final report: one line per stage with its outcome.
