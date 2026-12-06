# Core III 0.2 experimental

Separate executable cafa-c3-next. C3.1 and C2 remain available.
* Conservative rounded-up 16-bit logarithms (128 units/nat), saturating
  accumulation, scalar and AVX2 screening. More candidates can survive;
  exact division and square-congruence checks are unchanged.
  Integer scores are accumulated in cache-sized blocks, advancing small-prime
  roots between blocks and applying the corresponding bucket immediately.
  Use --unblocked-sieve for an ablation.
* Bounded larger collector batches (4 jobs per worker by default) reduce
  synchronization frequency. This is not yet a continuous producer-consumer pipeline.
* Explicit interval, bucket size and batch knobs for parameter experiments.
  The automatic factor-base policy is unchanged.
* Optional genuine Block Lanczos backend from Sebastian Wouters' BSD-3-Clause
  blanczos (https://github.com/SebWouters/blanczos), pinned upstream revision
  232a57090e07e95a436ae03f4e6536e30d6f727d. No FLINT factorization code.
  At >=192 bits, defer Gaussian elimination, filter singleton rows, compact
  rows, call the solver at F+65 relations, independently verify every returned
  dependency against the original matrix. Fall back to the original Gaussian
  solver on failure or exhausted collection. Small inputs retain Gaussian.
  Solver telemetry makes backend use visible. The optional backend is external,
  not a novel or native CAFA implementation of Montgomery's algorithm.

Build the independent integer-sieve version normally. For Lanczos, build the
upstream library separately from the pinned revision and configure
-DCAFA_BLANCZOS_LIBRARY=/absolute/path/to/libblanczos.so. Compare results with
python3 benchmarks/core3_next_compare.py --threads 8 --runs 3
and ablate using --gaussian, --float-sieve and --batch-multiplier 1.
The external solver is isolated in a sibling cafa-lanczos-worker process with
a 45-second per-call timeout, a thread limit matching the collector and a
binary protocol; process failures fall back to Gaussian. Keep the helper
next to cafa-c3-next. Upstream source is not copied into this repository.
No speed claim until measured. Different candidate thresholds, batch sizes
and matrix policy mean relation counts and stopping positions can change.
