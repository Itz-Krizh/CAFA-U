# Core IV 512-bit development benchmark

## Uneven 512-bit semiprimes

The optional GMP-ECM 7.0.6 build completed all 36 synthetic inputs and was
faster than FLINT 3.6.0 on 31. The median of the 36 paired speedups was
**2.57×**. Each input had the same runner and four-thread setting
for all three competitors. Each completed result matched the generated factor pair.

| Factor widths | Core IV completed | Core IV median wall time | FLINT median wall time | Median paired speedup | Core IV wins |
| --- | ---: | ---: | ---: | ---: | ---: |
| 44 + 468 | 12/12 | 0.101 s | 0.172 s | 2.08× | 10/12 |
| 52 + 460 | 12/12 | 0.134 s | 0.412 s | 2.93× | 11/12 |
| 60 + 452 | 12/12 | 0.363 s | 1.161 s | 3.79× | 10/12 |

The frozen v0.9.0 build completed 33 of the same 36 cases.
The second set of 18 inputs used seeds excluded from the initial test
batch. The optional route won 16/18 on that set, with a
2.18× median paired speedup.

On three repetitions of the original 52-bit-factor case, median wall
times were **0.349 s** for the GMP-ECM build,
**0.617 s** for FLINT and
**2.221 s** for frozen Core IV. The
benchmark timed the public factorization calls, including the primality
work each build performs. [Paired ECM workflow](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48532031310)

Enable the experimental route at build time and call `cafa` normally.

```sh
sudo apt install libecm1-dev
cmake -S . -B build-ecm -DCMAKE_BUILD_TYPE=Release -DCAFA_GMP_ECM=ON
cmake --build build-ecm --target cafa -j4
```

## Balanced inputs and GNFS

The separate CADO-NFS feasibility run used one synthetic balanced 320-bit case
and one balanced 512-bit case. FLINT and CADO-NFS both timed out on both
inputs at 180 seconds per engine, with a four-CPU limit on each container.
CADO-NFS reached relation collection on the 320-bit case and polynomial
selection on the 512-bit case. The 512-bit job retained its working files
and parameter snapshot.

[Balanced trial](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48533241213) ·
[512-bit GNFS work files](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48533241213/artifacts/16400816247)
