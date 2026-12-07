# CAFA-U 0.9.0-rc1

**Release candidate | December 5, 2026 | Linux x86-64**

CAFA Universal is an experimental hybrid integer factorisation engine. It combines the native CAFA V10 core and Chunk Mathematics determinant tests with GMP multiprecision arithmetic, Pollard–Brent rho, Pollard p−1, two-stage ECM and a self-initializing quadratic sieve (SIQS). The larger SIQS collector supports double large-prime recovery, parallel collection, checkpoint replay and hybrid sparse/dense GF(2) elimination.

This is a source release candidate for local evaluation, not a production certification or a published open-source release. See `docs/RELEASE_VALIDATION.md` for results and release blockers.

## Performance highlights

> **Four cores. From microsecond-scale native arithmetic to high-bit integer factorization.**

| Core | Demonstrated workload | Recorded runtime |
|---|---|---:|
| [I — V10 native](docs/RELEASE_VALIDATION.md) | Universal-64, 14,374 inputs | **143.511 ms** internal batch (9.98 µs/input mean) |
| [II — medium-size SIQS](https://github.com/Itz-Krizh/CAFA-U/tree/rc2/core-ii-speed) | Balanced 160-bit semiprimes | **0.209–0.262 s** |
| [III — sparse SIQS](https://github.com/Itz-Krizh/CAFA-U/tree/rc3/large-prime-yield) | Three balanced 224-bit cases, v0.6 | **13.289–16.422 s** per-case median wall time |
| [IV — high-bit SIQS](https://github.com/Itz-Krizh/CAFA-U/tree/rc4/ecm-v02) | Balanced 256-bit semiprime (128 + 128) | **114.199 s** |
| [IV — parallel ECM extraction](https://github.com/Itz-Krizh/CAFA-U/tree/rc4/ecm-v02) | 1024-bit uneven semiprime (60 + 964) | **14.106 s** |

The 256-bit result is a developer-reported local run; the Core III and IV extraction figures are from GitHub Actions. Core I/II figures are archived internal measurements. Different workloads and machines are not directly comparable. The 1024-bit case is not balanced factorization.

[**Full performance ledger, raw timings and sources →**](docs/PERFORMANCE.md)

Latest experimental development: [Core IV / CARC](https://github.com/Itz-Krizh/CAFA-U/tree/rc4/ecm-v02), with measured-cost ECM scheduling and opt-in factor-base tuning. New tuning speedups are not established yet. This performance overview includes newer development branches, not just the historical RC1 executable described below.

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

Windows users can try an Ubuntu WSL2 environment. Native Windows and WSL2 builds have not been validated in this release. Build from source rather than assuming a binary from another distribution is compatible. The default build is portable across supported x86-64 CPUs; optional `-DCAFA_NATIVE=ON` targets the compiling CPU. Only the portable build was validated here. `cafa-research` retains the unstable laboratory interface; do not use it as a public API.

## Usage

```sh
./build/cafa 91 8051 1000000016000000063
printf '91\n8051\n' | ./build/cafa
./build/cafa --profile balanced 8051
./build/cafa --help
```

Each input produces one JSON Lines record. Integer values are strings to preserve arbitrary precision. Factors are repeated according to multiplicity. The product is checked exactly by the engine. The CLI accepts decimal integers >=2 with a maximum size of 4096 bits (and 1234 input characters); accepting an integer does not promise it can be completely factored. Full SIQS search is limited to residual composites of at most 256 bits in this candidate. Large primality labels are probable unless GMP reports definite primality. No large-prime certificates are emitted.

| Profile | Purpose | Default rho steps | Default sieve positions | Factor base bound | Collector workers |
|---|---|---:|---:|---:|---:|
| standard | General evaluation; original scheduler | 100,000 | 469,762,048 | 250,000 | 1 |
| balanced | Experimental medium-size adaptive SIQS path; original fallback | 100,000 | 469,762,048 | 250,000 | 1 |
| extended | Experimental larger balanced composites; SIQS-oriented; ECM disabled | 100,000 | 4,500,000,000 | 1,000,000 | 4 |

Native inputs use the same V10 core in every profile. `--threads 1..16` controls large SIQS collection (>160-bit residuals); it is not a promise of proportional speedup. `--rho-steps`, `--sieve-positions`, `--factor-base` override their respective defaults. The rho step setting applies to the multiprecision rho search, not the native core. Sieve budgets are per search (smaller non-resumable searches are capped at 2 billion positions); fallback or recursively split residuals may perform more work. Neither these settings nor the profiles impose a strict elapsed-time or memory limit. Use a process-level timeout and resource limits for unattended jobs. A value of zero for sieve positions disables SIQS. Explicit CLI settings replace the historical CAFA_* environment switches for the public CLI. Experimental compiler and cofactor paths are not selected by default.

For a large SIQS search, `--checkpoint DIR` enables a local journal. Resume with the same input, polynomial settings and factor-base bound, increasing `--sieve-positions` if necessary. Checkpoint directories can be large; use a trusted local directory, not untrusted downloaded journal files. This is a relation journal, not a snapshot of every engine, and is not guaranteed safe against power loss. See the checkpoint test for a bounded reproduction.

## Output contract (candidate)

```json
{"n":"91","status":"complete_proven","factors":[{"value":"7","status":"prime"},{"value":"13","status":"prime"}],"elapsed_us":12.459,"rho_steps":0,"multiprecision_chunk_minors":0,"multiprecision_chunk_hits":0,"sieve_positions":0,"relations":0}
```

The elapsed time above is illustrative. Statuses are `complete_proven`, `complete_probable`, and `unresolved`. Component statuses are `prime`, `probable_prime`, and `unresolved_composite`. `complete_probable` means that no unresolved composite was returned, but at least one factor is probable rather than definitely prime. The JSON counter names refer to multiprecision chunk statistics; they do not count all native V10 chunk operations. Diagnostics go to stderr. Exit status 0 means a valid result record was emitted for each input, even if unresolved; `--require-complete` requests status 3 for unresolved results. Code 1 denotes an engine error and 2 invalid input/options. A batch may contain valid records before an input or engine error stops processing. A public C/C++ library ABI is not yet provided.

## Verify

```sh
python3 tests/verify.py build/cafa --quick
python3 tests/verify.py build/cafa
python3 tests/checkpoint.py build/cafa
python3 tests/large224.py build/cafa
```

Full verification uses archived synthetic inputs and a deterministic new native test batch. The 224-bit test is optional and may take substantially longer on another machine. `benchmarks/` includes the actual release-candidate measurements. Optional historical FLINT/PARI adapters are included for further work, but they were not compiled or executed here. They are not evidence of current performance parity.

## Publication and attribution

The original Chunk Mathematics project and research direction were supplied by the user. ChatGPT substantially assisted in mathematical derivations, C++ implementation, experimental analysis and writing. Confirm authorship, attribution, licence and third-party dependency obligations before public distribution. This is a published experimental source repository; no licence grant is asserted by this package. GMP remains subject to its own licence; it is a system dependency, not bundled here.
