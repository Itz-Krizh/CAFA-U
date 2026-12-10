# Core II 0.4 experimental adaptive SIQS

The automatic controller now uses a monitored 350,000 factor-base bound for 208–224-bit composite residuals, followed by a 1,000,000-bound fallback if needed. The default maximum combined sieve-position allowance in that range is 9 billion (4.5 billion per attempt), rather than the previous 4.5 billion. Explicit factor-base choices bypass the pilot. Explicit position caps are never increased; when an explicit cap is below 6 billion, the previous routing is retained. With larger explicit caps the pilot consumes at most 4.5 billion and the fallback at most 4.5 billion. Limits are per residual, not global time or memory limits.

After one billion positions, and every approximately 500 million thereafter, the pilot estimates the positions needed to reach the actual factor-base size plus 64 relations. It uses the larger of recent and lifetime relation yield, and stops only after two successive projections exceed 110% of the pilot cap. Full relations can arrive nonlinearly as the large-prime graph develops. This is a heuristic, not a proof that a dependency cannot be found sooner. Fallback restarts with a different factor base; collected relations are not reused. The pilot counts all dispatched batch positions, including when a factor is found before all batch results are consumed. Other stage accounting is unchanged.

JSON attempt telemetry now includes relations, factor_base_size, projected_positions, progress_samples and stop_reason. The last three numerical progress fields describe the monitored pilot, not the unmonitored fallback. A zero projection means no estimate. Existing status and factor validation remain intact. No changes to V10, manual profiles, 256-bit SIQS dispatch limit or checkpoint behavior.

## Local reproduction

Linux x86-64, four collector threads, Release build. These are single internal timings on the development machine, not matched comparisons against the user's laptop.

| Input | Result | Internal seconds | Pilot positions | Fallback positions |
|---|---|---:|---:|---:|
| 24099152681124430580902558324150372835041452371171293853404163181457 | complete_probable | 11.6536 | 3153068032 | 0 |
| 21869955940053105909471227795986059058975273119372434018766800868191 | complete_probable | 36.8723 | 2000683008 | 3242983424 |

Both factor lists matched the user's known factors and reconstructed each input exactly. First pilot collected 14,689 relations; second pilot stopped after 3,320 relations, projected 7,115,945,195 positions, and took 5.594088 s. Its fallback collected 36,626 relations and took 30.951099 s. This rescues a previously unresolved case, but adds restart overhead. No claim of general speed improvement or independent third-party validation.

CTest matrix and yield monitor tests passed. Existing controller tests, nine fresh synthetic semiprimes, explicit budget tests, batch-reset and manual-profile tests passed. Quick regression passed all 1,061 calls. Full regression, broad independent 224-bit trials and matching-thread FLINT comparison remain pending.

## Build and test

`cmake -S . -B build -DCMAKE_BUILD_TYPE=Release`

`cmake --build build --target cafa-c2 yield-test matrix-test -j4`

`ctest --test-dir build --output-on-failure`

`python3 tests/controller_test.py build/cafa-c2`

Run the two inputs above without an explicit factor-base option to reproduce automatic selection. Stable main and develop remain unchanged. RC1 SHA256SUMS describes the archived RC1 package, not this branch.
