#!/usr/bin/env python3
"""Compare CADO-NFS and FLINT on synthetic balanced semiprimes."""

import argparse
import json
import math
import random
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

from sympy import nextprime

from core4_flint import large_pair


def balanced_pair(bits):
    if bits == 512:
        return large_pair(256, 0)
    rng = random.Random(51232006)
    size = bits // 2
    while True:
        p, q = sorted(
            int(nextprime(rng.randrange(1 << (size - 1), 1 << size)))
            for _ in range(2)
        )
        if (p.bit_length() == q.bit_length() == size and
                (p * q).bit_length() == bits and q - p > (1 << (size - 8))):
            return p, q


def trial(engine, options, expected, timeout, workdir):
    n = math.prod(expected)
    token = uuid.uuid4().hex
    name = f"cafa-gnfs-{token}"
    command = ["docker", "run", "--rm", "--network=none", "--cpus=4",
               "--memory=8g", "--name", name, *options]
    result = {"engine": engine, "bits": n.bit_length(), "n": str(n), "threads": 4}
    print(f"Starting {engine} on {n.bit_length()} bits", flush=True)
    start = time.monotonic()
    try:
        p = subprocess.run(command, text=True, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        result.update(status="timeout", wall_s=time.monotonic() - start)
        details = error.stderr or b""
        if isinstance(details, bytes):
            details = details.decode(errors="replace")
    else:
        result["wall_s"] = time.monotonic() - start
        details = p.stderr
        if p.returncode:
            result.update(status="engine_error", exit_code=p.returncode)
        else:
            if engine == "flint":
                factors = sorted(map(int, json.loads(p.stdout)["factors"]))
            else:
                factors = sorted(map(int, p.stdout.strip().splitlines()[-1].split()))
            if factors != list(expected):
                raise RuntimeError(f"{engine} returned an unexpected factorization")
            result["status"] = "complete"
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=15)
    tail = details.splitlines()[-16:]
    if tail:
        result["diagnostics_tail"] = tail
    if workdir:
        snapshots = sorted(workdir.glob("*.parameters_snapshot.*"))
        result["snapshots"] = [p.name for p in snapshots]
    print(json.dumps(result), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bits", required=True, type=int, choices=[320, 512])
    parser.add_argument("--cado-image", required=True)
    parser.add_argument("--flint-image", required=True)
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("timeout must be positive")
    factors = balanced_pair(args.bits)
    n = str(math.prod(factors))
    with tempfile.TemporaryDirectory(prefix="cado-512-") as directory:
        workdir = Path(directory).resolve()
        cado = trial("gnfs", ["-v", f"{workdir}:/work", args.cado_image,
                              "cado-nfs.py", n, "-t", "4", "workdir=/work"],
                     factors, args.timeout, workdir)
    flint = trial("flint", [args.flint_image, "4", n], factors, args.timeout, None)
    if "engine_error" in (cado["status"], flint["status"]):
        raise SystemExit(1)
    if cado["status"] == flint["status"] == "complete":
        print(json.dumps({"flint_over_gnfs_wall": flint["wall_s"] / cado["wall_s"]}))


if __name__ == "__main__":
    main()
