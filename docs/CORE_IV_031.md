# Core IV 0.3.1 — adaptive factor-base tuning

Opt in with `--c4-tune-base`, which enables CARC adaptive mode.
The explicit `--factor-base` is the reference and maximum bound.
For balanced-route residuals (240–320 bits), test this reference,
75% of it and 50% of it (minimum 1000, duplicates skipped).
The tuner requires the compiled Block Lanczos path and must not be
used with Gaussian-only matrix-cost assumptions; otherwise it retains
the fixed reference bound without pilots.

Each pilot receives at most `--c4-pilot-positions` (default 500 million)
and one-thirtieth of the remaining shared sieve budget. Below
1,048,576 positions skip the pilot. In total the three trials consume
at most 10% of the initial residual position allowance. Actual pilot
positions are deducted before the final search. Pilots collect and merge
relations but do not run full matrix solving or Gaussian fallback;
a verified divisor found during collection still ends the search.

For an informative pilot with at least 100 full/merged relations,
rank the configurations by the heuristic

    estimated collection time = pilot wall time * (factor-base rows + 64) / relations
    estimated matrix time = 7.6 seconds * (factor-base rows / 57163)^2
    total estimate = estimated collection time + estimated matrix time

The matrix prior is from one measured 256-bit run; the exponent is a
heuristic, not a fitted complexity law. Retain the reference unless
an alternative predicts at least 15% improvement. If the reference
pilot is uninformative, stop tuning and retain it. Full relations
are a proxy for useful progress, not independent matrix rank.
Large-prime graph warm-up makes short pilots noisy.

Current pilots are separate collector runs, not reusable checkpoints.
Their relations are discarded unless a factor was found; the selected
configuration starts collection afresh. The full runtime includes this
overhead and the final matrix solve. The selected bound is not a
guaranteed optimum and no speedup is claimed without completion data.
There is no persistent tuning cache yet.

JSON telemetry: c4_base_pilot attempts show the candidate bound, actual
factor-base rows, elapsed time, positions, relations and estimated_total_us
(0 means insufficient evidence). core4 reports tune_trials,
tune_spent_positions, tune_selected_bound and tune_pilot_positions.
The final c4_balanced_siqs attempt records the chosen bound and remaining
position budget.

## Reproduce

```sh
python3 benchmarks/core4_balanced.py --build build-lanczos \
  --bits 256 --seeds 3 --configs balanced tuned-base --threads 4 \
  --bound 1500000 --positions 100000000000 --pilot-positions 500000000 \
  --timeout 240
```

The comparison uses matched synthetic semiprimes with no ECM probe,
rotated execution order, and verifies both factors and their product.
It checks pilot accounting and the original shared position cap.
Compare completion rate before completed-only median runtime. Use
`--require-all` when treating a benchmark as an acceptance gate.
CI includes a small-budget accounting smoke and a single-input
completion comparison. Other cores and fixed-bound modes retain their
previous defaults.
