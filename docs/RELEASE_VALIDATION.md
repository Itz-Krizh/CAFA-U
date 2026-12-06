# Release validation: 0.9.0-rc1

## Consolidation decisions

Source consolidated from the latest medium-size research branch, keeping the original V10 native core and multiprecision chunk tests. The standard scheduler remains the default. The cautious medium-size scheduler is exposed as `balanced`, while the optimized resumable large SIQS path is exposed as `extended`. These profiles are intentionally separate because prior testing did not establish that the experimental scheduling is uniformly faster. SIQS positions are capped for small non-resumable residuals. New CLI validates numeric arguments, isolates laboratory environment settings, gives versioned JSON Lines output and distinguishes incomplete and probable-prime results. No new factorisation algorithm, full Block Lanczos solver or GNFS is claimed.

## Observed results

- Fresh CMake Release build: success, including matrix test target. CTest: passed.
- Universal-64: 14,374 of 14,374 completed in each of three profiles. Internal batch times 149.783, 147.202, and 143.511 ms (standard, balanced, extended). These are single observations, not a statistical speed comparison. CLI wall times include JSON serialization and process overhead.
- Structured multiprecision: 120 of 120 completed in each profile.
- Additional native random, exhaustive small and power-of-two boundary cases: 11,125 test entries completed. This is a count of entries, not a claim of disjoint unique inputs.
- Archived medium-size datasets: 21 inputs completed in each of standard and balanced profiles. Aggregate internal time: standard 12.654 s vs balanced 5.550 s; about 2.28x on these previously examined workloads. Not independent holdout data or a direct FLINT comparison.
- Across the above validation batches: 54,649 successful factorisation calls. Products and prime classifications checked using independent SymPy routines; expected factors matched where supplied. Large prime testing is not a formal certificate.
- Malformed arguments/input, out-of-range values, unknown options, deliberately unresolved composite status, `--require-complete`, and environment isolation checks passed.
- Targeted AddressSanitizer and UndefinedBehaviorSanitizer build of main CLI: 1,040 inputs verified, no reported diagnostics. Separate sanitizer matrix build reached the time limit. This is not comprehensive sanitizer coverage or fuzz testing.
- Checkpoint test: 192-bit case interrupted at a bounded stop (not a forced process kill). Resumed with 134,217,728 positions replayed and 268,435,456 generated. Same factors and 10,605 relations as clean serial run. Completed checkpoint replay generated zero new positions. Incompatible parameters and a deliberately corrupted journal were rejected. This does not establish crash/power-loss durability.
- Extended profile: reproduced the archived balanced 224-bit semiprime in 33.149 s internal time, 33.159 s wall time, 2,869,297,152 sieve positions and 36,812 relations. Both 112-bit factors matched the archived expected list and were independently checked by SymPy. This is one known benchmark case, not an independent new sample. Earlier 45.58 s result included two sessions and reconstruction; the times cannot be used as a controlled speedup comparison.

Machine: Linux x86-64, AMD EPYC 9V74, GCC 14.2.0, SymPy 1.14.0. All measurements here use a single environment; timing variation and CPU quota affect reproducibility. Raw results are in `benchmarks/`.

## Release gates

| Gate | Status |
|---|---|
| Clean build, versioned CLI, structured output | Passed locally |
| Native and structured regression in all profiles | Passed locally |
| Invalid-input and incomplete-result handling | Passed targeted tests |
| Matrix test and checkpoint replay | Passed targeted tests |
| 224-bit milestone | Reproduced |
| Full sanitizer / fuzz / concurrency campaign | Pending |
| Additional Linux distributions, Windows/WSL testing | Pending |
| Full iterative Block Lanczos, automatic scheduler validation | Pending |
| Balanced 256-bit factorisation | Not demonstrated |
| External same-machine FLINT/PARI benchmarks | Pending; dependencies unavailable |
| Independent reproduction and source audit | Pending |
| Public licence, authorship and publication | Pending user confirmation |

**Decision:** Candidate for local evaluation. Do not describe this as a certified production-ready or independently validated release. A stable release can be scoped to documented capabilities; it need not solve every accepted input or outperform competing packages. Existing preprint results belong to earlier branches and must not be silently relabelled as RC1 results.
