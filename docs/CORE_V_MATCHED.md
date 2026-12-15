# Core V | Matched GNFS and SIQS runs

**14 December 2026 · First verified laptop completion under 450 s.** The standard two-large-prime msiqs build finished in **414.120 s** under WSL2 and Docker. Stock CADO-NFS finished in **654.773 s** under the same limits. Keep SIQS as the reference for this [synthetic 320-bit development input](../benchmarks/core5_sub100_development.txt). The 300, 200, 150 and 100 s milestones remain open.

| Environment | SIQS verified wall | GNFS verified wall | Interpretation |
|---|---:|---:|---|
| Core Ultra 7 256V, WSL2 and Docker, 8 logical processors | **414.120 s** | 654.773 s | One accepted laptop pair |
| Same laptop, native Windows, 8 workers | **479.833 s** | — | Separate Windows record |
| Hosted EPYC 9V45, 4 vCPUs | 376.705 s | 491.415 s | One accepted hosted pair |

## What CAFA-U contributed

Dana Jacobsen's [msiqs](https://github.com/danaj/msiqs/tree/4e0abea785a48b3ab248db438a3eeb2b3dc30dc3) provides the SIQS algorithms and Block Lanczos. [CADO-NFS](https://cado-nfs.gitlabpages.inria.fr/) provides the GNFS pipeline. CAFA-U supplied the experimental build patches, paired testing, resource measurements, eligibility rules, independent checks and cost analysis. The winning run used the standard 2LP policy. The record measures that existing backend under the CAFA-U harness. The released automatic dispatcher was outside this test.

## Accepted laptop comparison

The [complete PAIR summary](../benchmarks/core5_pair_laptop.json) preserves every reported counter, factor and power reading. The separate MACHINE and TRIAL records in the terminal output matched the corresponding parts of PAIR. The [reviewer](../benchmarks/core5_review_pair.py) recomputed the ratios and checked the returned factors against the [Lucas certificate](../benchmarks/core5_dev_lucas.json). Both products and both OpenSSL prime tests were also rechecked offline. The record includes the harness's OpenSSL and product checks. The later deterministic proof review was outside the clock. No new factorization was run for this analysis.

| Metric | GNFS first | SIQS second |
|---|---:|---:|
| Verified wall seconds | 654.773 | **414.120** |
| Inner engine seconds | 654.270 | 413.371 |
| Total group CPU seconds | 4,698.496 | 3,266.934 |
| User CPU seconds | 4,440.936 | 3,257.455 |
| System CPU seconds | 257.560 | 9.479 |
| Average cores occupied | 7.181 | 7.903 |
| Peak cgroup memory MiB | 781.52 | 303.29 |
| AC and plan samples matching baseline | 32/32 | 20/20 |
| Verified and eligible | Yes | Yes |

Each engine received only the composite, a fresh work directory, CPUs 0–7, eight CPUs of quota, 8 GiB memory and no swap. The Balanced plan and AC state matched at every sample. The pair used the same image, a 60 s pause and the same OpenSSL 3.5.9 verifier. No holdout, saved relations or factor hints were used.

### What explains the 240.653 s difference?

SIQS used **36.75% less wall time** (a 1.581× speedup) and **30.47% less CPU time** relative to GNFS. The data separate two effects.

1. **More processor time.** GNFS used an additional 1,431.562 CPU seconds. User-mode work accounts for 1,183.481 s (82.7%) of that gap and system time for 248.080 s. Even ignoring all system time, the user-mode difference remains. The counters do not identify the responsible instructions, files or system calls.
2. **Lower average occupancy.** For the inner timer, elapsed seconds equal total CPU seconds divided by average occupied cores. The measured GNFS/SIQS CPU ratio of 1.4382 multiplied by the SIQS/GNFS occupancy ratio of 1.1005 gives 1.5828, the inner elapsed-time ratio. Outer overhead was 0.503 s for GNFS and 0.749 s for SIQS. This accounting identity does not isolate the cause of the scheduling difference.

GNFS used 2.58× the peak cgroup memory. Neither container recorded a memory-limit event. This rules out an observed hit on the cap, but says little about cache misses or bandwidth. CPU time is sensitive to clock speed, core assignment and stalls. It is not an instruction count.

