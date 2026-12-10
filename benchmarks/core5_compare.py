#!/usr/bin/env python3
"""Measure and verify the experimental Core V routes."""

import argparse
import json
import math
import random
import subprocess
import time
import uuid
from pathlib import Path

from sympy import nextprime

from core4_flint import large_pair


def primes(bits, case):
    if bits == 512:
        return large_pair(256, case)
    rng = random.Random(503194 + bits * 65536 + case)
    half = bits // 2
    while True:
        p, q = sorted(int(nextprime(rng.randrange(1 << (half - 1), 1 << half)))
                      for _ in range(2))
        if (p.bit_length() == q.bit_length() == half and
                (p * q).bit_length() == bits and q - p > 1 << (half - 8)):
            return p, q


def trial(engine, argv, factors, timeout, case):
    print(f"Starting {engine} on case {case}", flush=True)
    start = time.monotonic()
    record = {"engine": engine, "case": case, "bits": math.prod(factors).bit_length(),
              "n": str(math.prod(factors)), "threads": 4}
    try:
        proc = subprocess.run(argv, text=True, capture_output=True, timeout=timeout, check=True)
    except subprocess.TimeoutExpired:
        record.update(status="timeout", wall_s=time.monotonic() - start)
    else:
        record["wall_s"] = time.monotonic() - start
        result = json.loads(proc.stdout)
        if engine == "flint":
            returned = sorted(map(int, result["factors"]))
            complete = True
        else:
            returned = sorted(int(item["value"]) for item in result["factors"])
            complete = result["status"] in {"complete_proven", "complete_probable"}
            record["attempts"] = result["attempts"]
        if math.prod(returned) != math.prod(factors) or (complete and returned != list(factors)):
            raise RuntimeError(f"incorrect {engine} result")
        record["status"] = "complete" if complete else "unresolved"
    print(json.dumps(record), flush=True)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bits", type=int, choices=(288, 320, 512))
    parser.add_argument("case", type=int)
    parser.add_argument("--timeout", type=int, default=240)
    args = parser.parse_args()
    factors = primes(args.bits, args.case)
    n = str(math.prod(factors))
    base = ["./build/cafa-v", "--workdir", "gnfs-work", n]

    def flint():
        name = "cafa-flint-benchmark-" + uuid.uuid4().hex
        try:
            return trial("flint", ["docker", "run", "--rm", "--network=none",
                                  "--name", name, "--cpus=4", "cafa-flint-36", "4", n],
                         factors, args.timeout, args.case)
        finally:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=15)

    if args.bits == 512:
        first_budget = 40
        first = trial("core5_fresh", [*base, "--timeout", str(first_budget)],
                      factors, first_budget + 25, args.case)
        if first["status"] == "complete":
            core = first
        else:
            if not any(a.get("engine") == "core5_gnfs" and a.get("status") == "timeout"
                       for a in first.get("attempts", [])):
                raise RuntimeError("Core V did not exercise the GNFS route")
            core = trial("core5_resumed", [*base, "--timeout", str(args.timeout - first_budget)],
                         factors, args.timeout - first_budget + 25, args.case)
            if not any(a.get("engine") == "core5_gnfs" and a.get("resumed")
                       for a in core.get("attempts", [])):
                raise RuntimeError("Core V did not resume the saved snapshot")
        flint()
    else:
        if args.case % 2:
            reference = flint()
        core = trial("core5", [*base, "--timeout", str(args.timeout)],
                     factors, args.timeout + 25, args.case)
        if not args.case % 2:
            reference = flint()
        if core["status"] == reference["status"] == "complete":
            print(json.dumps({"flint_over_core5_wall": reference["wall_s"] / core["wall_s"]}))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        print(error.stderr, flush=True)
        raise
