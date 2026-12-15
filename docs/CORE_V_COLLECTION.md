# Core V collection experiments

15 December 2026 · Intel Core Ultra 7 256V · synthetic 320-bit [development composite](../benchmarks/core5_sub100_development.txt)

**Keep 414.120 s as the verified laptop record.** The [matched WSL2/Docker run](CORE_V_MATCHED.md) used Dana Jacobsen's msiqs with two large primes (2LP). The native Windows record remains 479.833 s. Neither experiment below produced a complete factorization. The 300, 200, 150 and 100 second milestones remain open. No changes to Core IV, production dispatch, checkpoint handling, the reference binaries or the holdout were required.

## What needs to change

The [laptop log](../benchmarks/core5_laptop_phases.json) shows 408.8 s in collection out of 414.120 s from launch through verification. At fixed cost outside collection, less than 94.68 s remains for collecting. The existing workload would need over 4.3177 times its measured collection speed. At the recorded CPU expenditure, even eight continuously occupied cores would take 408.367 s before outer overhead.

Why count combinations? A partial relation can contain one or two primes above the factor base. To make a square, their exponents must be even. Think of each partial as an edge between two primes. Use one extra vertex for a missing prime. An edge joining two previously separate components imposes a new constraint. An edge within a component closes a cycle and gives a combination that cancels the large primes. A fully smooth relation already has this property. Thus 885,476 originals minus 822,799 independent constraints left **62,677 combinations**. Further linear algebra over the smaller primes was still necessary.

## Experiment 1 · Share work across 16 polynomials

**Hypothesis.** The roots of a sieve prime move together as the polynomial changes. Computing their positions for 16 related polynomials at once could reduce repeated reads and updates enough to offset the cost of storing the hits.

**Implementation.** The [isolated patch](../experiments/core5-window/window.py) uses the four low Gray-code bits to enumerate 16 choices. Dana Jacobsen's upstream msiqs already has this anchor method for a different three-large-prime path. Ordinary 2LP needs the identity of the prime again when checking candidates. CAFA-U groups consecutive factor-base indices with the same weight, stores the position in 19 bits and an offset within a group in 13 bits, then recovers the prime index during the second pass. The experiment replaces the window path in a separate build and disables journaling in that executable.

For an interval of length L and prime p at least 2L, each root has at most one hit. Choose the forward gap between roots to be at most p/2. If the second root wraps around modulo p, the first root was at least p/2 and lies outside the interval. That makes it safe to emit the wrapped hit alone. The implementation covered 39,714 of the 62,334 factor-base entries in six runs. The order of growth stays linear in primes per polynomial for this suffix. Extra storage is proportional to the hits across 16 states per worker. The risk on a laptop is more memory traffic than the saved arithmetic is worth.

