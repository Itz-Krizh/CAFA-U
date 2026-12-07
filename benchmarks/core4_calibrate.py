#!/usr/bin/env python3
"""Measure conditional ECM tier hit rates on seeded synthetic composites.

This measures extraction, not complete balanced factorization. Each
attempt is conditional on earlier tiers having failed on that modulus.
Wilson intervals describe sampling uncertainty only, not a universal ECM
probability model. Timeouts are censored and never treated as failures.
"""
import argparse
import json
import math
import random
import statistics
import subprocess
from pathlib import Path
import sympy as sp

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--build", default="build")
p.add_argument("--bits", type=int, default=320)
p.add_argument("--factor-bits", type=int, nargs="+", default=[40,48,56,64])
p.add_argument("--seeds", type=int, default=10)
p.add_argument("--threads", type=int, default=4)
p.add_argument("--curves", type=int, default=16)
p.add_argument("--stages", type=int, default=3)
p.add_argument("--timeout", type=float, default=120)
p.add_argument("--reuse", action="store_true")
a = p.parse_args()
if not (257 <= a.bits <= 4096 and 1 <= a.threads <= 16 and 1 <= a.curves <= 256 and 1 <= a.stages <= 3 and 1 <= a.seeds <= 1000 and a.timeout > 0 and all(16 <= b < a.bits//2 for b in a.factor_bits)):
    p.error("invalid calibration bounds")
exe = str((Path(a.build)/"cafa-c4").resolve())
exp = math.lcm(*range(1,1001))

def prime(rng, bits):
    while True:
        v = int(sp.nextprime(rng.randrange(1<<(bits-1),1<<bits)))
        if v.bit_length() == bits:
            return v

def fixture(b,seed):
    rng = random.Random(4212026 + a.bits*1000003 + b*1009 + seed)
    while True:
        x,y = prime(rng,b),prime(rng,a.bits-b)
        n=x*y
        if n.bit_length()==a.bits and math.gcd(pow(2,exp,n)-1,n)==1:
            return n,sorted([x,y])

def interval(h,n):
    if not n:
        return None
    z=1.95996398454
    ph=h/n
    center=(ph+z*z/(2*n))/(1+z*z/n)
    radius=z*math.sqrt(ph*(1-ph)/n+z*z/(4*n*n))/(1+z*z/n)
    return [max(0.,center-radius),min(1.,center+radius)]

bad=False
for b in a.factor_bits:
    observations=[[] for _ in range(a.stages)]
    censored=0
    bypassed=0
    for seed in range(a.seeds):
        n,expected=fixture(b,seed)
        args=[exe,"--rho-steps","0","--threads",str(a.threads),"--c4-curves",str(a.curves),"--c4-stages",str(a.stages)]
        if a.reuse:
            args+=["--c4-stage1-reuse","--c4-stage2-reuse"]
        rec={"bits":a.bits,"factor_bits":b,"seed":seed,"n":str(n)}
        try:
            out=subprocess.run([*args,str(n)],capture_output=True,text=True,timeout=a.timeout,check=True)
            row=json.loads(out.stdout)
            factors=sorted(int(f["value"]) for f in row["factors"])
            if math.prod(factors)!=n or any(x<=1 or n%x for x in factors):
                raise RuntimeError("invalid factor reconstruction")
            if row["status"].startswith("complete_") and factors!=expected:
                raise RuntimeError("incorrect complete result")
            events=[e for e in row["controller"]["attempts"] if e["engine"]=="c4_ecm" and e["bits"]==a.bits]
            if not events:
                bypassed+=1
            for i,e in enumerate(events):
                if i>=a.stages or e["factor_base"]!=[10000,50000,250000][i] or e["budget"]!=a.curves:
                    raise RuntimeError("unexpected tier sequence")
                observations[i].append((bool(e["hit"]),e["elapsed_us"]/1e6))
            rec.update(status=row["status"],attempts=events)
        except subprocess.TimeoutExpired:
            censored+=1
            rec.update(status="timeout")
        except (ValueError,KeyError,RuntimeError,subprocess.CalledProcessError) as e:
            bad=True
            rec.update(status="error",error=str(e))
        print(json.dumps(rec),flush=True)
    for i,obs in enumerate(observations):
        hits=sum(hit for hit,_ in obs)
        count=len(obs)
        print(json.dumps({"summary":"conditional_tier_calibration","bits":a.bits,"factor_bits":b,"tier":i+1,"curves":a.curves,"threads":a.threads,"seeds":a.seeds,"observed":count,"hits":hits,"conditional_hit_rate":hits/count if count else None,"wilson_95":interval(hits,count),"median_s":statistics.median(t for _,t in obs) if obs else None,"timeout_inputs":censored,"preprocessing_bypasses":bypassed,"reuse":a.reuse}),flush=True)
raise SystemExit(1 if bad else 0)
