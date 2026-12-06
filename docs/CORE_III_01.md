# Core III 0.1: profiling and verification experiment

Based on Core II 0.5 (5c1824d0). Adds cafa-c3, preserving cafa and cafa-c2.
C3 uses a precomputed exact reciprocal for candidate remainder checks in the
small-prime candidate-driven division path. For x < 2^32 and p >= 2,
floor(x*floor(2^32/p)/2^32) differs from floor(x/p) by at most one.
A single conditional subtraction therefore recovers x % p exactly.
Empty candidate blocks skip division and classification. No new mathematical
parameter policy; factor base, polynomial sequence, thresholds and budgets
are unchanged.

Use --siqs-profile to emit per-input SIQS timing in JSON. Worker phase
nanoseconds are sums across completed jobs, not wall-clock durations; compare
them with one another, not directly with total runtime. Collection and merge
are wall times. Setup and polynomial preparation are serial. Collection wall
includes checkpoint I/O and scheduling; replayed jobs do not contribute worker
phase times. Counters are reset for each input, aggregate over SIQS attempts,
and include completed jobs in the final batch even when a factor is found
during its merge. Non-resumable engines are not instrumented.
Timing is optional; compare uninstrumented medians.

Build: cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
       cmake --build build -j2
       ctest --test-dir build --output-on-failure
       python3 tests/verify.py build/cafa-c3 --quick
       python3 tests/controller_test.py build/cafa-c3
       python3 benchmarks/core3_compare.py --runs 3

No benchmark claim until results are collected. This experiment does not
implement adaptive polynomial selection, multiplier pilots or a new matrix solver.
