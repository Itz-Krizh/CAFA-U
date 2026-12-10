#!/usr/bin/env python3
"""Verify that the installed release command selects its engines from the input."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from core4_balanced import prime_pair
from core4_flint import large_pair


executable = str(Path(sys.argv[1]).resolve())
has_msiqs = sys.argv[2] == "msiqs"


def factor(*args, stdin=None, timeout=420):
    run = subprocess.run([executable, *map(str, args)], input=stdin, text=True,
                         capture_output=True, check=True, timeout=timeout)
    return [json.loads(line) for line in run.stdout.splitlines()]


def check(record, expected, engine):
    assert record["status"] in ("complete_proven", "complete_probable"), record
    assert [int(factor["value"]) for factor in record["factors"]] == list(expected), record
    assert any(attempt["engine"] == engine and attempt["hit"]
               for attempt in record["controller"]["attempts"]), record
    print(f"{engine} factored a {int(record['n']).bit_length()}-bit input "
          f"in {record['elapsed_us'] / 1e6:.3f} seconds", flush=True)


native, other = factor(stdin="8051\n91\n", timeout=10)
assert native["status"] == other["status"] == "complete_proven"
assert native["controller"]["native_calls"] == other["controller"]["native_calls"] == 1
assert not native["controller"]["attempts"] and not other["controller"]["attempts"]
assert [int(item["value"]) for item in native["factors"]] == [83, 97]
assert [int(item["value"]) for item in other["factors"]] == [7, 13]

p, q = prime_pair(0)
n = p * q
check(factor(n)[0], (p, q), "c4_msiqs" if has_msiqs else "siqs")
limited = factor("--sieve-positions", 0, "--rho-steps", 0, n, timeout=10)[0]
assert limited["status"] == "unresolved", limited
assert limited["sieve_positions"] == limited["rho_steps"] == 0
assert all(attempt["engine"] != "c4_msiqs" for attempt in limited["controller"]["attempts"])

p, q = large_pair(52, 0)
check(factor(p * q, timeout=30)[0], (p, q), "c4_ecm")

with tempfile.TemporaryDirectory() as checkpoint:
    manual = factor("--checkpoint", checkpoint, 8051, timeout=10)[0]
    assert manual["status"] == "complete_proven"
    assert "controller" not in manual

print("PASS installed release controller, plain arguments and stdin, and explicit overrides")
