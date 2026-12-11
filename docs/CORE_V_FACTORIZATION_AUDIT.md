# Core V balanced 320-bit factorization audit

The test modulus is the fixed synthetic balanced 320-bit case from
`benchmarks/core5_siqs_sprint.py`. Both reference factors have 160 bits.
The best previously verified stock CADO-NFS finish for this case was 454.02 s
on a four-thread GitHub-hosted AMD EPYC 9V45 runner. The 240 s and 100 s
milestones have yet to be verified on the laptop. There is no completed
balanced 512-bit run. Its earlier checkpoint resumed polynomial selection.

## What changed

- The three-large-prime experiment excludes quadratic nonresidues from its
  batch prime product. A prime above the factor-base bound that divides an
  SIQS norm divides the associated squared difference, since the polynomial
  coefficient and step have prime factors below that bound. Its Legendre
  symbol must be zero or one. This preserves the batch GCD for genuine norms.
- A deterministic Miller–Rabin pass skips expensive batch GCD and p−1 work
  for residuals that are prime and above the batch-prime ceiling. The test
  uses a published limit for its witnesses and leaves larger values on the
  existing path. The whole relation still has to pass its exact certificate.
  [Sorenson and Webster](https://arxiv.org/abs/1509.00864)
- The wide single-large-prime experiment increases the factor base and accepts
  a prime residual below the square of the bound. It has no composite
  cofactor splitting. The host verifies every accepted residual with
  deterministic primality testing and recomputes the exact signed norm and
  square congruence. This tests an idea used in CUDA-MPQS with the original
  CAFA-U OpenCL collector. [CUDA-MPQS](https://arxiv.org/abs/2610.07126)
- The GPU supplies the factor-base prime hits needed for exact certification.
  The host reuses them along with the factors of A. It no longer repeats a
  full trial-division scan for each accepted relation. Per-family corrections
  use a reusable GPU allocation.
- Twelve-factor polynomial families extend a Gray-code sequence from 256 to
  2,048 polynomials per preparation. The primes are chosen on both sides of a
  center derived from the sieve interval so consecutive families have
  comparable coefficient sizes. The solver attempts factor extraction every
  256 polynomials during the time budget and checks the remaining rows at
  shutdown. The 100 s collection guard is checked between polynomials.

All changes in this branch are experimental benchmark code. Core IV and
the existing public command dispatcher are outside these changes.

## Arc 140V results

The runs used native Windows, Python 3.14.7, and the Core Ultra 7 256V with
its Arc 140V. Each run used the same balanced 320-bit input. Process working
set covers the Python host process. The OpenCL pipeline timings include
the collect call and transfers. Total GPU memory and isolated transfer
overhead were unavailable.

On two fixed 64-polynomial runs per profile, all three modes recovered the
same 31 certified relations with identical SHA-256 fingerprints.

| Cofactor mode | Batch product bits | Median screening time | Median wall time |
|---|---:|---:|---:|
| Reference | 4,758,271 | 6.76 s | 11.89 s |
| Quadratic residues | 2,382,570 | 5.43 s | 9.76 s |
| Residues and proven-prime filter | 2,382,570 | 3.83 s | 9.10 s |

The original profile spent less than 0.25 s in the OpenCL pass over 64
polynomials. A separate cProfile run attributed 3.28 s to batch reduction,
2.74 s to modular powers and 1.72 s to product-tree construction. These
figures overlap the phase timings and come from a distinct profiled run.
The original bottleneck combined a low accepted yield with a host screen
that limited how many polynomials could be processed.

A 256-polynomial 4,000,000-bound wide-single run recovered the same 235
certified rows before and after reusing GPU hits. The certification phase
fell from 1.86 s to 0.030 s. At the 6,000,000 bound, shortlist targets of
256, 1,024 and 4,096 all returned the same 436 certified rows from a
256-polynomial sample. On 512 polynomials in the new 12-prime family,
shortlist targets of 256, 64 and 32 all returned the same 943 certified rows.

| Time-limited Arc profile | Polynomials | Verified relations | Surviving rows | Dependencies |
|---|---:|---:|---:|---:|
| Earlier three-large-prime route | 911 | 302 | 1 | 0 |
| Wide single-large-prime, 9 factors of A | 7,475 | 12,686 | 147 | 0 |
| Wide single-large-prime, 12 factors of A, 256-candidate target | 13,103 | 22,894 | 228 | 0 |
| Wide single-large-prime, 12 factors of A, 32-candidate target | 16,384 | 28,645 | 285 | 0 |

All rows surviving the two wide-single runs above were fully smooth.
None of the verified one-large-prime rows found a matching prime in those
runs. The 12-factor run used a peak process working set of 426.5 MiB.
Family setup took 12.35 s and OpenCL collection took 48.69 s. The move
to larger families raised throughput without changing the factor-base
bound or candidate target between the two wide-single runs at a 256-candidate target.
The 32-candidate run reached its sample cap in 91.67 s. It retained 283 full
relations and two partials sharing one large prime. OpenCL collection took
58.37 s, residual recovery took 4.60 s and peak host working set was
445.2 MiB. The earlier three-large-prime run and the wide-single runs used different
cofactor acceptance rules. Compare their surviving rows and dependencies
alongside raw relation counts.

The shorter-interval experiments and configurations that reduced yield
are kept in the raw JSON. An audit fixture also exposed a corner case in the
three-large-prime heuristic. A GCD equal to the full cofactor can leave
three prime factors unrecognized when the p−1 pass yields the same GCD.
The three-large-prime profile retains that heuristic.

Raw records are in [the benchmark JSON](../benchmarks/core5_factorization_audit_results.json).

## Verification and reproduction

```sh
python benchmarks/core5_cofactor_test.py
python benchmarks/core5_opencl_relations.py --device gpu --fused --a-factors 12 --polynomials 16 --tiles 4 --bound 70000 --candidates 64
python benchmarks/core5_relation_yield.py --opencl gpu --polynomials 16384 --cofactor-mode wide-single --bound 6000000 --candidates 32 --a-factors 12
```

The unit checks exercise the bounded witness choice, valid cofactor splits,
relation peeling, a verified factor extraction from a known dependency, and
the roots of two disjoint 12-prime polynomial families. The Arc validation
compared the fused OpenCL shortlist and strikes against the CPU reference
for both family sizes. The tested balanced input produced zero independent
square dependencies within the GPU budget. The sparse solver had no
sufficient system to solve on that input.

## Paired CADO-NFS control

Both configurations ran from scratch sequentially on the same GitHub
runner, an AMD EPYC 9V74 with four vCPUs, a 650 s budget per run and an
8 GiB container memory limit. Both returned the same two 160-bit factors,
which were checked against the synthetic ground truth and independently
tested with SymPy's primality checker.

| Worker layout | Verified wall time | Raw relations | Block Wiedemann wall time |
|---|---:|---:|---:|
| One client with four threads | 567.67 s | 2,482,263 | 50.51 s |
| Stock two-client layout | 546.93 s | 2,482,263 | 50.75 s |

The client layout change was 3.8% slower in this pair. Both runs used the
same reported polynomial score. With one observation per layout and a fixed
order, the result provides no evidence for changing the stock default.
The CADO numbers are third-party backend results from a hosted machine.
[GitHub Actions run and raw CADO logs](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48762218955)

## External engines and the remaining gap

| Implementation or research | Implication for Core V |
|---|---|
| [YAFU](https://github.com/bbuhrow/yafu), [Msieve](https://github.com/ProjectFactor/msieve) and [msiqs](https://github.com/danaj/msiqs) | Mature sieve and cofactor policies are the CPU reference. Tune against complete runs and usable rows. The earlier capped 320-bit YAFU and msiqs jobs produced no verified split. |
| [FLINT SIQS](https://flintlib.org/doc/qsieve/index.html) | The documented SIQS uses a separate collection and Block Lanczos flow. The earlier FLINT comparison on the same 320-bit input timed out at 240 s. This audit establishes no comparative speedup over FLINT or YAFU at 320 bits. |
| [CADO-NFS](https://github.com/cado-nfs/cado-nfs) | GNFS remains the verified general-purpose route. Sample sieving and full runs provide a better test of parameters than raw relation counts, and the existing checkpoint mechanism remains important for 512 bits. [Boudot et al.](https://eprint.iacr.org/2020/697) |
| [Large-prime variations](https://www.ams.org/journals/mcom/1994-63-208/S0025-5718-1994-1250770-2/) | Wider admissible cofactors raise acceptance and spread partials over more prime columns. The observed survival and dependency counts determine whether an expanded bound helps. |
| [CUDA-MPQS](https://arxiv.org/abs/2610.07126) and [GPU NFS cofactorization](https://eprint.iacr.org/2014/397) | A fully resident CUDA implementation reported about 51 s on a discrete RTX 5070 Ti for a different 330-bit modulus. Native GPU arithmetic, batching and fewer synchronous transfers merit testing on Arc. CUDA-only kernels and large-device memory assumptions need redesign for this hardware. |
| Sparse filtering and linear algebra | Keep the exact small oracle for verification. A production-size relation system needs native sparse filtering and an established Block Lanczos or Block Wiedemann implementation. The current sample’s zero dependencies give no evidence that changing the solver alone would reach the target. |

The present Arc architecture is far from a 100 s full factorization. The
fully smooth count is still small relative to the factor base. A better
next experiment is to benchmark a native batched collector with acceptance
and matching tuned against the number of surviving independent rows, then
compare it with stock GNFS on the same machine. The reported hardware and
timings do not establish a lower bound for balanced 512-bit factorization.