### What the laptop logs show

The [laptop phase counters](../benchmarks/core5_laptop_phases.json) come from the supplied GNFS stderr followed by SIQS stdout. The [extractor](../benchmarks/core5_laptop_trace.py) checks the two composite identifiers and returned factor pairs against the verified summary, and checks the SIQS rank identity. This links the supplied streams by input and outcome. The text alone cannot authenticate the original run or establish the precise timing of overlapping work.

SIQS spent **408.8 s in collection** (98.72% of verified wall time), then reported 0.573 s for matrix construction, 3.530 s for Lanczos and 0.216 s for dependencies. These three timers sum to 4.319 s. The backend rounded its wall time to 413.2 s. The difference from 414.120 s includes measurement boundaries and verification. The complete allowance outside collection was about **5.32 s**. The second dependency split the composite.

CADO needed **seven purge passes**. The first 2,200,211 raw relations left a deficit of 51,475 after filtering. Another 239,989 raw relations took the final excess to +150. The merged matrix contained 163,383 rows with weight 13,953,851. CADO reported 52.76 s real for block Wiedemann, versus 3.530 s for SIQS Lanczos on a 61,478 by 61,542 matrix with 4,536,493 nonzeros. These are different linear algebra methods and workloads. Cumulative real times for duplicate removal and singleton removal were 35.752 s and 28.679 s respectively. CADO's aggregate lattice-sieving timer of 2,108.17 s covers multiple workers. Adding it to those elapsed timers would double count parallel work. Larger linear algebra and repeated filtering help explain the difference, but the logs cannot uniquely allocate the entire gap.

### Gap to 100 seconds

**Measured:** 414.120 s is 35.880 s below 450 and 314.120 s above 100. Getting below 100 s requires a speedup greater than 4.1412× over this run.

**Conditional calculation:** 3,266.934 CPU seconds divided across eight continuously occupied cores would take 408.367 s at unchanged CPU cost, before outer overhead. A sub-100 run has less than 800 CPU seconds available on eight cores. That requires over 75.51% less group CPU time on this CPU-only path. Even perfect scheduling would save only about 5.00 s of the current inner timer. This calculation only constrains the measured workload at fixed CPU cost. Other algorithms or hardware can change that cost.

Holding the measured 5.32 s outside collection fixed leaves less than 94.68 s for collection. This requires a collection speedup above 4.3177× if the workload stays unchanged.

The Windows run used fewer recorded CPU seconds but occupied 5.74 cores on average. The faster WSL result does not isolate a virtualization benefit. Builds, accounting boundaries, scheduler behavior and background load differed. The earlier **eligible GNFS trial** took 823.024 s even on AC. Its repeat took 20.44% less wall time and 19.25% less CPU time. This spread cautions against generalizing from one accepted pair. We cannot attribute it to a particular background application.

## Native Windows reference

The [native Windows reference](CORE_V_CAPACITY.md) remains **479.8333856 s** on a Core Ultra 7 256V with eight workers, HighQoS, AC power, Balanced plan, standard 2LP, and no pair widening. The 472.8 s collection consumed 98.5% of verified elapsed time. There were 6,462,432 polynomials and 62,609 combinations after eliminating large primes. CPU time was 2,753.69 s, equivalent to 5.74 occupied logical cores on average. Peak Windows working set was 270.8 MiB. These numbers are replayed from the saved run, not a new Windows timing.

On 12 December the executable, libgmp-10.dll and libwinpthread-1.dll passed the SHA-256 checks in [the reference launcher](../benchmarks/core5_reference.ps1). The saved factors passed the separate Lucas certificate again. The exact [Windows build](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48991789581) came from 3a66722b99b169f9f43bfb47f24d839d75918a74. The wrapper rejects other binary sets and never edits the system power plan. From a checkout with the original extracted binaries, check the fingerprints or repeat the reference as follows.

```powershell
.\benchmarks\core5_reference.ps1 -BinaryDir .\core5-windows -CheckOnly
.\benchmarks\core5_reference.ps1 -BinaryDir .\core5-windows -OutputDir .\new-reference
```

## Preliminary WSL2 and Docker results, recorded 14 December 2026

