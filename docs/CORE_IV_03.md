# Core IV 0.3 — balanced SIQS experiment

Goal: complete independent balanced 256–320-bit semiprimes with measured
wall-clock performance. This commit provides an experimental path, not a
claim that balanced 320-bit completion has been demonstrated.

## Dispatch and tuning

- `--c4-balanced` routes residuals of 240–320 bits through a bounded
  optional ECM probe and then the existing resumable SIQS collector.
- Explicit positive `--sieve-positions` and `--factor-base` are required.
  The mode uses the auto controller, and is incompatible with the old
  `--c4-sieve` option.
- `--c4-probe 0..64` selects the first-tier ECM curve budget (default 4).
  Zero bypasses the ECM probe for deliberately balanced test workloads.
- `--c4-poly-prime 2000..65536` changes the target size of primes in
  SIQS polynomial families, balancing root setup amortization and
  polynomial selection. Default 8000 preserves the existing heuristic.
- `--sieve-half` can change the sieve interval. Existing Core II/III
  defaults and ordinary Core IV extraction behavior are unchanged.
- The SIQS yield monitor records progress but does not stop collection
  on a speculative extrapolation.

## Reproduce

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --target cafa-c4 -j4
python3 benchmarks/core4_balanced.py --bits 256 272 288 320 \
  --seeds 3 --threads 4 --bound 1500000 --positions 100000000000 \
  --timeout 180 --configs balanced larger-family wider-sieve
```

For a strict acceptance gate add `--require-all`. The benchmark verifies
both factors and their product, checks the selected dispatch was actually
used, rotates configuration order by seed, and reports unresolved
inputs and timeouts separately. A completed-only median is not an
unconditional speed measurement. Compare completion rates first.

CI deliberately runs a small-budget dispatch smoke test and a bounded
completion experiment, not the full acceptance corpus. The new
high-bit route is a reuse of existing SIQS machinery, not a new GNFS
implementation. No runtime or balanced completion claims are made until
the measurements are available. A remaining limitation is that a
factorization run may exhaust its position, factor-base, time or
memory budget without finding a factor.
