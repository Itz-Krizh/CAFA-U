#!/usr/bin/env python3
"""Generate blinded balanced inputs and time cold native SIQS factorization."""

import argparse
import ctypes
from ctypes.util import find_library
import hashlib
import json
from pathlib import Path
import platform
import re
import secrets
import ssl
import subprocess
import sys
import time


def strong_probable_prime(n, base):
    d = n - 1
    s = (d & -d).bit_length() - 1
    residue = pow(base, d >> s, n)
    if residue in (1, n - 1):
        return True
    for _ in range(s - 1):
        residue = residue * residue % n
        if residue == n - 1:
            return True
    return False


def random_prime(bits):
    while True:
        n = secrets.randbits(bits) | (1 << (bits - 1)) | 1
        if n % 3 and n % 5 and all(strong_probable_prime(n, secrets.randbelow(n - 3) + 2)
                                   for _ in range(32)):
            return n


class PrimeVerifier:
    """Use OpenSSL independently of Python's generator and the factoring engine."""

    def __init__(self):
        library = (str(Path(sys.base_prefix) / "DLLs" / "libcrypto-3.dll")
                   if sys.platform == "win32" else find_library("crypto"))
        if not library:
            raise RuntimeError("an OpenSSL 3 libcrypto installation is required")
        self.lib = ctypes.CDLL(library)
        ptr = ctypes.c_void_p
        self.lib.BN_bin2bn.argtypes = [ctypes.c_char_p, ctypes.c_int, ptr]
        self.lib.BN_bin2bn.restype = ptr
        self.lib.BN_check_prime.argtypes = [ptr, ptr, ptr]
        self.lib.BN_check_prime.restype = ctypes.c_int
        self.lib.BN_free.argtypes = [ptr]
        self.lib.BN_free.restype = None

    def prime(self, value):
        data = value.to_bytes((value.bit_length() + 7) // 8, "big")
        number = self.lib.BN_bin2bn(data, len(data), None)
        if not number:
            raise RuntimeError("OpenSSL could not allocate the integer")
        try:
            return self.lib.BN_check_prime(number, None, None) == 1
        finally:
            self.lib.BN_free(number)


def generate(directory):
    directory.mkdir()
    verifier = PrimeVerifier()
    for label in ("development", "holdout"):
        while True:
            p, q = random_prime(160), random_prime(160)
            n = p * q
            if p != q and n.bit_length() == 320 and verifier.prime(p) and verifier.prime(q):
                break
        (directory / f"{label}.txt").write_text(f"{n}\n", encoding="ascii")


def engine_factors(stdout, n):
    for line in stdout.splitlines():
        match = re.fullmatch(rf"{n}:\s+([0-9]+)\s+([0-9]+)\s*", line)
        if match:
            return sorted(map(int, match.groups()))
    return []


def verify_factors(n, factors):
    if (len(factors) != 2 or factors[0] * factors[1] != n or factors[0] == factors[1]
            or any(p.bit_length() != 160 for p in factors)):
        return False
    verifier = PrimeVerifier()
    return all(verifier.prime(p) for p in factors)


def run(args):
    started = time.perf_counter()
    n = int(args.input.read_text(encoding="ascii").strip())
    if n < 0 or n.bit_length() != 320 or n % 2 == 0:
        raise ValueError("the benchmark input must be an odd 320-bit integer")
    executable = args.program.resolve(strict=True)
    directory = args.output.resolve()
    directory.mkdir()
    argv = [str(executable), "-t", str(args.threads), "-vv"]
    if args.mode != "default":
        argv.append(f"--{args.mode}")
    argv.append(str(n))
    with executable.open("rb") as binary:
        engine_hash = hashlib.file_digest(binary, "sha256").hexdigest()
    print(json.dumps({"mode": args.mode, "threads": args.threads, "n": str(n),
                      "budget_s": args.seconds, "status": "started"}), flush=True)
    status = "error"
    factors = []
    returncode = None
    with (directory / "engine.log").open("wb") as log:
        process = subprocess.Popen(argv, cwd=directory, stdout=log, stderr=subprocess.STDOUT)
        try:
            returncode = process.wait(timeout=max(0, args.seconds - (time.perf_counter() - started)))
        except subprocess.TimeoutExpired:
            process.kill()
            returncode = process.wait()
            status = "timeout"
    finished_engine = time.perf_counter()
    if returncode == 0 and status != "timeout":
        status = "unverified"
        factors = engine_factors((directory / "engine.log").read_text(errors="replace"), n)
        if verify_factors(n, factors):
            status = "verified"
    elapsed = time.perf_counter() - started
    result = {"n": str(n), "input": args.input.name, "engine": "msiqs", "sha256": engine_hash,
              "mode": args.mode, "threads": args.threads, "budget_s": args.seconds,
              "platform": platform.platform(), "returncode": returncode, "status": status,
              "engine_wall_s": finished_engine - started, "verified_wall_s": elapsed,
              "primality_checker": ssl.OPENSSL_VERSION, "factors": [str(p) for p in factors],
              "sub100": status == "verified" and elapsed < 100}
    (directory / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("generate")
    create.add_argument("directory", type=Path)
    bench = commands.add_parser("msiqs")
    bench.add_argument("program", type=Path)
    bench.add_argument("input", type=Path)
    bench.add_argument("output", type=Path)
    bench.add_argument("--mode", choices=("default", "2lp", "3lp"), default="default")
    bench.add_argument("--threads", type=int, default=8)
    bench.add_argument("--seconds", type=float, default=100)
    args = parser.parse_args()
    if args.command == "generate":
        generate(args.directory)
    elif args.threads < 1 or not 0 < args.seconds < float("inf"):
        parser.error("threads and seconds must be positive and the time budget must be finite")
    else:
        run(args)


if __name__ == "__main__":
    main()
