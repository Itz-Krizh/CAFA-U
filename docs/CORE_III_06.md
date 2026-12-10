# Core III 0.6: experimental large-prime parity basis

Default cafa-c3-lp preserves the v0.5 double-large-prime graph. It disables
early filtered matrix probes by default (the reference run had five probes
and zero early hits); --filter-probe restores them.

Optional --triple-large-prime activates a unified sparse parity basis over
large primes for >=192-bit SIQS residuals with factor base bound >=32768.
It expands the cofactor limit up to span*B^3 (default span=2, clamped to
uint64), and tests residuals beyond the existing double-large-prime cap.
Accept only an exact split into three primes in (B,span*B]. A missed split
is discarded. The larger sieve tolerance may substantially increase
screening and splitting work. No speedup is assumed.

All partials in this mode (including one and two large primes) pass through
a sparse large-prime parity basis. An elimination multiplies both exact
relation payloads, cancels common primes by multiplying their square roots
into the extra factor, and XORs parity. Empty parity yields an ordinary
full relation. Cap pivot count, width, steps and payload size to bound
fill-in; discarded rows can reduce yield but cannot create false relations.
Final factor-base dependencies and square congruences remain verified.
Triple mode does not support checkpoints; normal DLP checkpoint behavior
is unchanged. No third-party implementation was added.

Flags: --triple-large-prime, --triple-span 2..16, --lp-width-cap 8..128,
--filter-probe. Existing v0.5 knobs remain available.
Tests compare sparse parity nullity against independent binary elimination
and check repeated-prime cancellation and exact three-prime classification.
Run paired default or experimental benchmarks:
  python3 benchmarks/core3_lp_compare.py --threads 8 --runs 3 --input 3
  python3 benchmarks/core3_lp_compare.py --threads 8 --runs 1 --input 3 --triple
A bounded end-to-end CI test exercises actual triple collection without requiring a complete factorization. The parity tests also independently verify the square-product invariant. Use --tune --config triple2 --config triple4 to compare only those alternatives.
Triple mode may take longer or fail within the position budget. Automatic
factor-base optimization and adaptive thresholds remain future work.
