#!/usr/bin/env python3
"""Measure exact factorizations of independently generated synthetic semiprimes."""

import argparse
import json
import random
import statistics
import subprocess
import time
from pathlib import Path

from sympy import nextprime


def prime_pair(case):
    rng = random.Random(4261210 + case)
    while True:
        p, q = sorted(
            int(nextprime(rng.randrange(1 << 127, 1 << 128))) for _ in range(2)
        )
        if p.bit_length() == q.bit_length() == 128:
            if (p * q).bit_length() == 256 and q - p > 1 << 120:
                return p, q


def measure(executable, threads, flags, case, expected, label):
    n = expected[0] * expected[1]
    command = [str(executable.resolve()), "--threads", str(threads),
               "--require-complete", *flags, str(n)]
    start = time.monotonic()
    proc = subprocess.run(command, capture_output=True, text=True, timeout=360)
    wall = time.monotonic() - start
    if proc.returncode:
        raise RuntimeError(f"{label}, case {case}, exit {proc.returncode}: "
                           f"{proc.stderr} {proc.stdout}")
    result = json.loads(proc.stdout)
    factors = sorted(int(factor["value"]) for factor in result["factors"])
    if factors != list(expected) or result["status"] not in (
        "complete_probable", "complete_proven"
    ):
        raise RuntimeError(f"{label}, case {case}: invalid factors")
    record = {"engine": label, "case": case, "threads": threads, "wall_s": wall,
              **result}
    print(json.dumps(record), flush=True)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--cases", type=int, default=1)
    parser.add_argument("--limit", type=float)
    parser.add_argument("--native-reference", type=Path)
    args = parser.parse_args()
    if not 1 <= args.threads <= 16 or args.cases < 1 or (
        args.limit is not None and args.limit <= 0
    ):
        parser.error("invalid thread count, case count, or time limit")

    timings = []
    for case in range(args.cases):
        expected = prime_pair(case)
        if args.native_reference:
            flags = ["--siqs-profile", "--sieve-positions", "1000000000000",
                     "--factor-base", "1500000", "--lp-multiplier", "64"]
            reference = measure(args.native_reference, args.threads, flags,
                                case, expected, "native_reference")
            current = measure(args.executable, args.threads, flags,
                              case, expected, "native_current")
            for key in ("sieve_positions", "relations"):
                if current[key] != reference[key]:
                    raise RuntimeError(f"native {key} changed on case {case}")
        else:
            current = measure(args.executable, args.threads, ["--c4-msiqs"],
                              case, expected, "msiqs")
            if not any(attempt["engine"] == "c4_msiqs" and attempt["hit"]
                       for attempt in current["controller"]["attempts"]):
                raise RuntimeError(f"msiqs did not supply the factor on case {case}")
        timings.append(current["wall_s"])

    print(json.dumps({"cases": len(timings), "median_s": statistics.median(timings),
                      "max_s": max(timings)}), flush=True)
    if args.limit is not None and max(timings) > args.limit:
        raise SystemExit(f"at least one case exceeded {args.limit:g} seconds")


if __name__ == "__main__":
    main()
