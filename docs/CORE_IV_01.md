# Core IV 0.1
First experimental large-composite extraction engine, not an NFS implementation.
For auto-mode residuals above 256 bits, native parallel ECM uses three
successive bounds (10000/100000, 50000/500000, 250000/2500000).
Default 16 curves per tier is a limited campaign, not a probability
guarantee for any factor size. Each batch shares read-only tables; curve
arithmetic and counters are independent. Intermediate stage-one GCDs can
recover factors before both divisors reach infinity. Returned divisors
are checked exactly before existing recursive dispatch. Existing <=256
bit behavior stays on Core III. Triple-LP is off by default.
Experimental --c4-sieve requires explicit --factor-base and
--sieve-positions, and permits SIQS on 257..288-bit residuals after ECM.
No success or efficiency guarantee; the old solver is reused.
General balanced high-bit composites remain a distinct unsolved
engineering target; eventual NFS support is not part of this release.
Benchmark separates total input bit length from smallest factor size,
includes serial/parallel timings and records unresolved or timed-out
runs. No claims until measurements are available.
