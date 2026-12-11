# Core V native engine experiments

These experiments build a pinned MIT-licensed msiqs derivative for the
Core Ultra 7 256V on Windows. The successful 505.92 s laptop baseline used
upstream msiqs. This branch adds native kernel work and instrumentation,
along with a cold-run comparison harness. The public factorizer and Core
IV are outside the experimental diff.

[Upstream revision](https://github.com/danaj/msiqs/tree/4e0abea785a48b3ab248db438a3eeb2b3dc30dc3)
[Upstream MIT license](../experiments/core5-native/LICENSE.msiqs)

## What the engine does

For many small primes, the sieve finds positions where a quadratic
polynomial is divisible by that prime. A larger score means the value
has more known prime factors. Exact division and cofactor splitting then
decide whether it is a valid relation. The collector combines relations
until the exponents of the remaining large primes cancel. Combining
those rows a second time makes every prime exponent even, which gives a
square congruence from which the engine can extract a factor.

The source uses Gray-code families to reuse polynomial work. Each worker
has its own sieve, roots and exact arithmetic scratch. The coordinator
merges relations into the large-prime elimination graph and invokes
Block Lanczos when the matrix is ready. The 320-bit two-large-prime
policy used 62,334 factor-base primes and a half interval of 135,936
positions on the original development modulus.

## Original changes

- The Windows profiler exposes live worker, sieve, candidate and
  relation counters. CAFA-U adds native wall and thread CPU clocks,
  separate dense and sparse sieve measurements, and process-level CPU
  and memory telemetry. Worker counters transfer only at normal
  publication boundaries.
- The AVX2 sparse loop tests eight pairs of roots for in-range hits at a
  time, then adds the weights only for real hits. This skips the stock
  padding writes in that path. Its tests compare exact scores for both
  ordinary and saturating arithmetic.
- The derivative can select cache block size without rebuilding. An
  independent factor-base knob scales the 311–330-bit ordinary
  two-large-prime policy. Its large-prime bounds and relation target
  follow upstream calculations. These knobs are limited to cold
  experiments so a saved relation job keeps its original parameters.
- A fixed polynomial cap supports paired measurements with equal
  mathematical work. An incomplete prefix is recorded separately from a
  factorization or a wall timeout. The Windows harness can limit a test
  process to the four performance or four efficiency cores using the
  OS-reported classes.

The Windows binary is built with GCC using `-O3 -march=x86-64-v3
-mtune=alderlake -falign-loops=32`, GMP and pthreads. Compiler target
flags are the same across each paired comparison. A profile build
adds instrumentation that the control build omits. The original
laptop executable uses a different build fingerprint, so its result is
the historical reference.

## Scope and benchmark conditions

The branch records elapsed time from the native process setup until
independent verification. A cold run creates a new work directory and
starts with no journal or saved relations. Tests use only the generated
composite. Any split must yield two distinct 160-bit prime-tested
integers with the exact expected product. The designated holdout
remains unused.

Windows exposed two classes of four logical processors. Tests report
actual CPU seconds as well as wall time. Memory reporting is process
working set and page faults. Memory bandwidth, hardware cache misses and temperature were unavailable. WSL launch returned
`Wsl/E_ACCESSDENIED`, and Docker was unavailable locally. Accordingly,
no local GNFS timing was produced. The hosted CADO-NFS reference for
the same initial development input is 747.16 s. [Hosted reference](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48798013982)

[Microsoft CPU-set structure](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-system_cpu_set_information)
[Intel 256V specifications](https://www.intel.com/content/www/us/en/products/sku/240954/intel-core-ultra-7-processor-256v-12m-cache-up-to-4-80-ghz/specifications.html)

## Profile of ordinary collection

The instrumented full-budget repeat timed out in **720.16 s**. The final
live sample at 718.17 s recorded 5,320,704 polynomials, 728,757 accepted
originals, and 38,004 of the required 62,431 large-prime-free combinations.
The historical 505.92 s completion remains the verified reference.

| Work measured before the final live sample | Summed time | Share of worker-active wall time |
|---|---:|---:|
| Sieve passes | 3,906.98 s | 68.3% |
| Candidate scan | 122.38 s | 2.1% |
| Candidate filter | 324.64 s | 5.7% |
| Resieve | 348.46 s | 6.1% |
| Exact candidate evaluation | 134.55 s | 2.4% |

Parallel worker time totals 5,722.40 seconds. A worker's elapsed time
includes periods when Windows schedules it out. The worker CPU clocks
totaled 1,449.92 seconds, and the OS measured about 1,462.39 process CPU
seconds near shutdown. That is roughly 2.03 fully busy cores averaged
over the 720 s run. Workers spent 9.75 summed seconds parked, and the
coordinator spent 1.33 seconds merging worker publications. Measured
cofactor splitting was 79.71 summed seconds inside candidate evaluation.
These results identify the sieve as the largest measured stage and give
little reason to redesign the merge queue. The unclassified worker time
includes root updates, family preparation and scheduling. Peak process
working set was 135.3 MiB.

A later prefix with the dense/sparse split reported 52.40 s of dense sieve
time and 80.71 s of sparse sieve time across its workers. The sparse part
was about 42% of worker-active wall time in that prefix. If the overall
68% sieve share stayed fixed, eliminating that entire share could at most
give about 3.2× speedup. Reaching 100 s from the historical workload
requires about 5.2× faster collection. These are fixed-work calculations.

## Exact-work comparison

Each row below ran 196,608 polynomials on the same development input.
Wall times include setup, and CPU times include the whole engine process.
All same-factor-base configurations produced the same counts. The OS
performance evidence varied across samples, so CPU cost and output are
also reported.

| Configuration | Wall s | CPU s | LP-free | Target |
|---|---:|---:|---:|---:|
| Control, first | 25.04 | 48.39 | 423 | 62,431 |
| AVX2 sparse | 40.94 | 70.77 | 423 | 62,431 |
| 48 KiB blocks | 27.66 | 50.09 | 423 | 62,431 |
| 48 KiB and AVX2 | 33.52 | 66.38 | 423 | 62,431 |
| 16 KiB blocks | 26.14 | 51.31 | 423 | 62,431 |
| 85% factor base, first | 13.27 | 76.11 | 313 | 53,081 |
| Four P cores | 21.44 | 64.81 | 423 | 62,431 |
| Four E cores | 23.42 | 61.66 | 423 | 62,431 |
| Control, last | 24.49 | 49.61 | 423 | 62,431 |
| 85% factor base, repeat | 8.32 | 58.47 | 313 | 53,081 |
| Control repeat | 11.30 | 74.73 | 423 | 62,431 |

The AVX2 loop had higher elapsed and CPU cost. Neither alternate cache block size
showed a gain against stock, and combining 48 KiB blocks with
AVX2 was also slower. Four P and four E cores produced identical row
counts. Their longer CPU costs and the variation in scheduled CPU time
give no evidence to change the worker default.

The 85% factor-base configuration has fewer columns to cover and loses
some smooth relations. Its repeated pair showed useful progress toward
its own target of 0.0101 percentage points per CPU second versus 0.0091
for the default. A second development modulus gave 0.0135 versus 0.0106
percentage points per CPU second. The first 85% run had higher CPU cost
and there was substantial variation across Windows runs. These observations justified a full trial. The two-worker P-core check on the second input took 21.76 s,
with 38.91 CPU seconds and the same 273 usable combinations as the
eight-worker run.

### Cold result for the smaller base

The uninstrumented 85% run timed out in **650.07 s** on the initial
development modulus. The last progress report, at 639 s, had 562,697
accepted originals and 23,876 of 53,081 large-prime-free combinations
after roughly 5.5 million polynomials. The default profiled run had
38,004 of 62,431 after 5.32 million polynomials. The smaller base reduced
the matrix target by roughly 15%. The decline in combinations outweighed
that reduction in the full-budget tests. Peak process working set was
about 120.0 MiB.
The verified 505.92 s upstream result still leads. Every sub-450
laptop milestone remains open.

## Compiler comparison

GCC trained on a third synthetic composite, using 65,536 polynomials,
and rebuilt with profile-guided optimization. The two measured inputs
were separate from the training case. The executions had identical
explicit arithmetic settings and completed the same 196,608 polynomials
per row. The raw relations and LP-free combination counts matched in
both pairs.

| Input | Ordinary wall s | PGO wall s | Ordinary CPU s | PGO CPU s |
|---|---:|---:|---:|---:|
| Initial development | 25.02 | 38.70 | 51.03 | 79.59 |
| Second development | 24.88 | 32.96 | 43.94 | 75.75 |

Both pairs used more CPU and wall time in the PGO build. The ordinary
build remains the experimental default. [GCC profiling options](https://gcc.gnu.org/onlinedocs/gcc/Instrumentation-Options.html)

## Reproduction

The [Windows build and score tests](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48805350140)
produced the `core5-windows` artifact. Save its executables and adjacent
GMP and pthread DLLs together. The workflow records the GCC and GMP
versions, compiler flags, upstream revision, and the build procedure.
The compressed build SHA-256 was
`272fcd78166c0bc80cc7b1baa5ced682cfeabd5f2430e1af2a9ef2c4e7934571`.

From the repository root at `rc5/sub100` on Windows, use a fresh output
folder for each invocation.

```powershell
$inputFile = "benchmarks/core5_sub100_development.txt"
python benchmarks/core5_native_windows.py .\core5-windows\cafa-native-control.exe $inputFile .\native-fb85 --threads 8 --seconds 650 --fb-scale 0.85
python benchmarks/core5_native_windows.py .\core5-windows\cafa-native-profile.exe $inputFile .\native-profile-prefix --threads 8 --seconds 110 --polynomials 196608
python benchmarks/core5_native_windows.py .\core5-windows\cafa-native-pgo.exe $inputFile .\native-pgo-prefix --threads 8 --seconds 110 --polynomials 196608 --fb-scale 0.85
```

For a directly matched compiler control, run the third command with
`cafa-native-control.exe` and a new output path. The fixed-work prefix
writes exact raw and large-prime-free counts and has no saved relation
state. The results include separate OS CPU measurements and explicitly
record timeouts. [Raw results](../benchmarks/core5_native_results.json)

The central remaining question is how to increase large-prime-free
combinations per CPU second at scale. Structural changes to the
relation policy or a different collecting architecture need independent
full-run evidence. The published 505.92 s laptop split remains the
reference for such a comparison.

The [candidate checks](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48805350087) passed, including the public dispatch and checkpoint-resume smoke tests.
