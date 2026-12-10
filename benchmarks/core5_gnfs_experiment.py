#!/usr/bin/env python3
"""Measure GNFS stage progress on fixed synthetic Core V benchmark inputs."""

import argparse
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cafa_v import IMAGE, gnfs_split, remove_container

from core5_compare import primes

# This pilot reduces the initial search effort. The result needs a measured
# sieving yield before the settings are useful for an end-to-end run.
COMPACT_SEARCH = (
    "tasks.polyselect.admax=14700",
    "tasks.polyselect.adrange=420",
    "tasks.polyselect.nq=16384",
    "tasks.polyselect.nrkeep=24",
    "tasks.polyselect.sopteffort=2",
    "tasks.polyselect.ropteffort=8",
)


def pilot(n, root, seconds, options=COMPACT_SEARCH):
    directory = root / str(n)
    directory.mkdir()
    name = "cafa-core5-compact"
    command = [
        "docker", "run", "--rm", "--name", name, "--network=none",
        "--hostname", "cafa-gnfs-local", "--add-host", "cafa-gnfs-local:127.0.0.1",
        "--cpus=4", "--memory=8g", "--user", f"{os.getuid()}:{os.getgid()}",
        "-v", f"{directory}:/work",
        IMAGE, "cado-nfs.py", "--no-colors", "--nfs", "-t", "4", str(n),
        "workdir=/work", *options,
    ]
    started = time.monotonic()
    factors = []
    with (directory / "core-v-last.log").open("w") as log:
        try:
            run = subprocess.run(command, check=True, text=True, timeout=seconds,
                                 stdout=subprocess.PIPE, stderr=log)
            factors = sorted(map(int, run.stdout.strip().splitlines()[-1].split()))
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "stop", "--signal=SIGINT", "--timeout=12", name],
                           capture_output=True, timeout=20)
        finally:
            remove_container(name)
    return factors, {"wall_s": time.monotonic() - started, "status": "split" if factors else "timeout"}


def summarize(directory):
    lines = (directory / "core-v-last.log").read_text(errors="replace").splitlines()
    milestones = [
        line for line in lines if re.search(
            r"Polynomial Selection|Murphy|relations|Lattice Sieving|Filtering|Linear Algebra",
            line, re.IGNORECASE
        )
    ]
    databases = sorted(directory.glob("*.db"))
    counts = []
    if databases:
        with sqlite3.connect(databases[0].as_uri() + "?mode=ro", uri=True) as db:
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "workunits" in tables:
                counts = db.execute("SELECT status, COUNT(*) FROM workunits GROUP BY status").fetchall()
    return {"milestones": milestones[-30:], "work_unit_status_counts": counts,
            "snapshots": sorted(p.name for p in directory.glob("*.parameters_snapshot.*"))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", choices=("resumed-512", "compact-512", "stock-320"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--seconds", type=int, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    expected = sorted(primes(320 if args.route == "stock-320" else 512, 0))
    n = math.prod(expected)
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run(["docker", "pull", IMAGE], check=True)
    if args.route == "compact-512":
        factors, event = pilot(n, root, args.seconds)
    else:
        factors, event = gnfs_split(n, 4, time.monotonic() + args.seconds, root)
    if args.route == "resumed-512" and not event["resumed"]:
        raise RuntimeError("expected to resume the supplied Core V checkpoint")
    if factors and factors != expected:
        raise RuntimeError("GNFS returned factors different from the synthetic ground truth")
    report = {"route": args.route, "n": str(n), "bits": n.bit_length(), "threads": 4,
              "budget_s": args.seconds, "factors": [str(x) for x in factors],
              "verified_complete": bool(factors), "event": event,
              **summarize(root / str(n))}
    (root / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
