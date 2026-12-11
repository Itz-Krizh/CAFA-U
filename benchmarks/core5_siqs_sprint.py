#!/usr/bin/env python3
"""Compare SIQS implementations on the fixed balanced 320-bit Core V input."""

import argparse
import json
import re
import subprocess
import time

P = 1074404844403618627088879104213264291842192485563
Q = 1321616555791087596700543678076785041698715772001
N = P * Q


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=("msiqs", "yafu"))
    parser.add_argument("program")
    parser.add_argument("--mode", choices=("default", "2lp", "3lp"), default="default")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=360)
    args = parser.parse_args()
    if args.threads <= 0 or args.timeout <= 0:
        parser.error("threads and timeout must be positive")

    expression = None
    if args.engine == "msiqs":
        command = [args.program, "-t", str(args.threads), "-vv"]
        options = {"default": [], "2lp": ["--2lp"], "3lp": ["--3lp"]}
        command += [*options[args.mode], str(N)]
    else:
        options = {"default": [], "2lp": ["-forceDLP"], "3lp": ["-forceTLP"]}
        command = [args.program, "-threads", str(args.threads), *options[args.mode]]
        expression = f"siqs({N})\n".encode()

    start = time.monotonic()
    try:
        process = subprocess.run(command, input=expression, capture_output=True, timeout=args.timeout)
    except subprocess.TimeoutExpired as error:
        stdout, stderr = error.stdout or b"", error.stderr or b""
        status = "timeout"
    else:
        stdout, stderr = process.stdout, process.stderr
        status = "complete" if process.returncode == 0 else "error"
    wall_s = time.monotonic() - start
    decimals = set(re.findall(rb"(?<![0-9])[0-9]{48,49}(?![0-9])", stdout))
    verified = status == "complete" and {str(P).encode(), str(Q).encode()} <= decimals
    if status == "complete" and not verified:
        status = "unverified"
    for output in (stdout, stderr):
        print("\n".join(output.decode(errors="replace").splitlines()[-30:]))
    result = {"engine": args.engine, "mode": args.mode, "threads": args.threads,
              "bits": N.bit_length(), "n": str(N), "wall_s": wall_s, "status": status,
              "verified": verified, "under_100_s": verified and wall_s < 100}
    print(json.dumps(result), flush=True)
    if status in ("error", "unverified"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
