#!/usr/bin/env python3
"""Compare Core IV and FLINT on the same generated semiprime."""

import argparse
import json
import math
import random
import subprocess
import time
from pathlib import Path

from sympy import nextprime

from core4_balanced import prime_pair


def large_pair(small_bits, case):
    rng = random.Random(5120600 + 100 * small_bits + case)
    while True:
        p, q = sorted(
            int(nextprime(rng.randrange(1 << (bits - 1), 1 << bits)))
            for bits in (small_bits, 512 - small_bits)
        )
        if (p.bit_length(), q.bit_length()) != (small_bits, 512 - small_bits):
            continue
        if (p * q).bit_length() == 512 and q - p > 1 << 248:
            return p, q


def run(engine, command, expected, args):
    start = time.monotonic()
    record = {"engine": engine, "bits": args.bits,
              "small_factor_bits": expected[0].bit_length(), "case": args.case,
              "threads": args.threads, "round": args.round, "n": str(math.prod(expected))}
    try:
        process = subprocess.run(command, capture_output=True, text=True, timeout=args.timeout)
    except subprocess.TimeoutExpired:
        record.update(status="timeout", wall_s=time.monotonic() - start)
        print(json.dumps(record), flush=True)
        return record
    record["wall_s"] = time.monotonic() - start
    if process.returncode:
        raise RuntimeError(f"{engine} exited {process.returncode}: {process.stderr}")
    result = json.loads(process.stdout)
    if engine != "flint":
        values = sorted(int(factor["value"]) for factor in result["factors"])
        complete = result["status"] in ("complete_proven", "complete_probable")
        attempts = result["controller"]["attempts"]
        if args.bits == 256 and complete and not any(
            attempt["engine"] == "c4_msiqs" and attempt["hit"] for attempt in attempts
        ):
            raise RuntimeError("256-bit case bypassed the requested backend")
        record["attempts"] = attempts
    else:
        values = sorted(map(int, result["factors"]))
        complete = True
    if math.prod(values) != math.prod(expected) or (complete and values != list(expected)):
        raise RuntimeError(f"{engine} returned an invalid factorization")
    record.update(status="complete" if complete else "unresolved",
                  elapsed_us=result["elapsed_us"])
    print(json.dumps(record), flush=True)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core4", type=Path)
    parser.add_argument("flint", type=Path)
    parser.add_argument("--bits", type=int, choices=(256, 512), required=True)
    parser.add_argument("--small", type=int, choices=(44, 52, 60, 128, 256), required=True)
    parser.add_argument("--case", type=int, default=0)
    parser.add_argument("--baseline", type=Path, help="Optional v0.9.0 cafa for 512-bit comparisons")
    parser.add_argument("--round", type=int, default=0)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=150)
    args = parser.parse_args()
    if ((args.bits == 256 and args.small != 128) or
            (args.bits == 512 and args.small == 128) or
            not 1 <= args.threads <= 16 or args.case < 0 or args.timeout <= 0):
        parser.error("invalid factor width, case index, thread count, or timeout")
    expected = prime_pair(args.case) if args.bits == 256 else large_pair(args.small, args.case)
    n = str(math.prod(expected))
    threads = str(args.threads)
    core4_command = [str(args.core4.resolve()), "--threads", threads]
    if args.bits == 256:
        core4_command.append("--c4-msiqs")
    engines = [("core4", [*core4_command, n]),
               ("flint", [str(args.flint.resolve()), threads, n])]
    if args.baseline:
        if args.bits != 512:
            parser.error("--baseline requires 512-bit inputs")
        engines.append(("core4_baseline", [str(args.baseline.resolve()), "--threads", threads, n]))
    shift = (args.case + args.round) % len(engines)
    engines = engines[shift:] + engines[:shift]
    results = {name: run(name, command, expected, args) for name, command in engines}
    if all(result["status"] == "complete" for result in results.values()):
        print(json.dumps({"flint_over_core4_wall": results["flint"]["wall_s"] /
                          results["core4"]["wall_s"]}), flush=True)


if __name__ == "__main__":
    main()
