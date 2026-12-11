# CAFA-U Core V

Core V is an experimental Linux and WSL build. It keeps the existing CAFA
controller, extends the msiqs route to 320 bits, and uses a pinned CADO-NFS
container for unresolved composites of at least 289 bits when the case has time
left. GMP-ECM handles inputs with a sufficiently small factor. CADO-NFS provides
the GNFS implementation and keeps its intermediate files on disk.

## Verified benchmark results

Both engines were given the same synthetic semiprimes and configured for four
threads. Each reported completion was checked against the two generated
factors. The uneven 512-bit comparison ran both engines in the same container.
The balanced comparisons ran Core V on the runner and FLINT 3.6 in a container
on the same runner, one engine at a time.

| Input | Core V | FLINT 3.6 |
| --- | ---: | ---: |
| Uneven 512-bit, 52-bit smaller factor, median of three runs on one input | 0.368 s | 0.593 s |
| Six additional uneven 512-bit inputs, smaller factors of 44, 52 or 60 bits | 6/6 correct, faster on 3/6 | 6/6 correct |
| Balanced 288-bit, case 0 | 131.16 s | Timed out at 180 s |
| Balanced 288-bit, case 1 | 87.02 s | Timed out at 180 s |
| Balanced 320-bit, case 0 | Unresolved at 240 s | Timed out at 240 s |
| Balanced 512-bit, case 0 | Resumed from checkpoint, unresolved after 40 s + 200 s | Timed out at 240 s |

The repeated uneven 512-bit case was about 1.61 times as fast at the median.
The 288-bit cases both completed before FLINT's cutoff in two runs, with
run-to-run variation. The 512-bit trial restored a snapshot and restarted CADO's polynomial
selection. A completed factorization and a speed win on balanced 512-bit
inputs remain open.

- [Uneven 512-bit comparison](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48571739363)
- [Balanced comparison and 512-bit checkpoint](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48571276431)
- [Earlier balanced comparison](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48569770751)
- [CADO-NFS exact-factor smoke test, 200 bits](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48572732827/job/149244879798)

## GNFS follow-up

The follow-up used the same balanced 320- and 512-bit inputs as above on
four-thread GitHub-hosted runners. It called the GNFS backend directly to
measure that stage. The two 512-bit trials ran in separate jobs with
different budgets, so their phase progress is an experimental comparison.

| Input and route | Observed result |
| --- | --- |
| Balanced 320-bit, stock GNFS from scratch | Both factors verified in 574.45 s |
| Balanced 512-bit, shorter polynomial search from scratch | Completed size optimization and processed one of four root-optimization work units in 600 s. Best observed Murphy E was 2.740e-7. |
| Balanced 512-bit, stock GNFS from the saved checkpoint | Resumed snapshot 1 and saved snapshot 2 after a further 900 s. No first-phase work unit completed during this run. |

The compact search reduced the leading-coefficient search range and per-task
effort. It remained in polynomial selection at the cutoff, so the sieving
yield and effect on total factoring time are unknown. The 320-bit result uses
a longer budget than the earlier FLINT trial. That trial reached its cutoff
at 240 s.

- [GNFS follow-up run](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48616174026)
- [Verified 320-bit report](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48616174026/artifacts/16438579991)
- [Compact polynomial search report](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48616174026/artifacts/16438188236)
- [Updated stock 512-bit checkpoint](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48616174026/artifacts/16441030216)

## Balanced 320-bit sieve tuning

These cold runs used the same pinned CADO-NFS image and four threads. The harness
generated two independent balanced 320-bit semiprimes and checked each
completed result against both original factors. Jobs ran on separate
GitHub-hosted VMs. CPU models are included because the case 1 comparison
mixes hardware and profile effects.

| Profile | Case 0 | Case 1 | Case 0 CPU | Case 1 CPU |
| --- | ---: | ---: | --- | --- |
| Stock CADO-NFS | 572.36 s | Timed out at 660 s | Xeon 6975P-C | EPYC 7763 |
| Work scheduling | 602.27 s | 634.33 s | Xeon 6975P-C | Xeon 6975P-C |
| Earlier filtering | 578.56 s | 631.35 s | Xeon 6975P-C | Xeon 6975P-C |
| Lower algebraic large-prime limit | 579.02 s | 635.21 s | Xeon 6975P-C | EPYC 9V74 |
| Later filtering | Timed out at 660 s | 624.45 s | Xeon 8370C | EPYC 9V74 |

On case 0, lowering the algebraic large-prime limit reduced the relation count
from 2,482,263 to 1,942,209 and the linear algebra stage from 54.60 s to 46.90 s.
End-to-end wall time increased from 572.36 s to 579.02 s. Earlier filtering
collected 2,634,497 relations and also took longer. Later filtering
completed case 1 in 624.45 s but its stock comparison ran on a different CPU.
The native SIQS route reached the 660-second cap on case 0 on EPYC 7763.

- [Original-input tuning jobs](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48619873905)
- [Corrected scheduling run](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48620350396)
- [Independent-input tuning jobs](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48621024687)
- [Later-filtering jobs](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48622255351)
- [Native SIQS timing](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48620450201)

