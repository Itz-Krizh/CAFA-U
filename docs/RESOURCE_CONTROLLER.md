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
