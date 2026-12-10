# Core III 0.5: mathematical yield
Separate cafa-c3-math executable. v0.4 stays available as control.

For >=192-bit SIQS residuals:
- Choose the best of eight eligible distinct polynomial A families using
  the integrated log-magnitude proxy, rather than accepting the first.
  For a=A*M/sqrt(N'), mean log |a*t^2-1/a| over t in [0,1] is
  log(a)+(1+1/a)log(1+1/a)+(1-1/a)log|1-1/a|-2.
  The continuous minimum is near a=1.5434. Actual smoothness depends on
  integer residues, multiplier and prime distribution; this is a heuristic.
  --family-trials 1 restores random selection.
- Count higher powers of 2 in the sieve; --no-two-powers disables this.
  Ordinary bounded integer addition remains permitted because every mark
  corresponds to a divisor of the nonzero exact polynomial value.
- Probe filtered matrix at 512-relation intervals from 85% of the factor
  base, without triggering Gaussian fallback on failed probes. This can
  stop before the conservative active-row target. --no-filter-probe disables.
- Exploit the residual invariant: exact division removed every small prime.
  A divisor of the residual in (B,B^2] is necessarily prime. For default
  large-prime bounds this avoids redundant deterministic tests on split
  factors. All congruences and final factors still verified exactly.
  --strict-cofactors restores the previous classifier.
- --dlp-effort changes bounded rho splitting effort (default 256).
- --pilot-bound sets the first 208..224-bit automatic controller bound
  while retaining the original reserve and fallback. --adaptive-pilot
  enables the existing yield monitor's early-stop decision for other
  pilot bounds. This is NOT an automatically selected factor-base size.
- Telemetry reports candidate counts, DLP edges, splits, cycles, family
  scores and early matrix probes. Triple-large-prime relations not implemented.

Build using the pinned blanczos library as for v0.4. Compare using
  python3 benchmarks/core3_math_compare.py --threads 8 --runs 3 --input 3
and screen parameter choices with --tune. Run held-out inputs before claiming
consistent improvement. These experiments may increase work or regress
performance; no numerical speed claim until measured.
