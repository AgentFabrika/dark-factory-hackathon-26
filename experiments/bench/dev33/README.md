# Exposure · development run 3.3 · 16 December 2026

We tested decision quality in the public stage 1 simulator and measured two service fixes. A competition run needs a fresh room, clean repository and empty history. Keep this directory, earlier code and measurements outside the new agents' workspace.

## Decision quality

For each 90-day world, we rounded the percentage reduction from baseline loss to one decimal place before averaging. All final state audits passed. These local scores cover stage 1 only.

| Policy | 12 development worlds | 12 held-out worlds |
|---|---:|---:|
| 3.2 · `d68a843` | 47.975 | — |
| 3.3 · `84b59e2` and component change `86ffb52` | 51.033 | 49.000¹ |
| Weight by time to next maintenance day | 44.275 | — |
| Wait time and deadline | 44.458 | — |
| Wait time and projected risk | 43.475 | — |
| Wait time, risk and daily discount | 49.908 | — |
| Prioritize weekend-only deployments | 52.267 | — |
| Lower priority for targets with residual risk | 53.142 | — |
| Both rules | 54.258 | 51.875 |
| Both rules plus a 14-day risk estimate | **55.058** | **53.158** |
| Previous lab reference v4+ | 58.025² | 56.000 |

¹ Only `86ffb52` ran on the held-out set. Both 3.3 versions produced identical daily decision digests and losses on 12 development and two calibration worlds.

² Development results come from `fresh_http` in [Exposure-72.csv](../../ascent/Exposure-72.csv). We reran v4+ on the held-out set.

- **Development seeds 340001–340012.** Each of the first four variants lost 12/12. Limited weekend capacity and target versions that retained known exposures explained more of the outcome in this simulator.
- **Held-out seeds 962241–962252.** We froze the two-rule policy, its 14-day variant, 3.3, the baseline and v4+ together. We made no changes after seeing the results. The 14-day variant beat 3.3 in 12/12 by 1.0 to 7.6 points. It beat the two-rule policy in 9/12 with a worst difference of −0.8. v4+ stayed ahead in all 12.
- **Calibration and records.** Seeds 1 and 4242 were for calibration only. The [198 rows](worlds.csv) comprise 42 base comparisons, 96 variants and 60 held-out runs. Each decision digest is SHA-256 over 90 days of plans serialized as uncompressed JSON with sorted keys, comma and colon separators and no extra whitespace.
- **Information available.** The [first variants](ablate.py) and [second group](scarcity.py) use temporary copies of the same revision. The 14-day estimate uses time since publication and conditional probabilities for events yet to occur. Decisions use only information available at the time. The planner receives no future events or seeds.

## Service review

BUILD and MEASURE for `84b59e2` reached the correct recipients. At 17:21 Melbourne time, the reviewer rejected it over two defects the isolated samples had missed. Work stalled until one operator message at 18:12. We classify this run as assisted.

The [evidence summary](evidence.json) contains structured results only. On a copy with 180,000 open exposures, each of three requests returned 300 actions. These are three individual timings on one machine. The sample is too small to estimate percentiles.

| Revision | Three requests in seconds | Malformed imports |
|---|---|---|
| Initial 3.3 | 1.495 / 1.476 / 1.471 | 4 × 500 |
| Component change alone | 1.571 / 1.435 / 1.369 | 4 × 500 |
| Core fix [8baf290](8baf290.patch) | 0.900 / 0.614 / 0.592 | 4 × 422 |
| Extra Core index [ab64767](ab64767.patch) | 0.482 / 0.513 / 0.475 | 4 × 422 |
| Lab service fix | 0.481 / 0.463 / 0.471 | 4 × 422 |
| Lab fix and 14-day policy | 0.442 / 0.438 / 0.495 | 4 × 422 |

Every version returned the same response digest per day in the stress case. For import tests, we recomputed the document checksum and submitted the wrong type for each of four fields. None changed existing state.

The lab fix reads required fields once, avoids an extra deep copy and validates ID types before dictionary lookup. TCP_NODELAY avoids delays for small replies on persistent connections. The socket change alone cut quarter 1 from 224.19 to 23.04 seconds, but the dense request still exceeded one second. With the full service fix, the two quarters took 24.18 and 24.48 seconds with unchanged request counts and losses.

Both lab services passed 8/8 isolated stage 1 tests in separate reports. HTTP losses for the 14-day policy matched offline measurements on 340001, 962241 and 962242. These observations cover three worlds only. A lab test cannot close a BAND stage.

## Reproduce

[stage-1](stage-1) contains the service and tests at `86ffb52`. The first two comparators are [dev32.py](dev32.py) and [initial.py](initial.py). The [lab patch](horizon.patch) targets this copy only. Run from this directory on Linux. The first two commands simulate in temporary directories. The default sample plays 19 quarters. A full run can take several minutes.