**Checks and decision rule.** The [C differential test](../experiments/core5-window/test_window.c) compared 800,000 states with direct modular arithmetic, including wraparound and packing limits. The [build](https://github.com/Itz-Krizh/CAFA-U/actions/runs/49566656547) passed and both builds gave 4,594 originals and 72 LP-free combinations after 32,768 polynomials. The initial build job had failed at an unavailable MSYS2 comparison utility after both runs. The corrected workflow uses a shell comparison.

The [laptop screen](../benchmarks/core5_window_screen.py) used fresh processes, the composite alone, eight workers, HighQoS and the same 131,072-polynomial cap. Run order was reversed for the second pair. Advancing required matching counters, AC power without battery saver, and at least 10% lower wall **and** CPU time in both pairs. These short native trials have different timing boundaries from the WSL2 record.

| Native Windows trial | Elapsed s | Process CPU s | Peak working set MiB | LP-free |
|---|---:|---:|---:|---:|
| Control 1 | 6.530 | 42.734 | 48.91 | 285 |
| Window 1 | 7.223 | 50.016 | 74.01 | 285 |
| Window 2 | 7.097 | 49.203 | 73.00 | 285 |
| Control 2 | 6.124 | 42.141 | 48.64 | 285 |

All [four prefixes](../benchmarks/core5_window_laptop.json) had 7,778,101 candidates, 279 smooth, 5,404 one-LP and 12,300 two-LP relations. Rank was 17,698. The regression check compared counts. Individual relation contents could still differ. The 12 power samples were online without saver. Across the two within-pair ratios the variant took **13.25% more elapsed time and 16.90% more CPU time**. Peak working set grew by about 25 MiB. No cache counters were collected, so the cause of the loss remains open. **Reject this version.** No full run was warranted.

## Experiment 2 · Decide which polynomial families to finish

**Hypothesis.** A family shares a coefficient A across 2,048 polynomials. If the first 256 produce unusually many smooth relations or small large-prime endpoints, the rest may be worth prioritizing. This changes which polynomials get sieved.

**Implementation.** The [instrumentation](../experiments/core5-pilot/trace.py) records the pilot boundary and the two large-prime labels per relation on the coordinator. The [replay](../experiments/core5-pilot/replay.py) recomputes the cycle count by joining connected components. Each pilot edge with endpoints a,b gets a score proportional to

\[
\frac{B}{\max(a,B)}\frac{B}{\max(b,B)},\qquad B=1{,}646{,}641.
\]

Here B is the largest factor-base prime and a missing endpoint is 1. Small primes tend to recur more often. The weighting is a heuristic. The code orders families by a hash of pilot data to avoid choosing them by worker finish time. The selector sees only pilot scores. For each group of 16, it keeps all 16 pilots and finishes the top eight families. The cost is 16 × 256 + 8 × 1,792 = 18,432 polynomials, equal to nine full families. Compare with nine ordinary families and 99 seeded random eight-family choices after the same pilots. Equal polynomial counts do not imply equal CPU time. Live scheduling and additional family setup would carry extra cost.

**Interrupted run.** The [prefix-only build](https://github.com/Itz-Krizh/CAFA-U/actions/runs/49567307055) passed. The laptop run was capped at 512 families. Automatic execution review stopped it before the final record. There is no accepted elapsed time, final power series or completed 512-family trial. The local log reproduced both exact progress checkpoints.

| Collection display | Families | Originals | Computed rank | LP-free, both engine and replay |
|---|---:|---:|---:|---:|
| 15 s | 160 | 44,924 | 44,186 | 738 |
| 30 s | 314 | 87,829 | 86,284 | 1,545 |

Use only the first 288 complete families, the largest multiple of 32 below the second audited checkpoint. Split the ordered sample into two halves of 144, each with nine groups of 16. The halves come from one development composite. The reduced sample makes these results exploratory. The [anonymized graph](../benchmarks/core5_pilot_graph.json) preserves the totals of 80,657 originals and 1,407 combinations across both halves. Each family contains pilot and remainder entries of the form [count, integer score, loops, relabeled edges]. Removing leaf edges cannot destroy a cycle in any subset. This lets the replay retain all cycle counts without storing the original relations. The extraction checked the compact graph against the full graph before export.

**Results.** A live test required at least 15% more combinations than the stronger of ordinary collection and the random median, and more than the random 95th percentile in each half. Each policy used 165,888 polynomials per half.

| Sample | Pilot vs remainder correlation | Ordinary | Random median | Random 95th percentile | Selected | Optimistic upper bound |
|---|---:|---:|---:|---:|---:|---:|
| First half | −0.061 | 363 | 380 | 397 | 387 | 503 |
| Second half | +0.067 | 366 | 371 | 394 | 390 | 505 |

The [selected counts](../benchmarks/core5_pilot_laptop.json) exceeded the stronger baseline by 1.84% and 5.12%. Random selection matched or exceeded them in 33 and 8 of 99 replays. The correlations compare the weighted scores in the pilot and remainder. **Do not advance this rule.**

**Why the upper bound holds.** Give each remaining family segment credit for all extra cycles it creates when every other segment is already present. Adding edges can only connect more vertices, so the segment cannot create more cycles when it is added earlier. Sum the eight largest such credits per group and add the cycles already present among the pilots. This deliberately allows double counting. Even these optimistic limits are under 1.39 times ordinary yield in both samples. This bounds only this eight-of-sixteen decision on these data. It says nothing definitive about later graph density, other selection rules, wall time or the feasibility of sub-100.

## Next research decision

The first 209,600 originals in the **completed** reference produced 4,290 combinations by 91 s, or 2.05 per 100 originals. From 318 s to the end of collection, the next 198,839 originals added 29,857 combinations, or 15.02 per 100. The graph changed substantially as more primes repeated. Early prefixes can reject slower exact-work implementations. They are weak evidence for ranking policies that change which relations arrive.

The next useful question is whether the large-prime endpoints already present in a **mature** graph predict the value of a fresh batch better than the pilot score. First test this offline on a fresh development trace with pilot boundaries covering early and late collection. Compare incremental cycle counts at matched work and measure the cost of making the decision. Never supply the trace to a timed factorization. Only a clean run through matrix reduction, solving, exact multiplication and independent primality checks can change a record. There is no evidence here that either rejected experiment can deliver the required acceleration.

## Reproduction

Both [window](../.github/workflows/core5-window.yml) and [pilot](../.github/workflows/core5-pilot.yml) builds pin [Dana Jacobsen's MIT-licensed msiqs](https://github.com/danaj/msiqs/tree/4e0abea785a48b3ab248db438a3eeb2b3dc30dc3), apply the existing instrumentation and include attribution and runtime licensing. The window job used MSYS2 UCRT64 GCC 16.2.0 and GMP 6.3.0-2. CAFA-U contributes the experimental patches, tests, measurement harness, scoring rule, replay and bound. Standard SIQS, Gray-code root translation, union-find and the linear algebra algorithms are established work.

Offline review from the repository root uses Python 3.11 or later. The saved replay used Python 3.14.7. No new factorization is needed.

```sh
python -m unittest discover -s benchmarks -p "test_core5*.py"
python benchmarks/core5_review_pair.py benchmarks/core5_pair_laptop.json
python benchmarks/core5_lucas.py benchmarks/core5_sub100_development.txt benchmarks/core5_dev_lucas.json
python experiments/core5-pilot/replay.py benchmarks/core5_pilot_graph.json
```

To check the original operator transcript, pass the concatenated GNFS stderr and SIQS stdout to `python benchmarks/core5_laptop_trace.py core5-phases.txt`. To repeat the native window screen with the extracted Windows artifact in `bin-window`, use `python benchmarks/core5_window_screen.py bin-window new-screen`. Add `--review` to recheck existing directories without launching the programs. The pilot script accepts a completed trace directly or an interrupted one with `--interrupted` when an exact checkpoint covers 288 families. The anonymized export is sufficient to reproduce the policy comparisons without the raw trace.

| Build | SHA-256 |
|---|---|
| Window archive | `ecf2b1970ddff51cc7baf4ffffbdb4ac429f43ae805a5dddceb1828991269bb4` |
| Pilot archive | `8375434c2d7e3d768c6d69b4e95a8db70662e5aabc5065ebe22e98cb0a060a28` |
| Pilot executable | `877c7a3557ad337de49a76e753f156d26d3789d77cf41561790ba1948057b2e2` |
