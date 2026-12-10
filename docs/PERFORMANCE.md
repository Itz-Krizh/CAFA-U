# CAFA-U performance ledger

**December 7, 2026 · Experimental integer factorization research**

These are observed results, not universal guarantees. Each core is evaluated
on the workload suited to it. CPU, build flags, algorithm settings, factor
sizes and timing scope matter; the tables are not a cross-machine ranking.
This ledger preserves the historical RC1 and development measurements.
The [release README](../README.md) links the frozen Core IV and paired FLINT benchmark results.

## Core I — native 64-bit V10

The RC1 validation record reports 14,374/14,374 completed Universal-64
inputs in each profile. The native V10 core is shared by all profiles.

| Profile | Internal batch time | Mean internal time per input |
|---|---:|---:|
| standard | 149.783 ms | 10.42 us |
| balanced | 147.202 ms | 10.24 us |
| extended | 143.511 ms | 9.98 us |

Single observations on Linux x86-64 AMD EPYC 9V74, GCC 14.2.0;
not CLI wall times or medians. Dataset entries include easy and hard inputs.

Source: [RC1 validation](https://github.com/Itz-Krizh/CAFA-U/blob/main/docs/RELEASE_VALIDATION.md).

## Core II — medium-size SIQS and adaptive dispatch

Core II 0.3, four collector threads, GCC Release, AMD EPYC 9V74 container.
Matched single observations, expected prime factors verified.

| Balanced input width | v0.3 same-bound internal times (s) |
|---:|---|
| 148 | 0.169655, 0.192823 |
| 160 | 0.208563, 0.262087, 0.233269 |
| 192 | 1.88284, 1.74342, 1.74802 |
| 224 | 26.3392, 22.1810 |
| 224 (explicit 350k bound) | 15.2695, 10.4133 |

The 350k experiments are not the default policy. The subsequent v0.5
advisory-only pilot completed three archived balanced 224-bit cases
in 14.3104, 19.5854 and 16.3005 seconds, respectively; the validation
record also reports an additional generated case that was not completed.

Sources: [Core II 0.3](https://github.com/Itz-Krizh/CAFA-U/blob/rc2/core-ii-speed/docs/CORE_II_03.md),
[Core II 0.5](https://github.com/Itz-Krizh/CAFA-U/blob/rc2/siqs-balanced-pilot/docs/CORE_II_05.md).

## Core III — integer sieve, pipeline and sparse linear algebra

GitHub Actions independent benchmark lab, December 6, 2026.
Three archived balanced 224-bit inputs, three rounds each, four requested
threads, matched configurations on each case's runner. Median **wall
seconds** from the raw job logs (rounded to three decimals).

| Case | v0.4 | v0.5 | v0.6 | v0.6 triple LP | FLINT |
|---:|---:|---:|---:|---:|---:|
| 0 | 12.008 | 13.386 | 13.289 | 19.259 | 7.271 |
| 1 | 17.048 | 16.699 | 16.422 | 22.837 | 9.661 |
| 2 | 14.051 | 13.741 | 13.624 | 19.804 | 8.209 |

All 45 runs completed and matched expected factors. FLINT was faster
on all three cases; triple-LP is not a default speed improvement here.
Compare within each row, not across runner instances.

Source: [benchmark lab workflow and raw artifacts](https://github.com/Itz-Krizh/CAFA-U/actions/runs/47656732498)
and [methodology](https://github.com/Itz-Krizh/CAFA-U/blob/rc3/large-prime-yield/docs/BENCHMARK_LAB.md).

## Core IV — balanced factorization milestone

Developer-reported local WSL2 benchmark, December 7, 2026.
Core IV 0.3 with adaptive controller and Block Lanczos, four requested
collector and solver threads. One run, not a median or independent
reproduction. Exact factor product checked; primality status as reported
by the engine is probable.

| Metric | Observed |
|---|---:|
| Balanced input width | 256 bits |
| Prime factor widths | 128 + 128 bits |
| Total internal runtime | 114.199 s |
| Sieve positions | 20,348,534,784 |
| Relations | 54,866 |
| Factor-base bound / rows | 1,500,000 / 57,163 |
| Filtered matrix rows / columns | 39,640 / 40,081 |
| Block Lanczos time | 7.596 s |
| ECM exploration | 43.801 ms |
| Status | complete_probable |

This measurement precedes the adaptive factor-base tuner. Balanced 288-
and 320-bit completion and a sub-60-second 256-bit target are not established.

Source code: [Core IV development branch](https://github.com/Itz-Krizh/CAFA-U/tree/rc4/ecm-v02).

## Core IV — large-composite extraction

Successful GitHub Actions run 47874817350, commit
06ad916b03a405a83fcdc00fdf61c0a1abb35f25. Six seeded synthetic
uneven semiprimes; one run per configuration. Times below are internal
seconds, not wall seconds. Four requested threads for parallel mode.

| Input bits | Smaller prime bits | Core III v0.6 | Core IV serial | Core IV parallel |
|---:|---:|---:|---:|---:|
| 256 | 40 | 0.0369722 | 0.0365094 | 0.0364042 |
| 320 | 44 | incomplete | 1.46185 | 0.788059 |
| 384 | 48 | incomplete | 0.652268 | 0.57625 |
| 512 | 52 | 0.230919 | 0.212709 | 0.151871 |
| 768 | 56 | incomplete | 4.21587 | 2.54949 |
| 1024 | 60 | incomplete | 23.0904 | 14.1056 |

Core IV completed 6/6 in both configurations. Core III completed 2/6.
"Incomplete" means no completed result in the recorded bounded run.
The 1024-bit result is **not** a balanced 1024-bit semiprime result.
It demonstrates extraction of a 60-bit prime factor from a large modulus.

Source: [successful CI run and raw JSONL artifacts](https://github.com/Itz-Krizh/CAFA-U/actions/runs/47874817350).

## Interpretation

The timings describe historical measurements on specific code revisions.
They do not establish general superiority over FLINT, YAFU or other
factorization software. No speedup is attributed to the unvalidated
factor-base tuner. New comparisons should publish raw samples, completion
rates, build settings, hardware, exact timing scope and failure outcomes.
