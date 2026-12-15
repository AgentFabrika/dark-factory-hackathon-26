# MLTune Stage 1 planning-policy experiments (outside deliverable)

Reference: spec §14 starting policy (`reference_plan_upgrades`).
Hypothesis: choosing, per eligible (deployment, package) pair, the released newer version
that maximizes net current-day weight closed (closing multiple open exposures, avoiding
newly opening known exposures) and ranking pairs by that net value lowers quarter loss
while keeping plans valid and fast.

Offline smoke/tuning (in-process service `offline_service.py`, world_1 default quarters):
- seed 1 (smoke, earlier draft): ref 71,929,400; expected-future draft 61,237,520.
- seed 2: ref 71,666,129; A (smart version, current-weight net) 34,422,927;
  B (expected-future + likelihood, horizon 60) 46,521,748.
- seed 3: ref 79,355,806; A 38,188,065; B 46,531,932.

Decision before validation: choose A (simple net current-weight pair/version selection).
B was rejected: it regressed against A on both tuning seeds and is more complex/slower.

Fresh independent validation seeds reserved before running them: 701, 702, 703.
These seeds were never used in development/tuning. Final measurement must be repeated
against the real integrated HTTP service on identical quarters for reference and candidate.

Fresh independent validation (seeds reserved before tuning selection), same in-process
service for both policies, world_1 default quarters:
- seed 701: reference 61,832,910; candidate 35,924,231
- seed 702: reference 43,660,380; candidate 25,218,098
- seed 703: reference 65,753,004; candidate 36,150,629
All audited clean; candidate better on every fresh seed (about 42-45% lower loss).
