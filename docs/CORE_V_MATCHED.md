# Core V | Same-machine comparison of GNFS and SIQS

The question is whether 320-bit balanced inputs justify replacing the present polynomial-family collector. The laptop result and a hosted result answer different questions. The tests use only the fixed [synthetic development composite](../benchmarks/core5_sub100_development.txt). No holdout, checkpoint, or stored relation database is used.

**Result.** SIQS finished in 376.71 s and GNFS in 491.41 s on one four-vCPU AMD VM. Keep SIQS as the reference. Both laptop WSL runs verified their factors, but a power change disqualified the pair.

## Laptop evidence

The [reference](CORE_V_CAPACITY.md) remains **479.8333856 s** on a Core Ultra 7 256V with eight workers, HighQoS, AC power, Balanced plan, standard 2LP, and no pair widening. The 472.8 s collection consumed 98.5% of verified elapsed time. There were 6,462,432 polynomials and 62,609 combinations after eliminating large primes. CPU time was 2,753.69 s, equivalent to 5.74 occupied logical cores on average. Peak Windows working set was 270.8 MiB. These numbers are replayed from the saved run, not a new Windows timing.

On 12 December the executable, libgmp-10.dll and libwinpthread-1.dll passed the SHA-256 checks in [the reference launcher](../benchmarks/core5_reference.ps1). The saved factors passed the separate Lucas certificate again. The exact [Windows build](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48991789581) came from 3a66722b99b169f9f43bfb47f24d839d75918a74. The wrapper rejects other binary sets and never edits the system power plan. From a checkout with the original extracted binaries, check the fingerprints or repeat the reference as follows.

```powershell
.\benchmarks\core5_reference.ps1 -BinaryDir .\core5-windows -CheckOnly
.\benchmarks\core5_reference.ps1 -BinaryDir .\core5-windows -OutputDir .\new-reference
```

### Preliminary WSL2 and Docker results, recorded 14 December 2026

**Two verified splits, zero accepted laptop pairs.** After the automated WSL access denial, the operator ran [the paired harness](https://github.com/Itz-Krizh/CAFA-U/tree/f6c95e679883849401355b3da4706caf054af2f3/benchmarks/core5_pair) manually. The [original PAIR data](../benchmarks/core5_pair_laptop_preliminary.json) are transcribed from the terminal output with numeric precision and all power samples preserved. Both trial records match their corresponding entries in PAIR.

| Engine in run order | Verified wall s | Group CPU s | Effective cores | Peak MiB | Factors verified | Trial eligible |
|---|---:|---:|---:|---:|---|---|
| GNFS | 823.024 | 5,818.781 | 7.086 | 721.80 | Yes | Yes |
| SIQS | 636.396 | 4,969.285 | 7.824 | 303.80 | Yes | No |

The Core Ultra 7 256V exposed CPUs 0–7. Both containers recorded an eight-CPU quota, 8 GiB memory limit and zero swap allowance. Both engines exited successfully and returned the same factors. On review, the factors from each trial multiplied to the development input, passed independent OpenSSL checks and matched the [Lucas proof](../benchmarks/core5_dev_lucas.json).

- GNFS reported AC online at all 36 samples. Its elapsed time is a valid individual observation under this setup.
- SIQS recorded four online samples, one missing reading and 20 offline samples. The last online reading was at 97.95 s, the missing one at 142.85 s and the first offline reading at 168.85 s. Every later reading was offline. These samples bracket the change without establishing its exact time.
- The recorded comparison status is `incomplete or unmatched`. The reviewer's `Incomplete run` error reflects the eligibility check. Both factorizations completed. The missing sample and the power change each independently disqualify the comparison.

Effective cores equal group CPU seconds divided by the inner engine elapsed time, not the full verified clock. Core occupancy does not reveal clock frequency, core mix or work completed per CPU second. The power change could affect all three. The log cannot identify the size or direction of its effect, so we cannot correct the SIQS time to an AC equivalent. No laptop speed ratio, architecture ranking, new reference time or milestone follows from this pair.

The native Windows result uses a different build, scheduler and memory accounting. It cannot substitute for the missing eligible Linux control. The hosted result below remains separate. A controlled follow-up should rerun both engines on uninterrupted AC in a fresh directory, preferably in both orders using `--repeat`. Keep this attempt out of matched aggregates.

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

- SIQS spent 374.4 s collecting (99.4% of verified wall time), processing 6,458,176 polynomials. It kept 884,435 originals. Subtracting the large-prime rank of 821,926 leaves 62,509 combinations. The reduced matrix was 61,492 × 61,556. Matrix construction, Lanczos and dependencies took 0.184 + 1.658 + 0.140 = 1.982 s. The third dependency split the input.
- CADO processed 51,209 special-q values and reported 2,523,828 relations. Its aggregate lattice-sieving timer reported 787.78 s across work units. That is not elapsed wall time. The singleton purge reported 18.44 s real and the square root 3.25 s real. CADO's own whole-job CPU figure (1,704.83 s) has different coverage from the common cgroup counter (1,856.76 s). We compare like counters. The available log excerpt does not isolate the full linear algebra cost, so we do not assign the remainder to that stage.

## Decision and limits of the evidence

**Keep standard two-large-prime SIQS as the 320-bit reference. Do not replace it with stock GNFS on this evidence.** GNFS lost by 114.71 s in verified wall time, consumed 24.2% more CPU time and used 2.21× the memory in this pair. The result challenges the assumption that a better large-input growth rate already gives a faster 320-bit solver. It does not locate the crossover point, rule out tuned GNFS, or establish an Intel laptop winner. There was one fixed input and one order. No confidence interval or scaling prediction is justified.

The historical Windows reference and this hosted SIQS run required nearly the same polynomial count (a difference of 4,256, under 0.07%). Their elapsed times and processor costs differed materially. Transferring a hosted time ratio to the laptop would be unsafe. The observed hosted 376.71 s does **not** clear the laptop's 450 s milestone. No sub-100 completion or holdout result is claimed.

A replacement would need to win the complete laptop comparison, ideally in both orders. Even if GNFS wins under WSL, compare its absolute verified time to the native 479.83 s before changing the default. If it loses, the evidence favors research on reducing SIQS collection cost. Accelerating the two-second matrix phase cannot explain a several-hundred-second gap. No previous failed GPU, 3LP, smaller-base, wider-product or compiler variant was retried.

To check the published evidence without invoking either engine, run from the repository root.

```bash
python3 benchmarks/core5_review_pair.py benchmarks/core5_pair_hosted.json
python3 benchmarks/test_core5_pair.py -v
```

## Laptop commands

Run inside Ubuntu WSL on AC with Windows interop, an x86-64-v3 processor, eight virtual CPUs and a local Linux Docker daemon with cgroup v2. Check that Docker is using the laptop and allows the current user to run containers. Use the Linux home directory. A daemon on a different host would invalidate the result.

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

For reversed-order confirmation use the following command **instead of** the single pair or for a new study with a new output name.

```bash
python3 benchmarks/core5_pair/run.py pair-bin/msiqs pair-repeat --repeat
python3 benchmarks/core5_review_pair.py pair-repeat/summary.json
```

The review validates the reported factors against the deterministic proof, checks resource settings, order, completion and power records, then recomputes GNFS divided by SIQS for every pair. A wall ratio below one favors GNFS. The review rejects incomplete pairs. It cannot authenticate a modified log. Preserve the per-run stdout, stderr, usage samples, machine.json and summary.json. The pinned source contains no automatic dispatch change.
