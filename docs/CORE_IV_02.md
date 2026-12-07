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
