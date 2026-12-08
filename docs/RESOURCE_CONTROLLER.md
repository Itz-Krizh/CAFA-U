# CAFA-U resource controller — first experimental increment

`--c4-smart` enables the balanced SIQS route and shares the caller's
sieve-position budget and a total ECM curve budget across the entire
input, including recursively discovered residuals. It requires auto
profile and explicit positive sieve-position and factor-base settings.
`--c4-total-curves N` sets the total started ECM curves (default 64;
zero disables controller ECM). Skipped curves do not consume budget;
cancelled curves count as started. Rho already has cumulative accounting.
The JSON reports remaining curve and sieve budgets.

This is a work-unit ledger, not a wall-time or memory limiter.
Native-core and preprocessing operations are not covered by these
two budgets. The flag is opt-in and retains existing algorithm
selection heuristics. It does not yet learn allocation probabilities,
choose memory/thread limits, or implement GNFS.

A regression test squares a seeded balanced composite so recursive
residuals must share one ECM curve and one sieve block.

Future work:
1. Fit conditional ECM hit/cost estimates from independent calibration
   inputs. Factor sizes in that corpus are training labels, never
   available as features during real factorization.
2. Estimate SIQS remaining time using relation yield, filtered matrix
   size and observed collection rate. Preserve accumulated relations;
   do not repeatedly restart the same search.
3. Rank available actions by estimated marginal probability of useful
   progress per second, with explicit uncertainty and fallback budgets.
4. Bound peak memory and thread use across collection, ECM and linear
   algebra; benchmark each stage separately and verify every divisor.
5. Add GNFS as an independently measured action when implemented.

The policy must be evaluated against fixed schedules on matched
synthetic inputs, including timeout and incomplete outcomes, rather
than treating guessed probabilities or acceptance of a larger input
as a performance result.

## Adaptive resource allocation experiment

`--c4-adaptive` enables the shared ledger and adds a soft cumulative ECM
wall-time allowance, `--c4-ecm-ms N` (default 2000 ms). For each high-bit
residual and tier, the scheduler launches a pilot of at most one worker
wave. It measures the observed time per wave including campaign overhead,
uses a conservative nondecreasing estimate, and allocates subsequent
batches only when the predicted cost fits the remaining allowance.
Each batch is limited to four waves. Requested threads and total curve
budgets are respected. The curve sequence offset advances after each
batch, so separate waves never repeat the same sequence for that residual.
Unused curve budget remains available for later residuals.

An allowance of zero skips ECM controller searches but not SIQS.
An in-flight campaign may exceed its estimated cost or the time allowance;
the allowance is soft, not an interruption deadline. The legacy low-bit
ECM path checks the allowance between attempts only. Each new tier
requires a new pilot estimate; actual performance depends on the input
and host. There is no calibrated factor-discovery probability model yet.
SIQS is not restarted or concurrently interrupted by this scheduler.

Telemetry includes ECM time spent and remaining, launched batches,
deferred curves, worker count, curve offset and estimated wave time.
These counters do not measure the whole process's CPU time or memory.

```sh
python3 benchmarks/core4_balanced.py --bits 256 288 320 \
  --configs fixed-probe adaptive --probe 16 --ecm-ms 100 \
  --seeds 3 --threads 4 --positions 100000000000 --bound 1500000 --timeout 180
```

The paired benchmark uses identical inputs and maximum curve budgets.
It reports both completion and wall time. CI runs a small-budget
comparison to exercise the path; performance or superiority claims
require a larger completion corpus.
