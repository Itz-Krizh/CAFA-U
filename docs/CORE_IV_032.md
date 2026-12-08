# Core IV 0.3.2 — experimental vector sieve marking

The new opt-in marking kernels use AVX2 (16 unsigned 16-bit scores
per vector) or AVX-512F + AVX-512BW (32 scores). Runtime CPU/OS
capability checks select the requested ISA or the scalar fallback.
The portable build does not require global -march=native.

The existing wheel covers its chosen primes first. For the remaining
small primes up to --c4-simd-prime (default 19, maximum 31), generate
one periodic pattern of p vectors per prime/polynomial and apply it
with contiguous loads, unsigned saturated or wrapping vector adds
as appropriate, and stores. Equal roots are counted once. Scalar
tails preserve exact scores. Larger primes retain their existing
cache-blocked/bucket marking, and prime powers retain exact lifting.
Float-score mode retains the previous path. Polynomial-root updates
and candidate screening already use AVX2 in the existing implementation;
they are not new features of this change.

--c4-simd scalar is the default for clean A/B comparisons.
--c4-simd auto selects AVX-512BW if supported, otherwise AVX2,
otherwise scalar. Explicit unsupported AVX2 or AVX-512 requests fall
back to scalar without executing unsupported instructions.
Selection is an ISA capability decision, not a measured speed
decision: AVX-512 may be slower due to frequency or memory effects.
The cutoff is experimentally adjustable from 2 to 31; it is not a
factor-base bound. The telemetry simd_selected records the selected
ISA, not a proof that an individual input reached the integer sieve.

## Correctness and benchmarks

The existing ladder test executable now also compares both vector
marking implementations against scalar scores with randomized initial
values, both addition modes, equal/unequal roots, unaligned addresses,
boundary lengths and guard elements. Unsupported ISAs are skipped.
CI also compares bounded scalar/vector collection counters and
performs a matched 256-bit completion experiment.

Run a clean paired benchmark using the same factor-base bound,
sieve interval, thread count and input. Avoid enabling factor-base
tuning during this isolated comparison.

```sh
python3 benchmarks/core4_balanced.py --build build-lanczos \
 --bits 256 --seeds 3 --configs balanced simd-avx2 \
 --threads 4 --positions 100000000000 --bound 1500000 \
 --simd-prime 19 --timeout 240
```

Try cutoff 13, 19 and 31 in separate matched trials, and on supported
hardware compare simd-avx512. Compare completion counts first,
then wall time and sieve_worker_ns. Worker timings are cumulative,
not additive wall times. No measured speedup is claimed until results
are available. This initial experiment changes small-prime marking,
not all irregular sieve loops, and repeated contiguous memory passes
could be slower than existing scalar/cache-blocked marking.
