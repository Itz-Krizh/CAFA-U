# Core IV 0.3.3 — cache-first hybrid sieve

An experimental alternative to the original scalar collector and the
0.3.2 full-array vector marking path. The developer's local single-input
256-bit runs took 114.199 s (original scalar), 122.735 s (AVX2),
and 141.568 s (AVX2 plus factor-base pilots). These are not a fresh
controlled benchmark series; thermal and scheduling variability are
uncontrolled. The AVX2 run produced identical relation/candidate counts
to the original.

## Architecture

- Tiny primes: retain exact periodic wheel initialization.
- Dense small primes (default cutoff 1024): use cursor-based direct
  marking in 4096-position (8 KiB score-array) inner tiles.
- Medium primes below the outer bucket threshold: use eight-way
  unrolled direct marking over the enclosing block (default 16384
  positions, 32 KiB of 16-bit scores). Small and medium cursors are
  kept in a compact per-prime struct and carried between blocks.
- Large primes: retain the existing bucket architecture but pack each
  hit into a 32-bit integer when the factor-base index fits in the
  remaining bits after encoding the block-local position. Otherwise
  retain the 8-byte hit representation. Reserve bucket capacity from
  a density estimate computed once per factor base.
- Reuse bucket entries during exact candidate division; order and
  mathematical contribution remain unchanged.

Prime-power marking, cofactor processing and matrix solving are
unchanged. No statistical omission of prime marks is introduced.
Existing AVX2 root updates and candidate screening remain available;
the experimental full-array SIMD marking is not used in this mode.
The existing wheel cutoff can independently be tested with
--wheel-prime 11. Multi-polynomial processing remains future work.

## Usage

```sh
./build-lanczos/cafa-c4 --c4-adaptive --c4-cache-sieve \
  --threads 4 --lanczos-threads 4 --rho-steps 0 --c4-ecm-ms 100 \
  --factor-base 1500000 --sieve-positions 100000000000 --siqs-profile \
  80314890618363855565317483514044766394983645595843565773082796106808395600237
```

The mode requires the integer cache-blocked path and scalar marking.
It cannot be combined with --c4-simd avx2, avx512 or auto. This does
not disable the previously implemented AVX2 root/screening routines.
It is opt-in until performance is demonstrated. The factor-base tuner
should remain disabled for the first comparison.

--c4-cache-inner sets the inner tile size in positions (power of two,
1024–32768); --c4-cache-small sets the small-prime cutoff (31–16384).
The existing --bucket-size controls the outer block size.
Actual L1 use includes other arrays and metadata; a tile size alone
does not guarantee cache residency.

## Validation

The C++ arithmetic test compares every score, including equal roots,
partial blocks, boundary lengths, unaligned buffers and both saturation
and plain-add modes. It also checks packed-hit encoding and overflow
fallback. The CI bounded-search test compares candidate counts, relations
and positions against the original scalar implementation. The completion
benchmark compares matched fixed-bound scalar and cache-first runs.

```sh
python3 benchmarks/core4_balanced.py --build build-lanczos \
  --bits 256 --seeds 3 --configs balanced cache-first --threads 4 \
  --positions 100000000000 --bound 1500000 --timeout 240
```

Keep both modes in the same build and compare completed results and
worker timing, not a single run across different build versions. Worker
times are cumulative. Test alternate inner tiles and cutoffs only after
establishing the default baseline. No speedup is claimed until measured.