```bash
python3 -B replay.py --jobs 4
python3 -B replay.py --jobs 4 --all
tmp=$(mktemp -d)
cp -R stage-1 "$tmp/"
patchfile="$PWD/horizon.patch"
(cd "$tmp" && git apply --unidiff-zero "$patchfile" &&
  cd stage-1 && PYTHONPATH=. python3 -B -m unittest discover -s tests -q)
```

The patch reconstructs the experimental service files. The test directory also includes a later component load test. The local suite has 26 tests and the archived isolated lab copy had 25. Timings depend on VM load. Summaries came from private VM records. The archive excludes original room history, keys, user data and databases.

## Load an empty database

Three timely plans on a populated database cannot establish end-to-end reliability. The [cold-load test](cold.py) sends 3,000 releases, 300 scans and 600 advisories to an empty database, creating 180,000 exposures. After summary and list reads it requests the first plan with 300 upgrades. Each request has a one-second target. The test client waits longer to measure late replies. Times below are seconds, paired in order.

| Implementation and environment | Slowest write per load | First plan |
|---|---|---|
| 8baf290 · development VM | 1.062 | 1.022 |
| 8baf290 · isolated Docker, 1.5 CPUs | 3.843 / 1.526 / 0.454 | 0.790 / 0.769 / 0.794 |
| Extra index trial · development VM | 1.798 / 0.180 | 0.363 / 0.373 |
| Lean layout · lab VM | 0.169 / 0.153 / 0.107 | 0.423 / 0.417 / 0.395 |

The final Core revision `ab6476791b63845afca54f586fd635049d28f83d` passed 8/8 in host mode and 8/8 in an operator's isolated clean clone. [Evidence](evidence.json) includes its report summary and file digest. Independent acceptance and closure are recorded separately below.

Core measured the first VM row and the extra index trial. The index tests used a working copy before `ab64767`. Our independent test of that exact commit used the populated database above. Docker settings differed from the organizer's and the VM shared the physical host. Caching, disk activity and concurrent jobs affect timing. This evidence cannot attribute a slowdown to the index or predict behavior with 50 simultaneous clients.

The [write test](pages.py) inserted 300 rows in each of 600 transactions and inspected the SQLite log every 12 transactions. Frame counts and page sizes gave the following logical log volumes.

| Layout | Logical bytes |
|---|---:|
| 4 KiB, two indexes | 1,295,760,600 |
| Extra index | 2,109,341,120 |
| Single index | 698,694,320 |
| 1 KiB, single index | 280,127,256 |

Physical writes and elapsed time require separate measurements. The [lean layout](lean.patch) removes a redundant two-column index and sets 1 KiB pages on new databases. It preserves WAL and `synchronous=FULL`. After the initial load we reopened the database and verified integrity, 180,000 rows and the saved plan. All 27 local tests passed. The change leaves existing databases untouched. We kept it outside the room and did not measure it together with the 14-day policy.

Start with a fresh temporary copy, without the previous lab patch. After `8baf290.patch` choose either `ab64767.patch` or `lean.patch`. Omit the second patch to test the first fix alone.

```bash
base="$PWD"
tmp=$(mktemp -d)
cp -R stage-1 "$tmp/"
(
  set -e
  cd "$tmp"
  git apply --unidiff-zero "$base/8baf290.patch"
  python3 -B "$base/pages.py"
  git apply --unidiff-zero "$base/lean.patch"
  python3 -B "$base/cold.py"
  cd stage-1
  PYTHONPATH=. python3 -B -m unittest discover -s tests -q
)
```

## Stage 1 closure in the development room

On 16 December 2026 in Melbourne, the first task arrived at 16:06:17. Review rejected `84b59e2` at 17:21:33. An operator sent one resume message at 18:12:07. The original handoff `46381dc` was also amended and is absent from the final commit's history. Both facts limit this evidence to development.

| Record | Role | Melbourne time | Revision |
|---|---|---|---|
| BUILD | R3Core | 18:44:18 | ab64767 |
| MEASURE | R3Tune | 19:04:16 | ab64767 |
| ACCEPT | R3Proof | 19:05:16 | ab64767 |
| CLOSE | R3Flow | 19:05:18 | ab64767 |

The team passed 8/8 isolated tests, 1,174/1,174 independent behavior checks and 62/62 persistence checks. All three parts of stage 2 were sent and verified between 19:05:19 and 19:05:22. At that point the product had yet to be measured. See the [later stage 2 study](stage2/README.md).

The [summary](closure.json) records decisions, timings, Git data and usage from the room. We observed reciprocal mentions in every direction. Mentions alone say little about the substance of contributions. Verifying senders and discussions requires the original BAND record. A submission needs the complete session export.

Run `python3 -B verify.py` at the repository root. It adds the [run instructions](RUN-ab64767.md) and two Core patches to a copy of `stage-1`. The resulting Git tree must match `489a5e3b3a60c5d2d2a484ca32d8dac1e4b85dff`. It also checks the four records against one revision, all 12 directed relationships and the report counts.
