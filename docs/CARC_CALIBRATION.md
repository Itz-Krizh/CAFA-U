# CARC offline calibration — Yield Intelligence, phase 1

The three recent experimental marking configurations did not improve the
developer's original 256-bit timing. Freeze the original scalar collector
as control and search mathematical parameters before further kernel changes.

## Calibration

Run from the repository root with the existing Lanczos-enabled build:

```sh
python3 benchmarks/carc_optimize.py --build build-lanczos --self-test
python3 benchmarks/carc_optimize.py --build build-lanczos --smoke --out carc-smoke
python3 benchmarks/carc_optimize.py --build build-lanczos --out carc-256 --threads 4
```

The default search tests twelve parameter configurations (including the
baseline) on one seeded 240-bit balanced semiprime. It advances up to
three completed nonbaseline configurations to two independent full-width
256-bit training inputs. Only the best training configuration advances
to three separate 256-bit holdout inputs, each matched to baseline.
The holdout gate requires every paired run to complete, a median
candidate/baseline wall-time ratio <=0.90, and no individual ratio >1.10.
No recommendation is accepted on a timeout or unresolved input.

This is a structured experimental design, not Bayesian optimization.
It can miss good candidates, particularly if rankings at 240 bits do
not transfer to 256 bits. Use --screen-bits 256 to avoid that assumption,
at higher experimental cost. Screening uses a single seed and is noisy.
The default stages can launch at most 26 engine processes. Per-run time
and position budgets are explicit. Runs are sequential, with deterministic
shuffling inside each matched seed block. No automatic thermal control,
repeat timing per seed or statistical significance claim. For a
confirmatory evaluation repeat with a different --seed and fresh output
directory; do not repeatedly tune on the holdout cases.

The design varies factor-base bound, sieve interval, large-prime
multiplier, polynomial target, screening bias, cofactor split effort,
wheel cutoff and polynomial family selection count. It includes a few
interactions. More than 23 requested configurations add seeded random
combinations; default 12 are intentionally bounded. Existing ECM,
runtime factor-base pilots, experimental marking SIMD and cache-first
mode are disabled so that the comparison measures SIQS parameter effects.
Lanczos and collector receive the same requested thread count.

## Outputs

- metadata.json: parameter design, hardware/OS information, executable
  SHA-256, worker SHA-256 (if present), settings and SymPy version.
- runs.jsonl: full engine telemetry, flags, exact input, wall time and
  outcome for each trial. Known prime factors are verified independently.
  The log is flushed after each trial. Timeouts are retained.
- recommendation.json: acceptance decision, candidate flags (when a
  candidate reaches holdout), paired ratios and reason.

If accepted, use the recommended flags in an explicit new run, then
repeat the holdout with another seed before incorporating them into a
runtime policy. No core defaults or controller dispatch are changed by
the script. Outputs are local; do not publish machine metadata without
review. No recommendation is automatically uploaded or applied.
A solver shared library is not fingerprinted, only the worker binary
when present. Do not compare runs across changed dependencies as if
they were matched. If interrupted, retain the partial log and choose
a new directory for a new run; automatic resumption is not implemented.

## Next research steps

Once measured parameter profiles exist, evaluate graph-aware forecasting
from actual cycle yield and a batched cofactor engine. Do not substitute
linear early-yield estimates for completed-run measurements. This
release adds the experimental infrastructure only; no new speedup,
new factorization algorithm or calibrated runtime policy is claimed.
