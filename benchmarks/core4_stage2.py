#!/usr/bin/env python3
"""Paired, deterministic Core IV ECM arithmetic experiment.

Uses balanced synthetic inputs to avoid easy-factor bias. This is a
bounded ECM throughput benchmark, NOT a balanced factorization claim.
"""
import argparse
import json
import math
import random
import statistics
import subprocess
import time
from pathlib import Path
import sympy as sp

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--build", default="build")
p.add_argument("--experiment", choices=["stage1","stage2","both"], default="stage2")
p.add_argument("--bits", type=int, nargs="+", default=[320, 512, 768, 1024])
p.add_argument("--seeds", type=int, default=3)
p.add_argument("--threads", type=int, default=1)
p.add_argument("--curves", type=int, default=4)
p.add_argument("--timeout", type=float, default=120)
a = p.parse_args()
if not 1 <= a.threads <= 16 or not 1 <= a.curves <= 256 or not 1 <= a.seeds <= 100 or a.timeout <= 0 or any(b < 257 or b > 4096 for b in a.bits):
    p.error("invalid benchmark bounds")
exe = str((Path(a.build)/"cafa-c4").resolve())
exponent = math.lcm(*range(1, 1001))

def prime(rng, bits):
    while True:
        v = int(sp.nextprime(rng.randrange(1 << (bits-1), 1 << bits)))
        if v.bit_length() == bits:
            return v

def fixture(bits, seed):
    rng = random.Random(420026 + 1009*bits + seed)
    while True:
        x, y = prime(rng, bits//2), prime(rng, bits-bits//2)
        n = x*y
        if x != y and n.bit_length() == bits and math.gcd(pow(2, exponent, n)-1, n) == 1:
            return n, sorted([x,y])

def run(n, expected, reuse, bits, seed):
    cmd = [exe, "--rho-steps", "0", "--c4-stages", "1", "--c4-curves", str(a.curves), "--threads", str(a.threads)]
    if reuse:
        if a.experiment in ("stage1", "both"):
            cmd.append("--c4-stage1-reuse")
        if a.experiment in ("stage2", "both"):
            cmd.append("--c4-stage2-reuse")
    start = time.monotonic()
    record = {"bits": bits, "seed": seed, "n": str(n), "threads": a.threads, "curves": a.curves, "reuse": reuse, "experiment": a.experiment}
    try:
        out = subprocess.run([*cmd, str(n)], capture_output=True, text=True, timeout=a.timeout, check=True)
        row = json.loads(out.stdout)
        factors = sorted(int(f["value"]) for f in row["factors"])
        if math.prod(factors) != n or any(f <= 1 or n % f for f in factors):
            raise RuntimeError("incorrect reconstruction")
        if row["status"].startswith("complete_") and factors != expected:
            raise RuntimeError("incorrect complete result")
        t = row["core4"]
        if (t["stage1_reuse"] != (reuse and a.experiment in ("stage1", "both")) or
                t["stage2_reuse"] != (reuse and a.experiment in ("stage2", "both")) or t["campaigns"] == 0):
            raise RuntimeError("benchmark did not enter requested ECM path")
        if t["curves_started"] != t["curves_completed"] + t["curves_cancelled"]:
            raise RuntimeError("curve accounting mismatch")
        record.update(status=row["status"], factors=list(map(str, factors)), core4=t,
                      engine_us=row["elapsed_us"], campaign_pairs_per_s=t["stage2_pairs"]*1e9/t["ecm_ns"] if t["ecm_ns"] else None)
    except subprocess.TimeoutExpired:
        record.update(status="timeout")
    except (subprocess.CalledProcessError, ValueError, KeyError, RuntimeError) as e:
        record.update(status="error", error=str(e))
    record["wall_s"] = time.monotonic()-start
    print(json.dumps(record), flush=True)
    return record

failed = False
for bits in a.bits:
    ratios = []
    comparable = 0
    for seed in range(a.seeds):
        n, expected = fixture(bits, seed)
        results = {}
        for reuse in ([False, True] if seed % 2 == 0 else [True, False]):
            results[reuse] = run(n, expected, reuse, bits, seed)
        base, fast = results[False], results[True]
        if "error" in (base["status"], fast["status"]):
            failed = True
        if "core4" not in base or "core4" not in fast:
            continue
        b, f = base["core4"], fast["core4"]
        # Parallel early stops can change which curves are completed.
        same_work = all(b[k] == f[k] for k in ("stage2_pairs","curve_ops","curves_completed","curves_cancelled","curves_started"))
        if a.threads == 1 and (not same_work or base["factors"] != fast["factors"] or base["status"] != fast["status"]):
            print(json.dumps({"error":"serial A/B mismatch","bits":bits,"seed":seed}), flush=True)
            failed = True
        if same_work and b["stage2_pairs"] > 0 and f["ecm_ns"] > 0:
            comparable += 1
            ratios.append(b["ecm_ns"]/f["ecm_ns"])
    print(json.dumps({"summary":a.experiment+"_reuse","bits":bits,"seeds":a.seeds,"comparable":comparable,"median_campaign_speedup":statistics.median(ratios) if ratios else None}), flush=True)
sys_exit = 1 if failed else 0
raise SystemExit(sys_exit)