The harness needs Docker, Python and SymPy. Use a new work directory on every
cold run.

```bash
python3 benchmarks/core5_sieve_tuning.py stock 0 /tmp/cafa-stock-320
python3 benchmarks/core5_sieve_tuning.py late-filter 0 /tmp/cafa-late-filter-320
```

## Adaptive GNFS experiment

The `rc5/adaptive-gnfs` branch gives GNFS time to run on inputs near the SIQS
crossover. With a running Docker daemon, the controller caps the initial
SIQS attempt on 305–319-bit inputs at the smaller of 12 seconds and one quarter
of the budget. At 320 bits it uses the inexpensive native pretest first.
A smaller residual can still use the full native route.

With `--adaptive-gnfs` and at least 180 seconds available for a fresh
305–320-bit composite, Core V
asks CADO-NFS to stop after polynomial selection. It uses the same polynomial
and two matched special-q windows to compare default and variable sieve
shapes. The variable shape must produce at least 12% more unique relations
per second to be chosen. The result and checkpoint are reused on restart. Stock GNFS is the default.

On the original balanced 320-bit input, both routes verified both factors.

| Route | CPU model | Wall time |
| --- | --- | ---: |
| Stock | AMD EPYC 9V45 | 454.02 s |
| Adaptive | Intel Xeon 6975P-C | 592.34 s |
| Stock | AMD EPYC 9V74 | 536.05 s |
| Adaptive | AMD EPYC 9V74 | 688.99 s |

All four runs used four threads and separate GitHub-hosted VMs. Both adaptive
runs selected the stock sieve shape, which produced more unique relations per
second in the matched windows. In the latest run the two shapes collected
10,184 in 3.38 s and 16,827 in 6.58 s, respectively. Full-run timings include
the preparation and sampling costs.

The OpenCL prototype compares bucket updates in global memory with updates in
work-group local memory. It checks the output against a CPU reference, including
many simultaneous hits on the same cell. Both kernels matched the reference on PoCL and on an Intel Arc 140V using
Windows OpenCL directly. Across three batches on the Arc, each containing
2,097,152 synthetic hits, the median of the nine-launch medians was 0.350 ms
for global scores and 0.193 ms for local scores. Warm input-buffer setup took
3.4–4.3 ms. These timings cover isolated bucket updates and buffer setup.

Build Core V on `rc5/adaptive-gnfs` using the instructions below. Run the command with the decimal composite in `N`.
For the optional GPU probe, install Python's NumPy and PyOpenCL packages and
have an OpenCL GPU runtime available inside WSL.

```bash
./build/cafa-v --threads 4 --timeout 900 "$N"
python3 benchmarks/core5_opencl_sieve.py --device gpu
```

- [Adaptive GNFS checks](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48627972845)
- [First end-to-end verification](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48627408338)
- [OpenCL correctness check](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48627314488)

## 100-second sprint

All timing runs used the same synthetic balanced 320-bit semiprime. The
current stock GNFS reference completed it in 454.02 s on a four-thread
EPYC 9V45 runner. The sprint checks both factors against the generated
ground truth and records a result under 100 s only upon verified completion.

| Engine | Environment | Configuration | Result |
| --- | --- | --- | --- |
| msiqs | Linux runners | Four threads, 2LP, 3LP, and 3LP with LTO | Each reached 360 s |
| msiqs | Laptop, native Windows | Eight threads, 3LP | Reached 240 s |
| msiqs | Laptop, native Windows | Four threads, 2LP | Reached 130 s |
| YAFU | Linux runner | Four threads, AVX2/BMI2, 2LP | Reached 360 s |
| YAFU | Linux runner | Four threads, AVX2/BMI2, 3LP | Reached 360 s |

The SIQS trials reached their caps without a verified factorization. The result
under 100 s remains open for this input.

The OpenCL prototype now generates its sieve scores from the roots of a
real SIQS polynomial for this input. On an Intel Arc 140V, it checked
all 262,144 scores and returned the same shortlist of 64 candidates
as the CPU reference. The median warm score-and-readback time was
0.417 ms over nine runs. The test reuses one resident root table and
covers scoring and candidate compaction. Relation factoring, merging,
and the matrix solve remain outside this measurement. The repository
harness also verifies the scores under PoCL.

- [Updated msiqs comparison](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48746433764)
- [Pinned Windows msiqs build](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48746731762/job/149852138501)
- [YAFU comparison](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48753274046)
- [OpenCL polynomial verification](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48753116310)

On `rc5/siqs-sprint`, run the polynomial check with Python, NumPy, PyOpenCL,
and an OpenCL runtime.

```bash
python3 benchmarks/core5_opencl_polynomial.py --device gpu
```

## 100-second GNFS profiles and OpenCL relation recovery

Five four-thread CADO-NFS jobs used a hard 100-second computation budget on
the same synthetic balanced 320-bit input. All five reached the cap during
relation collection. The stock run collected 563,464 raw relations toward
its initial 2,200,000 target. Runner CPUs differed across profiles.

