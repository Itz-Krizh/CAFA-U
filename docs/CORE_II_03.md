# Core II 0.3 experimental SIQS fast path

This branch preserves V10, the RC1 executable and the v0.2 controller defaults. The C2 resumable collector now uses runtime-dispatched AVX2 screening with scalar rechecking, candidate-index traversal when cheaper than scanning small-prime roots, and extended Euclidean modular inverses for polynomial setup. The exact division, relation reconstruction and factor verification remain unchanged. Build with CMake Release; optionally set CAFA_C2_SCALAR_SCREEN=ON to force scalar candidate screening. No requirement for a native CPU build.

## Matched exploratory timing

Linux x86-64 AMD EPYC 9V74 container, four CPU quota cores, GCC Release, four collector threads, same input and controller budgets. Synthetic inputs generated with Python random.Random(2026120607), SymPy nextprime, exact requested product width and prime gap >1% of the smaller factor. All outputs matched known prime factors. One timing per case; not statistically robust. The timing binaries used the same optimized kernel as this branch, with a temporary environment flag for scalar screening subsequently replaced with a build option. Baseline v0.2 executable was preserved. Do not call this a FLINT comparison.

| bits | input | v0.2 seconds | v0.3 same-bound seconds | v0.3 explicit 350k seconds |
|---:|---|---:|---:|---:|
|148|182597826175346912053659861771387102839114237|0.202625|0.169655|—|
|148|243562266590686117496962222548785178696390251|0.238394|0.192823|—|
|160|820091237247900335201687317239190396358027054987|0.279109|0.208563|—|
|160|1164776030612375433981728882296275821079650797171|0.364062|0.262087|—|
|160|1211330272504398684495924629291230571887090630193|0.382674|0.233269|—|
|192|5519951276554436416539178271316790517664094636492818333017|2.88615|1.88284|—|
|192|3947760858537990911507258597632801573780352114828771605063|2.40436|1.74342|—|
|192|5559523042389578152697025055720623988124154197786325517481|2.43642|1.74802|—|
|224|18923825875361831404325223441810569976217575330027913811601287849623|29.1553|26.3392|15.2695|
|224|14125961817539446582150741119770590878470493698247889044115498255109|22.8317|22.1810|10.4133|

Same-bound runs had identical positions and relation counts. The 350k setting changes the search and remains opt-in; 224-bit default remains 1M. The 350k trials used 3,670,409,216 and 2,436,628,480 positions, 14,584 and 14,619 relations respectively. Training input 10109982206907724800301872783093975121721724052337516512312570159297 completed in 15.2977 seconds at 350k, 21.0233 at 500k and 32.7647 at 1M (earlier vector/inverse variant, not a controlled comparison due to other work during timing). Earlier centering trial invalid because copied CMake cache pointed at original source; discarded.

## Validation

Final branch implementation files matched local source blob hashes. C2 controller test, nine seeded semiprimes and budget tests passed; quick regression 1,061 calls passed on C2 and legacy cafa; matrix CTest passed. Forced scalar build passed controller tests. Direct AVX2/scalar comparisons on first 148,160,192 cases above had identical factors, statuses, positions and relations. Paired comparison harness smoke-tested using 96/160 cases, two repeats, seed 1234, four threads. Optional python-flint path not locally tested (module unavailable); FLINT's in-process call does not have the subprocess timeout and its wall measurement excludes process startup. No full sanitizer campaign or exhaustive cross-CPU equivalence established.

## Reproduce

Preserve v0.2 executable before building this branch. Run benchmarks/core2_compare.py BASELINE CANDIDATE --bits 160 192 224 --cases 3 --repeats 3 --threads 1. Add --flint if python-flint is installed, or test explicit --candidate-bound 350000 on 224-bit cases separately. All cases and failures are emitted as JSON Lines; reported medians include only complete cases and must be interpreted alongside completion counts. A new random seed is generated and recorded unless --seed is provided.

## Outstanding

96/128-bit targets, general 192-bit 1s and 224-bit 5–10s, balanced 256-bit completion, full sparse iterative solver, triple-large-prime recovery, broad independent FLINT comparison and adaptive parameter fallback remain unachieved. Large-number tuning is not automatically selected because the smaller factor base can exhaust the search budget. Main and develop are unchanged. RC1 SHA256SUMS refers to archived RC1 source, not this branch.
