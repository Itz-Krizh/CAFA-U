# CAFA-U Core V

Core V is an experimental Linux and WSL build. It keeps the existing CAFA
controller, extends the msiqs route to 320 bits, and uses a pinned CADO-NFS
container for unresolved composites of at least 289 bits when the case has time
left. GMP-ECM handles inputs with a sufficiently small factor. CADO-NFS provides
the GNFS implementation and keeps its intermediate files on disk.

## Verified benchmark results

Both engines were given the same synthetic semiprimes and configured for four
threads. Each reported completion was checked against the two generated
factors. The uneven 512-bit comparison ran both engines in the same container.
The balanced comparisons ran Core V on the runner and FLINT 3.6 in a container
on the same runner, one engine at a time.

| Input | Core V | FLINT 3.6 |
| --- | ---: | ---: |
| Uneven 512-bit, 52-bit smaller factor, median of three runs on one input | 0.368 s | 0.593 s |
| Six additional uneven 512-bit inputs, smaller factors of 44, 52 or 60 bits | 6/6 correct, faster on 3/6 | 6/6 correct |
| Balanced 288-bit, case 0 | 131.16 s | Timed out at 180 s |
| Balanced 288-bit, case 1 | 87.02 s | Timed out at 180 s |
| Balanced 320-bit, case 0 | Unresolved at 240 s | Timed out at 240 s |
| Balanced 512-bit, case 0 | Resumed from checkpoint, unresolved after 40 s + 200 s | Timed out at 240 s |

The repeated uneven 512-bit case was about 1.61 times as fast at the median.
The 288-bit cases both completed before FLINT's cutoff in two runs, with
run-to-run variation. The 512-bit trial restored a snapshot and restarted CADO's polynomial
selection. A completed factorization and a speed win on balanced 512-bit
inputs remain open.

- [Uneven 512-bit comparison](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48571739363)
- [Balanced comparison and 512-bit checkpoint](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48571276431)
- [Earlier balanced comparison](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48569770751)
- [CADO-NFS exact-factor smoke test, 200 bits](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48572732827/job/149244879798)

## GNFS follow-up

The follow-up used the same balanced 320- and 512-bit inputs as above on
four-thread GitHub-hosted runners. It called the GNFS backend directly to
measure that stage. The two 512-bit trials ran in separate jobs with
different budgets, so their phase progress is an experimental comparison.

| Input and route | Observed result |
| --- | --- |
| Balanced 320-bit, stock GNFS from scratch | Both factors verified in 574.45 s |
| Balanced 512-bit, shorter polynomial search from scratch | Completed size optimization and processed one of four root-optimization work units in 600 s. Best observed Murphy E was 2.740e-7. |
| Balanced 512-bit, stock GNFS from the saved checkpoint | Resumed snapshot 1 and saved snapshot 2 after a further 900 s. No first-phase work unit completed during this run. |

The compact search reduced the leading-coefficient search range and per-task
effort. It remained in polynomial selection at the cutoff, so the sieving
yield and effect on total factoring time are unknown. The 320-bit result uses
a longer budget than the earlier FLINT trial. That trial reached its cutoff
at 240 s.

- [GNFS follow-up run](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48616174026)
- [Verified 320-bit report](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48616174026/artifacts/16438579991)
- [Compact polynomial search report](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48616174026/artifacts/16438188236)
- [Updated stock 512-bit checkpoint](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48616174026/artifacts/16441030216)

## Build on Ubuntu or WSL

For the GNFS route, also have a working Linux Docker daemon accessible from WSL.
Build and run from a Linux filesystem inside WSL.

```bash
sudo apt update
sudo apt install -y build-essential cmake git libgmp-dev libecm1-dev python3

git clone -b rc5/core-v https://github.com/Itz-Krizh/CAFA-U.git
git clone https://github.com/danaj/msiqs.git
git -C msiqs checkout --detach 6051f4cdb825c41e9a3b0d4540448b4aa2b2064f
cd CAFA-U

cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
  -DCAFA_CORE_V=ON -DCAFA_GMP_ECM=ON \
  -DCAFA_MSIQS_SOURCE="$(realpath ../msiqs)"
cmake --build build --target cafa -j4

./build/cafa-v 8051
```

The command below uses the same balanced 512-bit input as the benchmark.
Run it again to resume. The input, work directory, threads and CADO image must
match the original run. The time limit is in seconds and applies to each
invocation. Container cleanup may add time after the limit. This prototype caps
the CADO container at 8 GiB.

```bash
N=8079207135086358746106793730003515636257061146194512830017079359388161649369453011093181558292868646584039716826541836893218630481360686772783824344860333
./build/cafa-v --threads 4 --timeout 3600 --workdir "$HOME/cafa-v-work" "$N"
```

To use the [updated GitHub Actions checkpoint](https://github.com/Itz-Krizh/CAFA-U/actions/runs/48616174026/artifacts/16441030216), extract its contents into `cafa-v-work`. The extracted directory directly inside `cafa-v-work` should be named after the decimal composite.

Core V reports `unresolved` in its JSON if it runs out of time. Pass
`--require-complete` to also get a nonzero exit status in that case. The
`core5_gnfs` event records the work directory, the snapshot used for a resume,
and the elapsed time. Use a fresh work directory for a cold benchmark.
