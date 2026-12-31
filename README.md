# CAFA-U — High-Performance Integer Factorisation Engine

**CAFA Universal · Stable release 0.9.0 · Linux x86-64 · GPLv3**

CAFA-U (CAFA Universal) is an open-source experimental integer factorisation (integer factorization) engine written in C++20 for computational number theory. It combines the native CAFA V10 core and Chunk Mathematics determinant tests with GMP multiprecision arithmetic, Pollard–Brent rho, Pollard p−1, two-stage elliptic curve factorisation (ECM) and a self-initializing quadratic sieve (SIQS). The larger SIQS collector supports double large-prime recovery, parallel collection, checkpoint replay and hybrid sparse/dense GF(2) elimination.

CAFA-U is designed for research into prime factorisation, semiprime factorisation and the performance of hybrid factoring algorithms. It provides a native command-line interface, exact factor-product verification and reproducible comparison benchmarks. In a frozen 100-case benchmark of balanced 256-bit semiprimes using the pinned msiqs backend, it achieved a 12.33-second median process wall time. The measured results, experimental limits and comparison conditions are documented below.

[Download CAFA-U 0.9.0](https://github.com/Itz-Krizh/CAFA-U/releases/tag/v0.9.0) · [Performance and methodology](docs/PERFORMANCE.md) · [Cite CAFA-U](CITATION.cff) · [Report an issue](https://github.com/Itz-Krizh/CAFA-U/issues)

## Quick start

Download the Linux x86-64 archive from [GitHub Releases](https://github.com/Itz-Krizh/CAFA-U/releases/tag/v0.9.0). The portable binary includes the pinned msiqs backend and was built for Ubuntu 24.04-era x86-64 Linux.

```sh
sudo apt install libgmp10 libgmpxx4ldbl libgomp1
tar -xzf cafa-u-0.9.0-linux-x86_64.tar.gz
./cafa-u-0.9.0-linux-x86_64/cafa 8051
```

## Performance highlights

| Engine path | Measured workload | Result |
| --- | --- | --- |
| Core I | Universal-64, 14,374 archived inputs | 143.511 ms internal batch time |
| Core II | Balanced 160-bit semiprimes | 0.209–0.262 s |
| Core III | Three balanced 224-bit cases | 13.289–16.422 s per-case median wall time |
| Core IV with msiqs | Blind suite of 100 balanced 256-bit semiprimes | 100/100 verified, 12.33 s median |
| Core IV with msiqs vs FLINT 3.6 | Paired comparison on the same 100 inputs | 6.24× median paired speedup |

The [performance ledger](docs/PERFORMANCE.md) gives the historical test conditions and sources. The Core IV benchmark sections below link to the complete 100-case results.

## Build from source

Requirements: Linux x86-64 with LP64, GCC with C++20 support, GMP and GMP C++ development headers, OpenMP, CMake >= 3.20. Python 3 with SymPy is needed only for validation. On Debian/Ubuntu:

```sh
sudo apt update
sudo apt install build-essential cmake libgmp-dev python3 python3-sympy
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j2
ctest --test-dir build --output-on-failure
./build/cafa --version
```

The release targets Linux x86-64. Windows users can build in an Ubuntu WSL2 environment. The default build is portable across supported x86-64 CPUs, and `-DCAFA_NATIVE=ON` targets the compiling CPU. The GitHub source bundle includes the pinned msiqs source under `third_party/msiqs`. Configure with `-DCAFA_MSIQS_SOURCE="$PWD/third_party/msiqs"` to include that backend. The `cafa-research` executable is for experiments.

## Usage

Run `cafa <number>` to let the release controller choose an engine for each
remaining composite. The controller uses the native 64-bit core, bounded
quick checks, size-tiered ECM and SIQS. A build with msiqs selects it
automatically for 225–256-bit composites when no explicit sieve budgets
were supplied. Builds without msiqs use native SIQS in that range. Above
256 bits, automatic mode uses bounded ECM to look for a smaller factor and
may report an unresolved cofactor.

```sh
./build/cafa 1000000016000000063
./build/cafa 91 8051
printf '91\n8051\n' | ./build/cafa
./build/cafa --profile balanced 8051
./build/cafa --help
```

Each input produces one JSON Lines record. Integer values are strings to preserve arbitrary precision. Factors are repeated according to multiplicity. The product is checked exactly by the engine. The CLI accepts decimal integers >=2 with a maximum size of 4096 bits (and 1234 input characters); accepting an integer does not promise it can be completely factored. Full SIQS search is limited to residual composites of at most 256 bits in this candidate. Large primality labels are probable unless GMP reports definite primality. No large-prime certificates are emitted.

| Profile | Purpose | Default rho steps | Default sieve positions | Factor base bound | Collector workers |
|---|---|---:|---:|---:|---:|
| auto (default) | Selects engines from the size and split history of the remaining composite | 100,000 | Size-tiered | Size-tiered | 4 |
| standard | General evaluation; original scheduler | 100,000 | 469,762,048 | 250,000 | 1 |
| balanced | Experimental medium-size adaptive SIQS path; original fallback | 100,000 | 469,762,048 | 250,000 | 1 |
| extended | Experimental larger balanced composites; SIQS-oriented; ECM disabled | 100,000 | 4,500,000,000 | 1,000,000 | 4 |

Native inputs use the same V10 core in every profile. `--threads 1..16` controls parallel sieving and the Core IV ECM campaign. `--rho-steps`, `--sieve-positions`, `--factor-base` override their respective defaults. The rho step setting applies to the multiprecision rho search, not the native core. Sieve budgets are per search (smaller non-resumable searches are capped at 2 billion positions); fallback or recursively split residuals may perform more work. Neither these settings nor the profiles impose a strict elapsed-time or memory limit. Use a process-level timeout and resource limits for unattended jobs. A value of zero for sieve positions disables SIQS. Explicit CLI settings replace the historical CAFA_* environment switches for the public CLI. Experimental compiler and cofactor paths are not selected by default.

For a large SIQS search, `--checkpoint DIR` enables a local journal and
selects the original standard profile if no profile was specified. Use
`--profile extended` to resume a checkpoint originally created in extended
mode. Auto mode does not support checkpoints. Resume with the same input, polynomial settings and factor-base bound, increasing `--sieve-positions` if necessary. Checkpoint directories can be large; use a trusted local directory, not untrusted downloaded journal files. This is a relation journal, not a snapshot of every engine, and is not guaranteed safe against power loss. See the checkpoint test for a bounded reproduction.

## Output contract (candidate)

```json
{"n":"91","status":"complete_proven","factors":[{"value":"7","status":"prime"},{"value":"13","status":"prime"}],"elapsed_us":12.459,"rho_steps":0,"multiprecision_chunk_minors":0,"multiprecision_chunk_hits":0,"sieve_positions":0,"relations":0}
```

The elapsed time above is illustrative. Statuses are `complete_proven`, `complete_probable`, and `unresolved`. Component statuses are `prime`, `probable_prime`, and `unresolved_composite`. `complete_probable` means that no unresolved composite was returned, but at least one factor is probable rather than definitely prime. The JSON counter names refer to multiprecision chunk statistics; they do not count all native V10 chunk operations. Diagnostics go to stderr. Exit status 0 means a valid result record was emitted for each input, even if unresolved; `--require-complete` requests status 3 for unresolved results. Code 1 denotes an engine error and 2 invalid input/options. A batch may contain valid records before an input or engine error stops processing. A public C/C++ library ABI is not yet provided.

## Core IV balanced 256-bit benchmark

Core IV can use the optional threaded [msiqs](https://github.com/danaj/msiqs)
backend by Dana Jacobsen, which is MIT licensed. Build it from a local checkout
of the pinned source. The public `cafa` command selects this backend in auto
mode. The experimental `cafa-c4` command accepts `--c4-msiqs` for explicit
benchmarking.

```sh
git clone https://github.com/danaj/msiqs.git ../msiqs
git -C ../msiqs checkout 6051f4cdb825c41e9a3b0d4540448b4aa2b2064f
cmake -S . -B build-c4 -DCMAKE_BUILD_TYPE=Release -DCAFA_NATIVE=ON \
  -DCAFA_MSIQS_SOURCE="$(realpath ../msiqs)"
cmake --build build-c4 --target cafa cafa-c4 -j4
./build-c4/cafa 91151177694579970249346364269375506621101112220719073094319228574114791839827
python3 benchmarks/core4_balanced.py build-c4/cafa-c4 --threads 4 --cases 5 --limit 30
```

The benchmark requires Python and SymPy. It generates five independent
256-bit semiprimes from 128-bit primes, verifies the returned factors against
the generated pairs and checks each process's wall time against the requested
limit. The build and benchmark run on Linux x86-64.

For individual inputs, use `cafa N`. The optional backend handles 225–256-bit composite residues in the auto
profile. Core IV checks the returned partition exactly and processes the
divisors through its existing recursive factorization path. If msiqs returns
the input unsplit, Core IV tries its native search. Native sieve factor-base
and position overrides are incompatible with this option. The msiqs attempt
has its own work limits and reports elapsed time in the controller telemetry.
Use a process-level timeout if you need a hard limit on an individual search.

## Frozen Core IV blind 256-bit benchmark

The frozen release factored **100 of 100** balanced 256-bit semiprimes.
Every case finished within 30 seconds. All 100 splits came from msiqs.

| Measure | Process wall time |
| --- | ---: |
| Fastest | 7.16 s |
| Median | 12.33 s |
| 95th percentile | 18.30 s |
| Slowest | 20.74 s |

The build pinned [Core IV](/Itz-Krizh/CAFA-U/commit/758b475eea732ecfe86012123ed1091c46dc0f7d) and
[msiqs](https://github.com/danaj/msiqs/commit/6051f4cdb825c41e9a3b0d4540448b4aa2b2064f).
After the build, the generator drew distinct pairs of 128-bit primes with
exactly 256-bit products. Ten Linux runners timed copies of the same
portable binary using only `cafa <number>` and the default four solver
threads. A separate verification job proved the 200 primes with PARI/GP
and checked the returned factors against the original pairs. The timeout
was 120 seconds per input. Timing statistics are pooled across runners.

Input SHA-256 `851378b1c95e3ce2a50b205233d5adda1c6676394fc2f660fd4057dbf4c22d4f`

[Workflow run](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48502813687) ·
[Per-case CSV and audit summary](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48502813687/artifacts/16381332453)

### Paired FLINT 3.6 comparison on the same 100 inputs

Core IV was faster in all **99** pairs that both engines finished.
The median per-input speedup was **6.24×**, with a range of
3.49–9.67×.

| Measure | Frozen Core IV with msiqs | FLINT 3.6.0 |
| --- | ---: | ---: |
| Correct factorizations | 100/100 | 99/100 |
| Finished within 30 seconds | 100/100 | 0/100 |
| Fastest | 5.86 s | 33.60 s |
| Median | 12.51 s | 75.51 s |
| 95th percentile | 16.58 s | 109.17 s |
| Slowest completion | 19.61 s | 130.94 s |

The benchmark reused the original corpus and frozen Core IV executable
byte for byte. It ran both engines sequentially on the same Linux runner
for each input, alternated order, and gave each engine four threads. The
FLINT wrapper used the packaged `fmpz_factor` API, which includes primality
proofs. The verification job checked both outputs against the same proven
factors. FLINT reached the 180-second limit on one case. Timing statistics
use completed runs, and speedups use pairs with two correct results.
[FLINT API documentation](https://flintlib.org/doc/fmpz_factor/factor.html)

[Paired workflow run](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48504903774) ·
[All paired results and audit summary](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48504903774/artifacts/16385331640)

## Core IV vs FLINT 3.6

On three balanced 256-bit semiprimes, Core IV with the optional msiqs backend
was 4.51–6.88× faster than FLINT. FLINT was 3.69× faster on the 512-bit
semiprime with a 52-bit factor. Neither engine completed the balanced
512-bit case within the benchmark budget.
[GitHub Actions run](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48499867025)

| Input bits | Factor sizes (bits) | Case | Runner CPU | Core IV | FLINT 3.6 | Faster engine |
| ---: | :--- | ---: | :--- | ---: | ---: | :--- |
| 256 | 128 × 128 | 0 | Xeon 6975P-C | 12.07 s | 83.02 s | Core IV 6.88× |
| 256 | 128 × 128 | 1 | EPYC 7763 | 15.82 s | 71.39 s | Core IV 4.51× |
| 256 | 128 × 128 | 2 | EPYC 7763 | 14.79 s | 73.96 s | Core IV 5.00× |
| 512 | 52 × 460 | 0 | Xeon 6975P-C | 2.28 s | 0.62 s | FLINT 3.69× |
| 512 | 256 × 256 | 0 | Xeon 6975P-C | Unresolved after 5.53 s | Timed out at 90 s | No completed factorization |

Each pair used the same synthetic input and four threads on the same Linux
runner. Times measure process wall time. Core IV was built with
`CAFA_NATIVE=ON` and used native ECM on the 512-bit cases. FLINT used
Ubuntu's `libflint-dev` package, version `3.6.0-2`. The benchmark checked
that each completed result matched both generated factors.

With the Core IV build above and `libflint-dev` installed, compile the
FLINT driver and reproduce the first case.

```sh
c++ -O3 -std=c++20 benchmarks/flint_big_bench.cpp -o build-c4/flint-big -lflint -lgmp
python3 benchmarks/core4_flint.py build-c4/cafa-c4 build-c4/flint-big \
  --bits 256 --small 128 --case 0 --threads 4 --timeout 150
```

## Verify

```sh
python3 tests/verify.py build/cafa --quick
python3 tests/verify.py build/cafa
python3 tests/checkpoint.py build/cafa
python3 tests/large224.py build/cafa
```

Full verification uses archived synthetic inputs and a deterministic new native test batch. The 224-bit test is optional and may take substantially longer on another machine. `benchmarks/` contains historical measurements and the scripts for the verified Core IV and FLINT comparison runs.

## Publication and attribution

CAFA-U is distributed under the repository's [GNU General Public License v3](LICENSE). The project began with Chunk Mathematics and received AI assistance with mathematical derivations, implementation, benchmarks and documentation. Dana Jacobsen's msiqs retains its MIT license, included with the release packages. GMP is a system dependency.

For software citations, use the machine-readable [CITATION.cff](CITATION.cff) and identify the release or commit tested. Cite the corresponding benchmark evidence when reporting performance comparisons.
