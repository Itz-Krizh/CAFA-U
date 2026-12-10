# Core III 0.4: periodic sieve and native Hensel lifts

New separate executable cafa-c3-periodic; v0.3 remains a control.
- Build the repeating score pattern of small-prime roots (default primes
  <=7, period at most 210), copy it into the sieve, and skip the equivalent
  individual first-power hits. Power lifting and exact division remain.
- For odd small primes, evaluate the polynomial modulo the largest required
  prime power using native 64-bit Horner arithmetic. Reuse the residues in
  Hensel lifts instead of constructing and dividing GMP polynomial values.
- Bound polynomial magnitudes exactly per job; for nonzero values when the
  conservative score bound fits uint16_t, use ordinary addition in place of
  saturation. The zero-polynomial-value case is rejected by exact screening.
- Skip log() for clearly accepted candidates using a safe upper bound from
  the floating-point exponent; borderline candidates use the old test.
- Default factor base, large-prime bounds, controller and Block Lanczos
  integration unchanged. No new speed claim until timed.

Each feature has an ablation: --no-wheel, --wheel-prime 11, --gmp-lift,
--saturating-add, --full-log. Existing C3.3 options are preserved.
Build with the same external library path as C3.3.
Run python3 benchmarks/core3_periodic_compare.py --threads 8 --runs 3
or target the known difficult 224-bit case with --input 3.
The benchmark alternates the two binaries, verifies expected factors and
records work counts. CI checks arithmetic and end-to-end factorization.
