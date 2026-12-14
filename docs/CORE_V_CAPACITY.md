# Core V | Matching large primes under Windows scheduling constraints

**Experiment of 12 December 2026.** [Starting revision](https://github.com/Itz-Krizh/CAFA-U/commit/363eb5b0f68cb8926a51a9f70353fa7b7d84180e) · [Native build](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48991789581) · [Measurements and engine logs](../benchmarks/core5_capacity_results.json) · [Primality certificate](../benchmarks/core5_dev_lucas.json)

**Native Windows reference · 479.833 s.** The cold 320-bit development split beat the historical 505.92 s by 26.09 s (5.16%). The native Windows runs did not clear 450 s. The [later WSL2 and Docker run](CORE_V_MATCHED.md) cleared it in 414.120 s. Two standard-policy runs cleared 500 s, both on the same composite. The performance of unseen inputs remains unknown.

## What changed

This is an opt-in experiment. The public CLI, Core IV, automatic dispatch, and checkpoint formats are unchanged. The extra pair setting is refused when opening a journal. The Windows benchmark sets an execution preference only on the child waiting for the input. It leaves process priority, the machine power plan and system settings alone.

The Windows build uses Dana Jacobsen's [msiqs](https://github.com/danaj/msiqs/tree/4e0abea785a48b3ab248db438a3eeb2b3dc30dc3) at the existing pin and retains [its MIT notice](../experiments/core5-native/LICENSE.msiqs). The polynomial generator, exact sieving machinery, ECM, two-large-prime graph and Block Lanczos are upstream. The controlled scheduling comparison, use of an independent pair-product control for 320-bit 2LP, verification of the effective bound and post-run proof tools are engineering work here. The mathematics is established.

## Evidence that set the direction

The [native profile](CORE_V_NATIVE_OPTIMIZATION.md) and [sub-100 record](CORE_V_SUB100.md) describe why simply widening parallelism or shrinking the matrix was uncertain. The 505.92 s split used **62,431 required combinations and collected 62,581**. The 85% base ended with 23,876 of 53,081. This smaller matrix cost too much in lost smoothness. The old AVX2 loop preserved counts while taking longer, and PGO cost more CPU time. Neither was selected. The previous 3LP timeout establishes a budget miss, with insufficient evidence to rule out every 3LP policy. Arc's 46,112 verified relations left zero rows after full peeling. The [audit](CORE_V_FACTORIZATION_AUDIT.md) and earlier relation-yield, recovery, SIQS sprint and adaptive-GNFS experiments give no evidence for spending another run on that same GPU collector.

## Cycle 1 | Is the application out of parallel work?

Hypothesis: waiting for the SIQS coordinator explains the two-core observation. Compare to a separate CPU workload with no dependence on that coordinator.

Windows 11, Core Ultra 7 256V. Eight logical processors in two classes, affinity 255, Balanced plan. The directly queried job reported rate flags zero. This cannot exclude a parent job limit. There was no administrator telemetry for temperatures, clock speeds, hardware stalls or scheduling traces. Three performance-class CPUs reported the parked flag in the initial snapshot. That flag can change while work runs.

The battery control ran independent native SHA-256 updates on 256 KiB per worker for three seconds, then 32,768-polynomial SIQS passes at each worker count, in forward and reverse order. SHA throughput only diagnoses scheduling. Each SIQS pass reached exactly 4,594 accepted and 72 LP-free. Average occupied cores equal Windows process CPU seconds divided by elapsed seconds. Eight workers waiting one second can accumulate eight worker-wall seconds even while doing no arithmetic.

| Workers | SHA cores, forward / reverse | SIQS cores, forward / reverse | SIQS wall s, forward / reverse |
|---:|---:|---:|---:|
| 1 | 0.91 / 0.85 | 0.79 / excluded | 16.73 / excluded |
| 2 | 1.82 / 1.61 | 1.57 / 1.78 | 9.57 / 7.89 |
| 4 | 3.20 / 3.06 | 3.13 / 2.68 | 5.93 / 6.70 |
| 8 | 3.25 / 2.93 | 3.18 / 2.45 | 5.92 / 7.59 |

The last serial test overlapped the preliminary scheduling trials. Those initial trials are retained as q0–q3 and excluded from the clean comparison. At eight threads the SHA controls still reported about 2.6 idle system cores. A waiting SIQS coordinator cannot account for that. The plateau is real across applications in this environment.

## Cycle 2 | Can the same mathematical work get more CPU time?

Hypothesis: explicit Windows HighQoS improves access to the processor. Use SetProcessInformation with ProcessPowerThrottling, version 1, control mask 1, state mask 0. Read back the values before sending the composite. [Windows QoS](https://learn.microsoft.com/en-us/windows/win32/procthread/quality-of-service) can affect core selection and power management. [Job queries](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-queryinformationjobobject) have limited scope.

Clean AC comparison in default, High, High, default order. Each used eight workers, 65,536 polynomials, 9,071 accepted and 139 LP-free. These are **incomplete prefixes**.

| Run | Wall s | CPU s | Average cores |
|---|---:|---:|---:|
| Default A | 38.98 | 37.34 | 0.96 |
| High A | 8.17 | 33.41 | 4.10 |
| High B | 8.63 | 34.42 | 4.00 |
| Default B | 27.15 | 33.53 | 1.24 |

Both High trials beat both defaults, with similar CPU costs. Windows scheduling is a demonstrated contributor. Neither a universal two-core ceiling nor a precise explanation of every past run follows. The user-visible distinction is that a thread can be ready to run without actually getting a core. Background activity and power state changed over the session.

The full control with HighQoS passed independent verification in **493.089 s**. It started on battery and AC was observed partway through. Collection took 484.3 s for 6,460,640 polynomials. The graph gave 884,791 − 822,221 = 62,570 usable combinations. The reduced matrix was 61,489 × 61,553. Matrix preparation, Lanczos and dependency checks used 1.395, 5.980 and 0.394 s. The second of 64 dependencies produced the split. Windows recorded 2,876.75 CPU s over 492.40 process wall s, or 5.84 cores. Peak working set was 270.8 MiB. The 12.83 s improvement over the historical time is a single observation across builds and power conditions.

**First-run conditional limit.** At the same CPU cost, eight continuously occupied processors would still need at least 2,876.75 / 8 = 359.59 s. Under 100 s would require fewer than 800 CPU seconds even with perfect occupancy, over 3.59× less CPU work at that rate. Different core speeds and algorithms can change CPU cost. This rules out scheduling alone under that assumption and leaves the fundamental question open.

## Cycle 3 | Can we close the graph with fewer polynomials?

A row with two large primes is like an edge joining those primes. A single large prime joins a special shared vertex. A cycle uses every participating vertex an even number of times, so its large primes disappear when we take exponents modulo 2. A new edge between previously disconnected components adds no cycle. This is why raw relation throughput is a poor stopping rule.

Let B be the largest factor-base prime and L the individual large-prime bound. The original double-large-prime test admits residuals up to BL. Keep each endpoint at most L but allow a product up to 4BL. The new strip can close paths between existing vertices and can also introduce many new vertices. The latter costs CPU and RAM. On the development case B = 1,646,641 and L = 433,326,578. Both bounds are below B³. After complete removal of small factors, three factors above B would have product greater than B³. Exact splitting and the upstream endpoint checks still apply.

The pinned derivative already provides a residual scaling mechanism in other policies. The experiment exposes it for cold balanced-size 2LP as CAFA_NATIVE_PAIR_SCALE, default 1, with a checked CLI option in the Windows harness. The harness compares the logged effective residual bound to the requested multiple of BL. The existing build also checks sparse-score equivalence.

| Same build, 196,608 polynomials | Wall s | CPU s | Accepted | LP-free |
|---|---:|---:|---:|---:|
| 1× product | 24.78 | 109.42 | 26,985 | 423 |
| 4× product | 23.76 | 110.83 | 39,414 | 423 |

Precisely 12,429 more accepted rows and zero more combinations. The LP rank grew by the entire difference. This early observation alone cannot decide whether the extra edges eventually close cycles. Both runs used HighQoS on AC.

### Full paired result

The 4× run preceded the 1× control. Same new executable, HighQoS, eight workers and AC present at every recorded sample. These are single trials with changing background load. Differences in CPU seconds are affected by core speeds as well as instructions.

| Cold development run | 1× control | 4× product |
|---|---:|---:|
| Verified wall seconds | **479.833** | **554.790** |
| Process CPU seconds | 2,753.69 | 3,023.16 |
| Average cores | 5.74 | 5.45 |
| Peak working set MiB | 270.8 | 367.7 |
| Collection seconds | 472.8 | 550.8 |
| Polynomials | 6,462,432 | 6,144,160 |
| Cofactor splits attempted | 604,633 | 1,054,955 |
| Rejected splits | 0 | 89,688 |
| Accepted originals | 885,023 | 1,231,707 |
| Large-prime rank | 822,414 | 1,169,068 |
| LP-free combinations | 62,609 | 62,639 |
| Reduced matrix | 61,484 × 61,548 | 61,646 × 61,710 |
| Matrix + Lanczos + dependency seconds | 6.515 | 3.531 |
| Successful dependency | 2 of 63 | 1 of 64 |

**Decision.** The extra edges eventually helped enough to save 318,272 polynomials (4.92%). However, the total CPU cost divided by polynomials rose from 426 to 492 microseconds, including downstream phases. The most this unit cost could have increased to break even was 6,462,432 / 6,144,160 − 1 ≈ 5.18%. The observed increase was 15.47%. Total CPU seconds increased 9.8% and wall time increased 15.6%. The wider policy failed the end-to-end test. Retain the original 1× policy. There is no basis here for promoting 4× or assuming 8× would help.

The new best consumed 2,753.69 CPU seconds. Even at eight occupied cores that amount would take 344.21 s. With unchanged non-collection time, collection would need to drop from 472.8 s to below 92.97 s, a 5.09× speedup. Even deleting the entire old 68% sieve fraction in a fixed-share model leaves 32%, exceeding that budget. The 68% came from worker-wall measurements in an earlier run, so this is a sensitivity check, not a physical lower bound. The [subsequent matched GNFS study](CORE_V_MATCHED.md) retained SIQS as the reference. No claim of impossibility follows.

The [candidate checks](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48991789614) passed for the native change. A short functional rerun of the final harness produced identical 16,384-polynomial counts in four trials. An older binary that ignored the new switch was detected as a settings mismatch. The modified engine refused a non-default pair setting with a journal and created no journal file.

In the data file, highfull is the first build, pairfull and acfull are the matched comparison, and the smaller p1 and p4 runs are prefixes. The preliminary instrument logged power only at start. Null timeline power fields are unobserved. For a prefix or a timeout, verified_wall_s is the harness elapsed-time field and status controls eligibility.

## Competing architectures and decision

The useful question is how many seconds a new approach needs to produce a square congruence that splits this size. In the usual heuristic notation, L(n,a,c) means exp((c + o(1))(ln n)^a (ln ln n)^(1−a)). The exponent a indicates how the work grows for much larger inputs. At only 97 decimal digits, setup costs and the omitted terms matter too much to turn those formulas into stopwatch predictions.

| Design | Mathematics and cost | Memory and concurrency | Evidence and decision |
|---|---|---|---|
| Two-prime SIQS including wider products | Gray-code polynomials supply x² ≡ y mod N. Eliminate odd prime exponents over GF(2), then take gcd(x ± √y,N). Heuristic L(N,1/2,1). | Per-worker sieve and roots plus shared graph, roughly linear in stored edges and labels plus sparse matrix entries. Hundreds of MiB here. Independent polynomial families and parallel Lanczos. | Only route with repeated laptop splits here. Keep bounded endpoint and product testing experimental. |
| Stock general NFS | Smooth rational and algebraic norms yield a square on each side. Heuristic L(N,1/3,(64/9)^(1/3)). | Independent special-q work, then filtering, sparse linear algebra and square root. Use the repository's 8 GiB container ceiling and local disk. Actual laptop peak unknown. | [Hosted run](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48798013982) on this modulus took 747.16 s. Different host, so no laptop ranking. Local WSL returned Wsl/E_ACCESSDENIED. First alternative to measure under WSL. |
| CPU + Arc SIQS | Same congruence and complexity. A device may batch polynomial families, transfer candidate hits and leave exact division and rank tracking to the CPU. | O(workers × base size + buffered hits + graph). For 32 polynomials, two 32-bit roots per prime would use about 15.2 MiB before scores, hits and the graph. CPU and GPU share bandwidth. | No viable filtered matrix on the previous Arc path. Reject repeating it. Any new collector should first reproduce the CPU relations for identical families and then demonstrate a lower total run time. |
| Early matrix or concurrent QS/GNFS | Early matrix checks are valid if enough independent cancellations survive. A portfolio can stop when either engine verifies. It cannot directly combine unrelated parity matrices. | A second matrix requires scratch bandwidth. Racing engines adds both working sets and competes for the same cores. | The observed matrix retains over 61,000 rows out of roughly 62,000. Even removing every observed unused row would change the count very little. No evidence that halving the cores for two independent jobs helps. |
| ECM-first | Independent curve orders may be smooth modulo a factor p. Cost grows with p, heuristically L(p,1/2,√2). | Independent curves with modest per-curve state, plus stage-two tables. | Both prime factors are 160 bits. Uneven-input wins based on tiny factors do not transfer. No evidence to pay for a large curve budget in this balanced test. |

The [quadratic sieve and NFS complexity comparison](https://publications.mfo.de/bitstream/handle/mfo/3526/OWR_2016_22.pdf), [Lenstra and Manasse on two large primes](https://infoscience.epfl.ch/server/api/core/bitstreams/490ebcc2-36fb-4a5a-80fa-6a8e6f0831fe/content), [Montgomery's survey](https://cr.yp.to/bib/1992/montgomery.pdf), and [CADO-NFS implementation](https://cado-nfs.gitlabpages.inria.fr/) provide background. No third-party time is treated as a measurement on this laptop.

## Verification

Each trial used the [synthetic development composite](../benchmarks/core5_sub100_development.txt) from the original generation protocol, the only number fed to the factorizer. A fresh directory, no journal, no reused relations. Cold means fresh arithmetic state, with the installed program and DLLs available. The clock includes creating the directory, engine launch, initialization, collection, solving, output parsing, exact product and two OpenSSL BN_check_prime checks. Those probable-prime checks are independent of msiqs. All runs used the same development input to compare policies. No holdout was consumed.

The additional Lucas certificate is outside the timed result. Its builder uses a factoring helper on p−1 recursively after a verified run. The checker has no external dependencies. It starts with the prime 2 and checks every factorization of v−1 against previously proved primes. For each v it checks a^(v−1) ≡ 1 modulo v, and gcd(a^((v−1)/r)−1,v) = 1 for every distinct prime r dividing v−1. This forces a to have order v−1 modulo every prime divisor of v. Such a divisor must be at least v, proving v prime. The proof has 55 non-base nodes. Independent Python and JavaScript checks passed, and a deliberately invalid witness was rejected.

## Reproduction

Use Python 3.14 with its OpenSSL 3 DLL on Windows. Extract the **core5-windows** artifact from [the native build](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48991789581) alongside its DLLs and notices. The control binary should hash to 38337f70d2b316dfe3c2c4a70c9a9c0e9e3e5284895228b4045634fbf86c8d1f. When the artifact expires the [workflow](../.github/workflows/core5-native-dev.yml) contains the build commands. Rebuilds can differ with the compiler. Run from the repository root using fresh output names. To test capacity outside the automated session, use a normal Windows PowerShell terminal. Keep power and foreground load stable.

```powershell
$exe = ".\core5-windows\cafa-native-control.exe"
$n = "benchmarks/core5_sub100_development.txt"
python benchmarks/core5_lucas.py $n benchmarks/core5_dev_lucas.json
python benchmarks/core5_capacity.py $exe .\capacity
python benchmarks/core5_capacity.py $exe .\paired-qos --qos-only --polys 65536
python benchmarks/core5_native_windows.py $exe $n .\control --threads 8 --high-qos --pair-scale 1 --seconds 650
python benchmarks/core5_native_windows.py $exe $n .\wide --threads 8 --high-qos --pair-scale 4 --seconds 650
```

The separate WSL comparison requires a Linux checkout, OpenSSL 3, Python 3, and a running Linux Docker daemon. It reuses the pinned Core V image. The pull is installation. The benchmark includes container startup and cleanup. This command was prepared and syntax-checked, but could not be run under WSL from this session.

```bash
git clone -b rc5/sub100 --single-branch https://github.com/Itz-Krizh/CAFA-U.git cafa-v-laptop
cd cafa-v-laptop
docker pull "$(PYTHONPATH=src python3 -c 'from cafa_v import IMAGE; print(IMAGE)')"
python3 benchmarks/core5_cold_gnfs.py benchmarks/core5_sub100_development.txt "$HOME/cafa-gnfs-cold-01" --threads 8 --seconds 900
```
