# Core II 0.5 experimental balanced SIQS pilot

For exact 224-bit residuals eligible for the v0.4 adaptive search, use 500,000 as the first factor-base bound instead of 350,000. Preserve the 4.5-billion-position pilot and reserved 4.5-billion-position 1M fallback. Other residual widths, explicit factor-base overrides, manual profiles and explicit position caps are unchanged. For 500k the yield monitor is advisory only. It still records projections and samples, but cannot abort. The 350k monitor retains its previous behavior.

Reason: an initial experiment with 500k and the original stopping rule incorrectly abandoned the user's difficult input after 2,000,683,008 positions and 6,244 relations, projecting 5,465,860,214 positions. An unmonitored run completed inside the original budget at 4,133,748,736 accounted positions. The projection is a heuristic and cannot establish that a dependency will not be found. Avoid this false-abort mechanism rather than tune the predictor to the answer of a single input.

## Local single-run measurements

Linux x86-64, four collector threads, GCC Release, known expected factors verified. Timings are internal, not laptop measurements. v0.4 runs from prior local validation for first two cases; fresh case v0.4 run from the current session. v0.5 results from final advisory-only build.

| input | v0.4 s | v0.5 s | v0.5 positions | relations |
|---|---:|---:|---:|---:|
|24099152681124430580902558324150372835041452371171293853404163181457|11.6536|14.3104|2766667776|19995|
|21869955940053105909471227795986059058975273119372434018766800868191|36.8723|19.5854|4134010880|20053|
|15276891150515006260071516508550446589333082478268299468750747097651|14.7849|16.3005|3092250624|20061|

All three completed with correct factors and no v0.5 fallback. The third is a fresh synthetic 224-bit balanced semiprime generated with random.Random(202612061251), SymPy nextprime, exact product width, and prime gap greater than 1% of smaller prime. Its expected factors are 3057007401496196592417210823546153 and 4997335349282442083492848143311867. A second generated case was not completed in this evaluation. Additional fixed-500k tests on the first two inputs and the two 224-bit cases from CORE_II_03.md all completed; times 14.09, 19.0146, 15.9437, 11.912 seconds respectively. The initial aborting 500k prototype was rejected, not counted as final v0.5.

The three-case arithmetic mean decreases from 21.10 to 16.73 seconds, but two of three cases regress and the median increases. This is a provisional tail-latency tradeoff, not a general speedup or robust statistical claim. No matching FLINT comparison, full validation, relation reuse or sparse iterative solver improvement. Failed 500k searches can consume the whole pilot budget before fallback. The 208–223-bit pilot may still falsely abort. No change to stable branches.

## Validation

Final Release build and CTest (matrix and yield policy, including advisory mode) passed. Controller suite passed, including nine fresh 96–160-bit semiprimes and budget/manual compatibility. Quick regression passed 1,061 calls. Changed source and test blob hashes matched local tested files. Use a fresh build from rc2/siqs-balanced-pilot and run the inputs above without a manual factor-base option.
