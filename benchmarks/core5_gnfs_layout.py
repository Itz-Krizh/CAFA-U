#!/usr/bin/env python3
"""Compare CADO worker layouts on the same synthetic input and runner."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from core5_gnfs_experiment import IMAGE, pilot
from core5_siqs_sprint import N, P, Q


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workdir", type=Path)
    parser.add_argument("--seconds", type=int, default=650)
    parser.add_argument("--reverse", action="store_true")
    args = parser.parse_args()
    if args.seconds <= 0:
        parser.error("time limit must be positive")
    root = args.workdir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run(["docker", "pull", IMAGE], check=True)
    layouts = [("stock", ()), ("one-by-four", ("slaves.nrclients=1",
                "tasks.sieve.las.threads=4", "tasks.polyselect.threads=4"))]
    if args.reverse:
        layouts.reverse()
    results = []
    for name, options in layouts:
        directory = root / name
        directory.mkdir()
        print(f"Starting cold {name} run", flush=True)
        factors, timing = pilot(N, directory, args.seconds, options)
        if factors and factors != [P, Q]:
            raise RuntimeError("invalid factorization")
        log = (directory / str(N) / "core-v-last.log").read_text(errors="replace")
        totals = re.findall(r"total is now ([0-9]+)/([0-9]+)", log)
        details = [line for line in log.splitlines()
                   if re.search(r"Running clients:|Murphy_E|cpu/real time for bwc|Total number of relations", line)]
        record = {"profile": name, "threads": 4, "budget_s": args.seconds,
                  "verified": bool(factors), "returned_factors": [str(p) for p in factors],
                  "relations": int(totals[-1][0]) if totals else None,
                  "details": details[-12:], **timing}
        print(json.dumps(record), flush=True)
        results.append(record)
        (root / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps({"same_runner": True, "profiles": len(results), "input": str(N),
                     "limits_bytes": {"memory": 8 * 1024 ** 3}, "runner": os.uname().machine}))


if __name__ == "__main__":
    main()
