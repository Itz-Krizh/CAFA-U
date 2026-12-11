#!/usr/bin/env python3
"""Test fresh GNFS profiles under a 100-second budget."""

import argparse
import json
from pathlib import Path
import subprocess

from core5_gnfs_experiment import IMAGE, pilot, summarize
from core5_siqs_sprint import N, P, Q

FAST_POLY = ("tasks.polyselect.admax=144", "tasks.polyselect.nrkeep=16",
             "tasks.polyselect.ropteffort=0.45")
PROFILES = {
    "stock": (),
    "fast-poly": FAST_POLY,
    "small-q": (*FAST_POLY, "tasks.qmin=55000"),
    "cheaper-cofactors": (*FAST_POLY, "tasks.lim0=800000", "tasks.lim1=900000",
                           "tasks.sieve.ncurves0=3", "tasks.sieve.ncurves1=4"),
    "ggnfs-bounds": (*FAST_POLY, "tasks.lim0=1500000", "tasks.lim1=1000000",
                     "tasks.lpb0=25", "tasks.lpb1=26", "tasks.sieve.mfb0=48",
                     "tasks.sieve.mfb1=50", "tasks.sieve.lambda0=2.2",
                     "tasks.sieve.lambda1=2.3", "tasks.qmin=750000",
                     "tasks.sieve.rels_wanted=3600000"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("workdir", type=Path)
    args = parser.parse_args()
    directory = args.workdir.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    subprocess.run(["docker", "pull", IMAGE], check=True)
    try:
        factors, timing = pilot(N, directory, 100, PROFILES[args.profile])
    finally:
        log = directory / str(N) / "core-v-last.log"
        if log.exists():
            (directory / "cado.log").write_bytes(log.read_bytes())
    if factors and factors != [P, Q]:
        raise RuntimeError("incorrect factorization")
    info = summarize(directory / str(N))
    report = {"profile": args.profile, "threads": 4, "bits": N.bit_length(),
              "verified_complete": bool(factors),
              "under_100_s": bool(factors and timing["wall_s"] < 100),
              **timing, **info}
    (directory / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
