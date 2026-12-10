# Independent benchmark lab

The benchmark workflow runs on the experimental rc3/large-prime-yield
branch, separate from candidate correctness checks. A source/benchmark
change triggers it; use Re-run jobs in Actions to repeat a run. Manual
workflow_dispatch is only available when a workflow is on the default
branch, which this change deliberately does not modify.

Three parallel jobs each own one existing synthetic 224-bit test case.
Within a job, five configurations run serially in reproducibly shuffled
order, three times each, with four requested threads and 90 s per run.
The external Block Lanczos dependency is pinned as in the main CI.
FLINT is the system libflint-dev package, whose exact version is logged.
Its native fmpz_factor API is timed, not the 64-bit-only benchmark.
All returned factors are checked against independently known factors.
Failed and timed-out samples are retained; incomplete configurations do
not get a median or speedup. Each case produces CSV, JSON, raw JSONL,
hardware metadata and a GitHub job summary. A 5% regression flag is
descriptive and not a statistical test.

This initial lab covers the three existing 224-bit cases, not held-out
validation, 64-bit or 256-bit suites. Compare within each runner, not
absolute times across virtual machines. Requested thread counts are
equal, but CAFA's pipeline can temporarily overlap external solving with
collector work. The FLINT package version may vary across runner images.