| Profile | Raw relations at the cutoff |
| --- | ---: |
| Stock | 563,464 |
| Short polynomial search | 494,155 |
| Short polynomial search, lower starting special-q | 458,812 |
| Short polynomial search, GGNFS-style bounds | 358,288 |
| Short polynomial search, fewer cofactor curves and larger factor bases | 261,163 |

The OpenCL SIQS experiment now updates roots across a polynomial family on
the device, sieves, and returns candidate positions with their prime hits.
The host divides the actual polynomial norms by the indicated primes and
verifies the resulting smooth or partial relations. All three Arc tests
below used the same 16 polynomials and recovered the same four verified
two-large-prime relations from 8,279 candidates.

| Arc 140V path | Median kernel time | Median scoring and recovery pass |
| --- | ---: | ---: |
| Upload a root table per polynomial | 0.806 ms | 17.112 ms |
| Update resident roots | 0.876 ms | 2.269 ms |
| Update resident roots and fuse scoring with recovery | 0.771 ms | 2.164 ms |

The pass timing includes the per-polynomial upload when applicable and the
candidate readback. It excludes the one-time root setup and CPU verification.
A wider resident run on 64 polynomials screened 65,969 candidates and proved
one single-large-prime relation and nine double-large-prime relations. These
tests cover collection and exact verification. Full 320-bit GPU
factorization and an end-to-end time below 100 seconds remain open.

Run the Arc test with Python and an installed OpenCL runtime.

```bash
python benchmarks/core5_opencl_relations.py --polynomials 16 --fused
```

- [100-second GNFS profiles](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48757187730)
- [OpenCL relation verification](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48758568955)

## Cofactor yield and the 100-second end-to-end attempt

This experiment uses the original balanced 320-bit semiprime. Every accepted
cofactor is prime-checked and multiplied back into its exact polynomial norm.
The resulting signed factorization is checked as a square congruence modulo
the benchmark integer before it can reach the matrix.

On 32 polynomials, plain score, prime-power score, and norm-adjusted score
all recovered the same total of eight partial relations using the first batch
screen. A wider batch screen and Pollard p−1 raised the total to 17;
none remained after singleton large-prime columns were removed. Increasing
the shortlist to around 4,096 positions per polynomial also failed to
produce a surviving relation in the 16-polynomial probe.

| Arc 140V test | Polynomials | Verified relations | After singleton removal | Factors |
| --- | ---: | ---: | ---: | --- |
| First fused pipeline run | 256 | 83 | 0 | Unresolved |
| Full 100-second run | 911 | 302 | 1 | Unresolved |

The full run includes factor-base construction, OpenCL setup, all work on
4 distinct polynomial families, CPU cofactor certification, filtering,
and the matrix attempt. It spent 100.06 wall-clock seconds. The pass processed 484,595 candidates. The matrix produced 0 square dependencies.

The matrix regression test constructs two relations modulo 77 with identical
parity rows and recovers the factor pair 7 and 11 from their dependency.

```bash
python benchmarks/core5_relation_yield.py --opencl gpu --polynomials 2048 --pminus1 2048 --batch-factor 4
```

- [Relation yield and factor recovery checks](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48761029869)

## Build on Ubuntu or WSL

For the GNFS route, also have a working Linux Docker daemon accessible from WSL.
Build and run from a Linux filesystem inside WSL.

```bash
sudo apt update
sudo apt install -y build-essential cmake git libgmp-dev libecm1-dev python3

git clone -b rc5/adaptive-gnfs https://github.com/Itz-Krizh/CAFA-U.git
git clone https://github.com/danaj/msiqs.git
git -C msiqs checkout --detach 6051f4cdb825c41e9a3b0d4540448b4aa2b2064f
cd CAFA-U

cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
  -DCAFA_CORE_V=ON -DCAFA_GMP_ECM=ON \
  -DCAFA_MSIQS_SOURCE="$(realpath ../msiqs)"
cmake --build build --target cafa -j4

./build/cafa-v 8051
```

The command below uses the same balanced 512-bit input as the benchmark.
Run it again to resume. The input, work directory, threads and CADO image must
match the original run. The time limit is in seconds and applies to each
invocation. Container cleanup may add time after the limit. This prototype caps
the CADO container at 8 GiB.

```bash
N=8079207135086358746106793730003515636257061146194512830017079359388161649369453011093181558292868646584039716826541836893218630481360686772783824344860333
./build/cafa-v --threads 4 --timeout 3600 --workdir "$HOME/cafa-v-work" "$N"
```

To use the [updated GitHub Actions checkpoint](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48616174026/artifacts/16441030216), extract its contents into `cafa-v-work`. The extracted directory directly inside `cafa-v-work` should be named after the decimal composite.

Core V reports `unresolved` in its JSON if it runs out of time. Pass
`--require-complete` to also get a nonzero exit status in that case. The
`core5_gnfs` event records the work directory, the snapshot used for a resume,
and the elapsed time. Use a fresh work directory for a cold benchmark.
