# Core IV 0.2: ECM scheduling experiment

This increment builds on Core IV 0.1, retaining the original 16-curve
per-tier default and the 288-bit opt-in SIQS ceiling. No GNFS backend
is present. The high-bit path remains experimental.

- Dynamic OpenMP work assignment replaces thread-sized batches.
- An exact, nontrivial divisor signals an atomic stop; stage one checks
  between batches of 64 prime powers and stage two between giant steps.
- Per-curve sigma generation is deterministic; parallel winning divisors
  and counters may vary with thread scheduling.
- All returned divisors still undergo exact verification before recursive
  dispatch. No-factor outcomes remain unresolved.
- JSON distinguishes started, completed, cancelled and skipped curves.
  Started = completed + cancelled; started + skipped = total planned
  campaign curves. Curve operations include partial cancelled work.
- `--c4-deep` enables an exploratory 64/128/256 curve schedule at the
  existing bounds. These are experimental budgets, not calibrated
  probabilities. `--c4-curves N` overrides all tier counts regardless
  of argument order. `--c4-stages N` limits the number of tiers.
  Default search remains shallow to protect balanced-case latency.

## Validation

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --target cafa-c4 cafa-c3-lp -j4
ctest --test-dir build -R c4-smoke --output-on-failure
python3 tests/core4_ecm.py build/cafa-c4
python3 tests/verify.py build/cafa-c4 --quick
python3 benchmarks/core4_extraction.py --threads 4 --runs 3 --balanced --timeout 120
```

Benchmark results must distinguish factor size and input size.
Compare identical seeded inputs, same host and threads; report timeout
and unresolved runs rather than hiding them. Next steps: GMP-ECM
reference calibration, arithmetic profiling, independently seeded
balanced SIQS corpus, then a minimal complete GNFS pipeline. Do not
interpret larger accepted inputs or additional curves as evidence of
balanced high-bit factoring capability.

## Stage-two arithmetic experiment

`--c4-stage2-reuse` selects a mode-zero stage-two loop that retains
128 GMP difference buffers across GCD batches and performs multiplication,
subtraction and modular reduction directly on existing GMP objects.
The legacy arithmetic path remains the default. The mathematical
difference and product residues are unchanged; tests compare serial
factor results, point operations and stage-two pair counts.

```sh
python3 benchmarks/core4_stage2.py --bits 320 512 768 1024 --seeds 3 --curves 4 --threads 1
```

The benchmark alternates execution order, uses distinct deterministic
balanced synthetic moduli, checks reconstruction and reports paired
campaign timings only for matched work. Its throughput metric includes
stage one and setup time; it is not a pure stage-two throughput measure.
An unresolved modulus is a legitimate result for this bounded workload,
not evidence of balanced factorization. No speedup is claimed before
measurements.

The initial CI build and smoke test passed, but a Mersenne-prime
regression fixture was split by Pollard p-1 before reaching ECM.
The replacement fixtures explicitly verify that the base-2 p-1
preprocessing exponent does not split them.

## Stage-one arithmetic and calibration

The previous stage-two CI run passed all checks. Paired campaign
median speedups were 1.036x (320 bits) and 1.026x (512 bits), each
based on three matched inputs. These are small samples, not a
universal performance claim.

`--c4-stage1-reuse` now selects an independent per-curve GMP
workspace for the Montgomery ladder. Point coordinates and scratch
limbs are reused across prime-power multiplications. The original
ladder remains the default. The new C++ regression test compares
exact coordinates and operation counts on 800 consecutive ladder
operations across five input widths, including 1024 bits. Python
regressions also compare factorization and telemetry with both
optimizations individually and together.

```sh
cmake --build build --target cafa-c4 core4-ladder-test -j4
ctest --test-dir build -R 'c4-(smoke|ladder-equivalence)' --output-on-failure
python3 tests/core4_ecm.py build/cafa-c4
python3 benchmarks/core4_stage2.py --experiment stage1 --bits 320 512 --seeds 3 --curves 4 --threads 1
python3 benchmarks/core4_stage2.py --experiment both --bits 320 512 --seeds 3 --curves 4 --threads 1
python3 benchmarks/core4_calibrate.py --bits 320 --factor-bits 40 48 56 64 --seeds 10 --threads 4 --curves 16 --reuse
```

The calibration harness reports conditional tier hit frequencies,
Wilson intervals and median campaign times by hidden factor size.
It explicitly reports preprocessing bypasses and process timeouts;
timeouts exclude the whole input from observed tier samples and may
introduce selection bias. The controller does not yet consume this
data. A larger independent corpus and reference GMP-ECM comparison
remain necessary before selecting a new default schedule.
