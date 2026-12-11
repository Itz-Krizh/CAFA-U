# Core V Operation Sub-100

The goal is a verified split of a fresh balanced 320-bit input in under
100 seconds on the Core Ultra 7 256V and Arc 140V laptop. The experiment uses
a fresh development input and generates a separate holdout. The holdout was
held back from tuning. Core IV, the stable dispatcher, and checkpoint code
are outside the experimental diff.

## Inputs and verification

The generation command draws two independent 160-bit primes, rejecting
pairs with a product below 320 bits and pairs with identical primes. It
writes each composite alone. The development value used here is checked in
as `benchmarks/core5_sub100_development.txt`. No file containing expected
factors was supplied to the solvers. Successful runs must return two
different 160-bit integers, pass exact multiplication, and pass OpenSSL's
`BN_check_prime` for each factor. The input generator uses its own
strong probable-prime test. [OpenSSL verification method](https://docs.openssl.org/3.5/man7/ossl-guide-migration/)

Runs on the laptop used Windows 11, Python 3.14.7, OpenSSL 3.5.7 and the
Windows Balanced power plan. The benchmark scripts record the
backend identity, full process wall time and final verification. Dedicated
temperature and power telemetry were unavailable. Cold runs start without
a saved relation database. Engine setup takes place inside the clock.
The installed toolchain is a prerequisite. The hosted CADO record reports
container provisioning separately and includes it in the verified total.

## Model and acceptance gates

Every relation is an equation with a square on one side. Replacing each
prime exponent by its parity records what needs to cancel. Two odd
exponents add to an even exponent. When every column cancels, multiplying
those relations produces a square congruence. A nontrivial square congruence
can yield a factor by taking a greatest common divisor. For example,
10² and 32² are both 23 modulo 77. Multiplying gives 320² ≡ 23² modulo
77, and gcd(320 − 23, 77) = 11. The other factor is 7.

An unmatched large prime makes its row unusable in a dependency. The same
argument applies to an ordinary factor-base prime that occurs in just one
remaining row. The matrix diagnostic first peels unmatched large primes,
then peels singleton columns of every kind. It measures rows, active
columns, rank, and the number of dependencies. Every row peeled in the
second pass has its own pivot. If the exact solver finishes without a
split, matrix nullity is the remaining relation count minus rank. A matrix
can have dependencies that give only trivial GCDs.

For a matrix with C columns, C + 1 rows guarantee at least one
dependency, although a lower-rank matrix can give a dependency sooner.
This gives a sufficient row count for a specified matrix. Factoring still
requires a nontrivial square congruence. The actual full
factor-base and active counts are reported below. The older Arc run
already established rank 285 from 285 post-large-prime rows and zero
dependencies. It gave no measured linear algebra time for a production
matrix. Its repeated checks measured the cost of testing a small system.

A kernel change must preserve identical exact relation results on a fixed
sample. Continuing the Arc route toward sub-100 then requires a measurable
core of rows after all-column peeling and progress toward dependencies
within the laptop time budget. The budget must leave time for filtering,
matrix solving and independent verification. Until a viable matrix is
observed, projecting end-to-end time from raw relations would be
unsupported. A native backend configuration qualifies for a milestone
only if it cold-starts, completes, and passes the factor checks on the
laptop within that milestone. Holdout testing starts after a development
candidate clears the target.

## Architecture and source evidence

The direct OpenCL scorer visits the entire factor base in each tile, once
to score and again to recover hits. For primes larger than a tile, most
tiles have no hit. The experimental bucket path visits those primes
globally once, bins each actual strike by tile, and reuses that list for
scoring and recovering prime indices. Smaller primes remain in local
strided loops. Counts are bounded, and overflow aborts instead of silently
dropping a prime. This is original CAFA-U OpenCL work applying an
established sieving idea.

The CUDA-MPQS paper measures RSA-100, a 330-bit challenge modulus, including
parameter tuning. The RTX 5070 Ti configuration reports a five-run median
of 51.01 s, with 36.97 s sieving and 13.65 s of linear algebra. The same
paper reports 1,028.04 s for a 25 W Jetson Orin Nano on an older flag set.
The implementation batches polynomials and keeps trial division,
matching, filtering machinery and Block Wiedemann on-device. Its packed
filtering study also reports configurations where large-prime pairing
produces only trivial GCDs. The public repository supplies source and
archived benchmark evidence. [Paper](https://arxiv.org/abs/2610.07126)
[Implementation](https://github.com/drjanosch42/cuda-mpqs)

The transferable principle is to bin rare hits and batch work across
polynomials. CUDA launch geometry, NVIDIA-specific memory layouts, and
the measured runtime need fresh validation on Intel's integrated GPU.
The native OpenCL prototype still synchronizes with Python per
polynomial, and the full device-resident architecture remains untested
on Arc. [Intel GPU shared local memory](https://www.intel.com/content/www/us/en/docs/oneapi/optimization-guide-gpu/2025-0/shared-local-memory.html)

For CPU execution the pinned native msiqs build is an established SIQS
backend. It provides a useful local comparison of the default and forced
three-large-prime policies. YAFU and Msieve are additional mature CPU
comparators. An attempt to obtain the Windows Msieve build failed because
its host could not be resolved, and this execution environment denied
WSL launch. Stock CADO-NFS remains the hosted GNFS control. Its hosted
data are reference measurements with a different processor and thread
budget. [msiqs](https://github.com/danaj/msiqs)
[Msieve](https://sourceforge.net/projects/msieve/files/msieve/Msieve%20v1.53/)
[CADO-NFS](https://github.com/cado-nfs/cado-nfs)

## Laptop observations

### Cycle 1 · Native msiqs default

The hypothesis was that a mature native two-large-prime collector could
complete the fresh modulus within the laptop budget. The pinned msiqs
build split it in **505.92 s**, including factor verification, on eight
workers. Collection used 502.6 s. Matrix construction took 0.297 s, Block
Lanczos took 2.698 s, and checking dependencies took 0.166 s. The third of
63 candidate dependencies tested yielded the split. This clears the
first milestone. The 450 s milestone remains a separate test.

| Stage | Evidence |
|---|---:|
| Raw relations collected | 884,844 |
| Fully smooth raw rows | 14,501 |
| One-large-prime raw rows | 265,827 |
| Two-large-prime raw rows | 604,516 |
| Rank in large-prime columns | 822,263 |
| Large-prime-free combinations available | 62,581 |
| Target used by msiqs | 62,431 |
| Reduced matrix | 61,488 × 61,552 |
| Nonzeros | 4,548,571 |

The 62,581 combinations are the difference between the number of raw
rows and the rank in the large-prime columns. They cancel those columns
before the factor-base matrix is solved. The exact target, matrix and
timings are measured for this run. At one minute the engine reported
63,261 raw rows and 1,063 large-prime-free combinations. At seven minutes
those counts were 700,969 and 34,547. Matching is nonlinear, so the
first-minute raw collection rate does not determine the finish time.

Holding the measured non-collection time and the target constant, the
collection would have roughly 96.7 s in a 100 s end-to-end run. That is
about 5.2 times shorter than this baseline's collection. This arithmetic states the required improvement for this particular
configuration and workload.

### Cycle 2 · Sparse buckets and the full Arc matrix

The hypothesis was that indexing actual sparse hits would speed up Arc
collection while preserving exact relation output.

| 2,048-polynomial comparison | Direct | Bucketed |
|---|---:|---:|
| Wall time | 9.00 s | 9.34 s |
| OpenCL pass total | 6.29 s | 6.38 s |
| Certified rows | 4,626 | 4,626 |
| After large-prime singleton peeling | 49 | 49 |
| After all-column singleton peeling | 0 | 0 |
| Square dependencies | 0 | 0 |

Both profiles returned identical certified-relation SHA-256 fingerprints.
Both also passed a separate check against the CPU reference for shortlist
positions and prime hits. Sparse buckets did not demonstrate a speed
benefit in this pair. A bucket is a valid representation, but this
driver and batching strategy do not justify further investment in it
as the route to the milestone.

At the 100 s budget the bucketed profile processed 23,155 polynomials and
certified 46,112 rows. There were 434 fully smooth rows and four partial
rows left after large-prime peeling. The 438 surviving rows touched 3,483
columns. Full peeling removed the entire matrix, proving rank 438 and
zero dependencies for the observed set. The factor base held 206,586
primes, plus the sign column. With that nominal size, 206,588 rows
already free of large-prime columns would guarantee a dependency. The exact threshold depends on the rank of the rows collected. The
observed Arc samples yielded an empty fully peeled matrix.

Repeated filtering and solve checks took 4.80 s in the budget run. That
measures the small checks. The production-scale laptop solver evidence
comes from msiqs and its different matrix. The Arc pass took 73.81 s.
Even an instantaneous pass would leave roughly 26.3 s for the same
measured work and produce the same empty matrix. An end-to-end runtime
estimate for Arc is unsupported. Future device work would need a
different relation acceptance and matching pipeline before a solver port
is justified.

### Cycle 3 · Native msiqs with three large primes

The hypothesis was that allowing a third large prime and using the
backend's smaller associated factor base would build enough usable
combinations sooner. The eight-worker cold run on the same input timed
out at **650.04 s**. At its last recorded checkpoint, 600 s, it had
551,222 originals and 10,126 of its target 43,005 large-prime-free
combinations. At seven minutes it had 4,468 combinations, compared with
34,547 for the default after seven minutes and two seconds. The flag
changes multiple internal tuning parameters. This trial compares the two
policy bundles and leaves the effects of individual tuning parameters unresolved.
The default is the verified laptop baseline.

## Hosted reference

Stock CADO-NFS independently split the same development composite on a
hosted four-vCPU Intel Xeon 6975P-C with an 8 GiB container limit. It
took **747.16 s** including the 3.92 s container provisioning and the
final factor check. The two factors agreed exactly with the laptop run.
The earlier 454.02 s hosted record belongs to the previous audit input.
[Hosted run and raw CADO log](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48798013982)

The native msiqs and hosted CADO completions are third-party backend
results. The blind harness, matrix diagnostics, profiling and OpenCL
prototype are CAFA-U experimental work. The public command, checkpoint
resume, and Linux candidate checks passed.
[Candidate checks](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48798014028)

## Reproduce on the laptop

From the repository at `rc5/sub100`, use an OpenSSL 3 Python environment and
a native msiqs executable built from
[pinned source](https://github.com/danaj/msiqs/tree/4e0abea785a48b3ab248db438a3eeb2b3dc30dc3).
The exact executable fingerprint used here is in the results file.
Use a fresh output directory for every timed run.

```powershell
$n = (Get-Content benchmarks/core5_sub100_development.txt).Trim()
python benchmarks/core5_cofactor_test.py
python benchmarks/core5_sub100_bench.py msiqs .\msiqs.exe benchmarks/core5_sub100_development.txt .\native-default --threads 8 --seconds 1050
python benchmarks/core5_sub100_bench.py msiqs .\msiqs.exe benchmarks/core5_sub100_development.txt .\native-3lp --threads 8 --mode 3lp --seconds 650
python benchmarks/core5_relation_yield.py --opencl gpu --n $n --bucketed --polynomials 32768 --cofactor-mode wide-single --bound 6000000 --candidates 32 --a-factors 12
python benchmarks/core5_sub100_bench.py generate .\fresh-inputs
```

Drop `--bucketed` and set `--polynomials 2048` to reproduce the direct
sample. Run the same sample with `--bucketed` for the exact-output pair.
The repository includes the fixed development composite and the full
[benchmark result bundle](../benchmarks/core5_sub100_results.json).
A new development input and protected holdout can be generated without
saving either prime factor.

## Remaining work

The first native laptop split is verified. Further native measurements
should profile the collection path on the same laptop and compare a
different mature engine before retuning the release dispatcher. A
GPU follow-up needs a batched cofactor and matching model that builds a
viable parity matrix. The observed sparse-bucket change provided no such
evidence. A timed Arc completion, a native win under 450 s, and the
sub-100 holdout repeats are open.