**Excluded first attempt.** Both factorizations verified, but this pair failed the power check. After the automated WSL access denial, the operator ran [the paired harness](https://github.com/Itz-Krizh/CAFA-U/tree/f6c95e679883849401355b3da4706caf054af2f3/benchmarks/core5_pair) manually. The [original PAIR data](../benchmarks/core5_pair_laptop_preliminary.json) are transcribed from the terminal output with numeric precision and all power samples preserved. Both trial records match their corresponding entries in PAIR.

| Engine in run order | Verified wall s | Group CPU s | Effective cores | Peak MiB | Factors verified | Trial eligible |
|---|---:|---:|---:|---:|---|---|
| GNFS | 823.024 | 5,818.781 | 7.086 | 721.80 | Yes | Yes |
| SIQS | 636.396 | 4,969.285 | 7.824 | 303.80 | Yes | No |

The Core Ultra 7 256V exposed CPUs 0–7. Both containers recorded an eight-CPU quota, 8 GiB memory limit and zero swap allowance. Both engines exited successfully and returned the same factors. On review, the factors from each trial multiplied to the development input, passed independent OpenSSL checks and matched the [Lucas proof](../benchmarks/core5_dev_lucas.json).

- GNFS reported AC online at all 36 samples. Its elapsed time is a valid individual observation under this setup.
- SIQS recorded four online samples, one missing reading and 20 offline samples. The last online reading was at 97.95 s, the missing one at 142.85 s and the first offline reading at 168.85 s. Every later reading was offline. These samples bracket the change without establishing its exact time.
- The recorded comparison status is `incomplete or unmatched`. The reviewer's `Incomplete run` error reflects the eligibility check. Both factorizations completed. The missing sample and the power change each independently disqualify the comparison.

Effective cores equal group CPU seconds divided by the inner engine elapsed time, not the full verified clock. Core occupancy does not reveal clock frequency, core mix or work completed per CPU second. The power change could affect all three. The log cannot identify the size or direction of its effect, so we cannot correct the SIQS time to an AC equivalent. No laptop speed ratio, architecture ranking, new reference time or milestone follows from this pair.

The native Windows result uses a different build, scheduler and memory accounting. It cannot substitute for the missing eligible Linux control. The hosted result below remains separate. The accepted follow-up above used fresh directories and uninterrupted reported AC power. This earlier attempt stays out of matched aggregates.

## Experimental design

- One sequential pair, GNFS then SIQS, with a 60 s pause. Each engine starts in a fresh container with a new work directory, separate output files and no network. Only the composite and run options reach each solver. The proof is read by a separate review process after the run.
- Same pinned CADO image, CPU set, CPU quota, memory limit of 8 GiB and swap allowance for both. Cgroup v2 counters cover all solver processes and threads. Windows working set and Linux cgroup memory (including cache) measure different things. A sampled memory peak is a lower bound when the kernel does not export memory.peak.
- Both verified clocks include directory creation, Docker startup, arithmetic, matrix solving, shutdown, output parsing, exact product, distinct 160-bit factors and OpenSSL BN_check_prime for each. Source build, image pull, preflight, inter-run rest and subsequent deterministic proof review are outside the clocks. A 1,500 s budget applies to each solver. No extrapolated finish times.
- The Linux SIQS control uses the same upstream msiqs revision, CAFA experimental patches and default 2LP policy as the Windows binary. Static Linux linking and the guest scheduler differ from native Windows. No Windows-only QoS preference applies inside either container.
- CADO-NFS uses stock --nfs with the same [pinned image](../src/cafa_v.py) as the existing adapter. CADO includes polynomial selection, both-sided sieving, filtering, sparse solving and square root. SIQS includes polynomial generation, collection, large-prime elimination, matrix construction, Lanczos and extraction. A relation in one engine has no fixed exchange rate with a relation in the other.
- CPU seconds measure total scheduled work in that environment. Dividing by inner elapsed time gives average core equivalents. Wall time describes how long the user waits. Neither quantity is a count of mathematical operations or a measurement of energy. VM frequency, thermal state and host contention remain unobserved.
- The Linux runner mounts the locally built SIQS executable read-only for both trials. Pinned upstream msiqs is MIT licensed and its license is copied into the local build directory. CADO stays in the upstream image. Compiled binaries are not committed.

## Measured comparison on one hosted machine

[The job](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48996895159/job/150704139563) at revision 88e62bc4d83f36e22bc41d0e353851f27d6747a0 ran the complete pair on **one AMD EPYC 9V45 VM**. Processor IDs 0–3, 4 CPU quota, 8 GiB cgroup limit, no swap, same image digest, OpenSSL 3.0.13. Both jobs finished without memory-limit events. There is no physical power-plan control or AC reading on this VM. This is a controlled hosted comparison, not a measurement on the Core Ultra 7.

| Measurement | SIQS | GNFS | GNFS / SIQS |
|---|---:|---:|---:|
| Verified wall seconds | **376.705** | 491.415 | 1.305 |
| Inner elapsed seconds | 376.556 | 490.867 | 1.304 |
| Group CPU seconds | 1,494.471 | 1,856.760 | 1.242 |
| Average cores occupied | 3.969 | 3.783 | 0.953 |
| Peak group memory MiB | 300.16 | 662.21 | 2.206 |
| User CPU seconds | 1,493.58 | 1,778.96 | 1.191 |
| System CPU seconds | 0.89 | 77.80 | 87.1 |

Both returned the same two 160-bit primes. The [captured summary](../benchmarks/core5_pair_hosted.json) passed the separate Lucas-proof reviewer. [Engine excerpts](../benchmarks/core5_pair_phases.txt) preserve the phase information available from CI. The [candidate checks](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48997199448) also passed.

**Why the times differ.** For the inner measurement, elapsed time equals total CPU time divided by average busy cores. GNFS required 1.242× the CPU seconds and achieved 3.783 rather than 3.969 cores. Multiplying 1.242 by 3.969/3.783 gives about 1.304. Both occupied most of their allowance. The larger contribution was additional processor work. The extra 76.91 system CPU seconds explain only part of the 362.29 CPU-second gap. The counters alone cannot attribute that system time to any specific operation.

### What the hosted phase logs show

[Recovered phase counters](../benchmarks/core5_hosted_phases.json) come from the complete archived streams for the same hosted job. The archive SHA-256 matched the GitHub artifact digest. Its summary matched the checked-in hosted result. The earlier [tail excerpts](../benchmarks/core5_pair_phases.txt) omitted most of filtering and linear algebra.

**CADO repeatedly needed more relations.** A relation can help form a square only if its odd prime exponents can cancel. A prime appearing in just one row forces that row out. Removing the row may strand another prime. This is why the number of rows left after filtering matters more than the initial count.

| Hosted CADO purge | Raw relations | Unique | Rows left | Prime columns | Rows minus columns |
|---|---:|---:|---:|---:|---:|
| First | 2,208,903 | 1,616,418 | 322,376 | 384,292 | −61,916 |
| Sixth | 2,491,249 | 1,827,629 | 649,877 | 656,198 | −6,321 |
| Seventh | 2,523,828 | 1,851,696 | 650,710 | 650,560 | +150 |

Six additional collection rounds added 314,925 raw relations before CADO accepted the seventh purge. Excess counts rows minus columns. It does not measure rank or guarantee useful factors. CADO reported 51,209 special-q values and an aggregate lattice-sieve timer of 787.78 s across work units. It cannot be interpreted as elapsed time. Cumulative real timers for duplicate splitting, duplicate elimination and singleton removal were 4.33, 25.70 and 18.44 s. These counters already include earlier passes. Some pipeline work can overlap, so summing phase timers would not give a reliable critical path.

**The final matrix also cost more.** CADO merged to 156,774 rows with weight 13,542,162. Its Block Wiedemann stage alone took 42.37 real seconds and 142.48 CPU seconds. The square root took another 3.25 real seconds. SIQS reduced to 61,492 rows with 4,558,080 nonzeros. Its Lanczos step took 1.658 real seconds, and its complete matrix, solve and dependency checks took 1.982 s. Matrix conventions and solvers differ, so the row counts serve only as context. Even removing the full 42.37 s from the hosted GNFS time would leave a 72.34 s gap to SIQS with everything else fixed.

**SIQS still spent 374.4 s collecting** (99.4% of hosted wall time) across 6,458,176 polynomials. The 884,435 originals minus large-prime rank 821,926 gave 62,509 combinations. The third dependency split the input. The native Windows control independently spent 98.5% in collection. These two observations favor collection research, but neither is a direct phase measurement of the 414.120 s run.

## Decision and limits of the evidence

**Keep standard 2LP SIQS as the development reference.** Stock GNFS lost on the laptop and hosted machine. Both tests used the same single composite and GNFS-first order. Neither establishes a universal winner at 320 bits, a crossover size or a confidence interval. Keep the preliminary pair excluded. No dispatcher, Core IV or checkpoint behavior changes follow from this study.

The [follow-up experiments](CORE_V_COLLECTION.md) tested 16-polynomial windows and pilot-based family selection. Neither qualified for a full run. Keep previous sparse GPU, 3LP, smaller base, wider products, AVX2 and PGO trials closed pending new evidence. A second long comparison needs a specific research question.

### Reproduce the analysis without factoring

Run these commands from the current repository root. The cost audit checks the deterministic proof and eligibility, then recomputes CPU and occupancy ratios independently of the reported speedup.

```bash
python3 benchmarks/core5_costs.py benchmarks/core5_pair_laptop.json
python3 benchmarks/core5_costs.py benchmarks/core5_pair_hosted.json
python3 -m unittest discover -s benchmarks -p 'test_core5_*.py' -v
```

For the existing laptop output, set `RESULTS` to the directory containing the accepted summary and both engine folders. The audit checks the summary and trial records against this particular pair before reading the phase streams. A mismatched directory is rejected. If using the older benchmark checkout, run the audit from a checkout of the updated branch and pass an absolute path.

```bash
python3 benchmarks/core5_costs.py benchmarks/core5_pair_laptop.json --logs "$RESULTS"
```

To reproduce the hosted phase extraction, use the hosted JSON instead and point `--logs` at the extracted artifact's `pair-results` directory. The saved phase data include hashes of the two source streams. The checks do not authenticate a modified log.

## Laptop commands

These are the historical cold-run commands for a future controlled experiment. The laptop measurements used Debian under WSL2. Run inside Debian or Ubuntu WSL on AC with Windows interop, an x86-64-v3 processor, eight virtual CPUs and a local Linux Docker daemon with cgroup v2. Check that Docker is using the laptop and allows the current user to run containers. Use the Linux home directory. A daemon on a different host would invalidate the result.

```bash
cd ~
sudo apt-get update
sudo apt-get install -y git gcc libc6-dev libgmp-dev python3
docker info
powershell.exe -NoProfile -Command 'powercfg.exe /getactivescheme'
git clone -b rc5/sub100 --single-branch https://github.com/Itz-Krizh/CAFA-U.git cafa-pair
cd cafa-pair
git checkout --detach f6c95e679883849401355b3da4706caf054af2f3
bash benchmarks/core5_pair/build.sh pair-bin
python3 benchmarks/core5_pair/run.py pair-bin/msiqs pair-results
python3 benchmarks/core5_review_pair.py pair-results/summary.json
```

If Docker Desktop is already installed, enable integration for the Ubuntu distribution under [WSL integration](https://docs.docker.com/desktop/features/wsl/). If using the Linux engine instead, Docker provides [Ubuntu installation instructions](https://docs.docker.com/engine/install/ubuntu/). Use one daemon. The runner rejects the wrong CPU model, missing controls, and off-AC starts. A missing or changed power sample invalidates the pair. The power plan is sampled before, during and after each run. Keep the computer awake and avoid heavy background workloads.

A future study specifically testing order effects can use the following command in place of the single pair.

```bash
python3 benchmarks/core5_pair/run.py pair-bin/msiqs pair-repeat --repeat
python3 benchmarks/core5_review_pair.py pair-repeat/summary.json
```

The review validates the reported factors against the deterministic proof, checks resource settings, order, completion and power records, then recomputes GNFS divided by SIQS for every pair. A wall ratio below one favors GNFS. The review rejects incomplete pairs. It cannot authenticate a modified log. Preserve the per-run stdout, stderr, usage samples, machine.json and summary.json. The pinned source contains no automatic dispatch change.
