#!/usr/bin/env python3
"""Bounded Core IV ECM regression checks (no third-party Python modules)."""
import json
import math
import subprocess
import sys

exe = sys.argv[1]
p = 4294967291
q = 6864797660130609714981900799081393217269435300143305409394463459185543183397656052122559640661454554977296311391480858037121987999716643812574028291238515137
# Mersenne primes bypass ECM because base 2 has tiny multiplicative order.
p_large = 170141183460469231731687303716007562651
exponent = math.lcm(*range(1, 1001))
assert math.gcd(pow(2, exponent, p*q) - 1, p*q) == 1
assert math.gcd(pow(2, exponent, p_large*q) - 1, p_large*q) == 1

def run(n, *args):
    output = subprocess.check_output([exe, "--rho-steps", "0", *args, str(n)],
                                     text=True, timeout=120)
    row = json.loads(output)
    factors = [int(f["value"]) for f in row["factors"]]
    assert all(1 < x <= n and n % x == 0 for x in factors)
    assert math.prod(factors) == n
    t = row["core4"]
    assert t["curves_started"] == t["curves_completed"] + t["curves_cancelled"]
    attempts = [a for a in row["controller"]["attempts"] if a["engine"] == "c4_ecm"]
    assert t["campaigns"] == len(attempts)
    assert t["curves_started"] + t["curves_skipped"] == sum(a["budget"] for a in attempts)
    return row, sorted(factors)

for threads in (1, 4):
    row, factors = run(p*q, "--threads", str(threads), "--c4-stages", "1",
                       "--c4-curves", "32", "--require-complete")
    assert row["core4"]["campaigns"] >= 1, "fixture bypassed ECM"
    assert factors == sorted([p, q])
    assert row["status"] in ("complete_proven", "complete_probable")
    assert row["core4"]["stage_curve_budgets"] == [32, 32, 32]
    if threads == 1:
        assert row["core4"]["curves_cancelled"] == 0

args = ("--threads", "1", "--c4-stages", "1", "--c4-curves", "1")
row, factors = run(p_large*q, *args)
assert row["core4"]["campaigns"] >= 1
assert row["core4"]["curves_started"] == 1
assert row["core4"]["stage2_pairs"] > 0, "fixture did not reach stage two"
fast, fast_factors = run(p_large*q, *args, "--c4-stage2-reuse")
assert fast["core4"]["stage2_reuse"] is True
assert fast_factors == factors
assert fast["status"] == row["status"]
for key in ("stage2_pairs", "stage2_success", "curve_ops", "curves_completed"):
    assert fast["core4"][key] == row["core4"][key], key

for mode in (("--c4-stage1-reuse",), ("--c4-stage1-reuse", "--c4-stage2-reuse")):
    trial, trial_factors = run(p_large*q, *args, *mode)
    assert trial["core4"]["stage1_reuse"] is True
    assert trial_factors == factors
    assert trial["status"] == row["status"]
    for key in ("stage2_pairs", "stage2_success", "curve_ops", "curves_completed"):
        assert trial["core4"][key] == row["core4"][key], key
    hit, hit_factors = run(p*q, "--threads", "1", "--c4-stages", "1",
                           "--c4-curves", "32", "--require-complete", *mode)
    assert hit_factors == sorted([p, q])
    assert hit["core4"]["campaigns"] >= 1

row, _ = run(8051, "--c4-deep")
assert row["core4"]["stage_curve_budgets"] == [64, 128, 256]
assert row["core4"]["campaigns"] == 0
row, _ = run(8051, "--c4-deep", "--c4-curves", "7")
assert row["core4"]["stage_curve_budgets"] == [7, 7, 7]
print("Core IV ECM regression checks passed")
