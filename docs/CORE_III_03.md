# Core III 0.3: overlapped collection and filtered linear algebra

The new executable is cafa-c3-fast. cafa-c3-next remains the v0.2 control.
No FLINT code is used. The optional pinned blanczos backend is unchanged.

Changes:
- AVX2 modular updates of both root arrays for Gray-code transitions; scalar
  exact fallback. Existing initial CRT inverses and polynomial family choice
  remain unchanged. --no-fast-roots disables this path.
- Persistent bounded collector pool: one main producer/ordered consumer,
  workers-1 collection threads, queue cap workers*batch_multiplier. Results
  merge in original sequence. Collection overlaps preparation and merging.
  With one thread, checkpointing, or --no-pipeline the old batch path is used.
  Already queued work is drained after success; counts include discarded
  jobs, and all scheduled work is inside the position budget. In pipeline
  mode collect_wall_ns is MAIN THREAD WAIT time, not aggregate collection wall
  duration. Worker, preparation and merge times overlap; don't sum them.
- Fixed-point precision 256 instead of 128 units/nat. Rounded-up weights
  remain conservative subject to the original approximate logarithm screen.
  The 16-bit saturation level is about 256 nats, well above intended
  <=256-bit SIQS polynomial magnitudes. --score-scale 128 restores the old
  precision. --sieve-tighten N or --sieve-slack N adjusts tolerance by
  N/4 nats (0..8); tightening is an experimental yield tradeoff, not exact.
- --lp-multiplier and --single-lp-multiplier allow independent cofactor
  bounds. Existing defaults preserved (32,64). Interval, factor base and
  cache-block settings remain configurable. No fitted automatic policy.
- Track observed nonzero parity rows and try dependency recovery once
  relations exceed their count by 64, rather than waiting for the entire
  factor base. --no-early-lanczos restores the old target.
- Before Block Lanczos, eliminate singleton rows and contract degree-two
  rows by XORing the paired columns. Track original column groups, cap
  fill-in, check direct zero-column dependencies, and independently verify
  expanded dependencies against the original parity matrix. --no-structured-filter
  disables degree-two contractions. --lanczos-threads adjusts the external
  solver thread limit. Gaussian fallback is preserved. Queued collection may
  briefly overlap the external solver; total runnable threads can temporarily
  exceed the collector budget during that transition.

Tests cover exact root updates, persistent worker ordering and exhaustive
nullspace equivalence on small random matrices. Full benchmark uses exact
known factors. Timings are not measured until a run completes.
The tuner is an offline experimental sweep, not an automatic controller.
Compare on fresh inputs using --heldout; do not report tuned cases as independent validation.

Build as in CORE_III_02.md with CAFA_BLANCZOS_LIBRARY set.
Run:
  ./build/cafa-c3-fast --threads 8 --siqs-profile <integer>
  python3 benchmarks/core3_fast_compare.py --threads 8 --runs 3
Ablation example:
  python3 benchmarks/core3_fast_compare.py --runs 1 --fast-args --no-pipeline --score-scale 128
Screen parameter choices:
  python3 benchmarks/core3_fast_compare.py --threads 8 --runs 1 --tune
