#!/usr/bin/env python3
"""Compare cold GNFS parameter profiles on independently generated inputs."""

import argparse
import json
import math
import shutil
import subprocess
from pathlib import Path

from core5_gnfs_experiment import IMAGE, pilot
from core5_compare import primes

PROFILES = {
    "stock": (),
    "schedule": (
        "tasks.polyselect.threads=1",
        "tasks.sieve.las.threads=1",
        "slaves.nrclients=4",
        "slaves.downloadretry=1",
        "tasks.sieve.qrange=12500",
    ),
    "early-filter": (
        "tasks.sieve.rels_wanted=1980000",
        "tasks.filter.add_ratio=0.07",
    ),
    "late-filter": ("tasks.sieve.rels_wanted=2500000",),
    "narrow": (
        "tasks.lpb1=24",
        "tasks.sieve.mfb1=46",
        "tasks.sieve.rels_wanted=1650000",
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("case", type=int, choices=(0, 1))
    parser.add_argument("root", type=Path)
    parser.add_argument("--seconds", type=int, default=660)
    args = parser.parse_args()
    expected = sorted(primes(320, args.case))
    n = math.prod(expected)
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=True)

    subprocess.run(["docker", "pull", IMAGE], check=True)
    options = PROFILES[args.profile]
    try:
        factors, event = pilot(n, root, args.seconds, options)
    except subprocess.CalledProcessError:
        log = root / str(n) / "core-v-last.log"
        if log.exists():
            print("\n".join(log.read_text(errors="replace").splitlines()[-20:]), flush=True)
        raise
    if factors and factors != expected:
        raise RuntimeError("CADO returned a factorization that fails exact verification")

    run_dir = root / str(n)
    shutil.copyfile(run_dir / "core-v-last.log", root / "cado-stderr.log")
    for log in run_dir.glob("*.log"):
        if log.name != "core-v-last.log":
            shutil.copyfile(log, root / log.name)

    report = {"profile": args.profile, "case": args.case, "n": str(n),
              "bits": n.bit_length(), "threads": 4, "options": options,
              "budget_s": args.seconds, "verified_complete": bool(factors),
              "factors": [str(factor) for factor in factors], **event}
    (root / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
