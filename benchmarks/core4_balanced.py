#!/usr/bin/env python3
"""Seeded balanced semiprime comparison with exact verification.

A timeout or unresolved input is never counted as a completed factorization.
Explicit budgets are intentionally experimental, not performance guarantees.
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

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--build",default="build")
p.add_argument("--bits",type=int,nargs="+",default=[256,272,288,320])
p.add_argument("--seeds",type=int,default=3)
p.add_argument("--threads",type=int,default=4)
p.add_argument("--timeout",type=float,default=180)
p.add_argument("--positions",type=int,default=20000000000)
p.add_argument("--bound",type=int,default=1500000)
p.add_argument("--require-all",action="store_true",help="Exit nonzero unless every selected run completes.")
p.add_argument("--ecm-ms",type=int,default=2000)
p.add_argument("--probe",type=int,default=16)
p.add_argument("--pilot-positions",type=int,default=500000000)
p.add_argument("--simd-prime",type=int,default=19)
p.add_argument("--cache-inner",type=int,default=4096)
p.add_argument("--cache-small",type=int,default=1024)
p.add_argument("--check-simd-equivalence",action="store_true",help="Compare bounded collection counters with scalar; use a non-completing small position budget.")
p.add_argument("--configs",nargs="+",choices=["legacy","balanced","larger-family","wider-sieve","fixed-probe","adaptive","tuned-base","simd-avx2","simd-avx512","simd-auto","cache-first"],default=["balanced","larger-family","wider-sieve"])
a=p.parse_args()
if not (all(240<=b<=320 for b in a.bits) and 1<=a.seeds<=100 and 1<=a.threads<=16 and 0<a.positions<=10**12 and 1000<=a.bound<=3000000 and a.timeout>0 and 0<=a.ecm_ms<=3600000 and 0<=a.probe<=64 and 1048576<=a.pilot_positions<=10**10 and 2<=a.simd_prime<=31 and 1024<=a.cache_inner<=32768 and not (a.cache_inner&(a.cache_inner-1)) and 31<=a.cache_small<=16384):
    p.error("invalid benchmark bounds")
if a.check_simd_equivalence and ("balanced" not in a.configs or not any(k.startswith("simd-") or k=="cache-first" for k in a.configs)):
    p.error("equivalence check needs balanced and a SIMD or cache-first configuration")
exe=str((Path(a.build)/"cafa-c4").resolve())
exp=math.lcm(*range(1,1001))
def prime(rng,b):
    while True:
        v=int(sp.nextprime(rng.randrange(1<<(b-1),1<<b)))
        if v.bit_length()==b:return v
def fixture(b,seed):
    rng=random.Random(432026+b*100003+seed)
    while True:
        x,y=prime(rng,b//2),prime(rng,b-b//2)
        n=x*y
        if n.bit_length()==b and abs(x-y).bit_length()>=b//2-4 and math.gcd(pow(2,exp,n)-1,n)==1:
            return n,sorted([x,y])
def options(config):
    if config=="legacy":return ["--c4-sieve","--c4-stages","1"]
    if config=="cache-first":return ["--c4-balanced","--c4-probe","0","--c4-cache-sieve","--c4-cache-inner",str(a.cache_inner),"--c4-cache-small",str(a.cache_small)]
    if config.startswith("simd-"):return ["--c4-balanced","--c4-probe","0","--c4-simd",config[5:],"--c4-simd-prime",str(a.simd_prime)]
    if config=="tuned-base":return ["--c4-tune-base","--c4-probe","0","--c4-pilot-positions",str(a.pilot_positions)]
    if config=="adaptive":return ["--c4-adaptive","--c4-probe",str(a.probe),"--c4-total-curves",str(a.probe),"--c4-ecm-ms",str(a.ecm_ms)]
    if config=="fixed-probe":return ["--c4-smart","--c4-probe",str(a.probe),"--c4-total-curves",str(a.probe)]
    opts=["--c4-balanced","--c4-probe","0"]
    if config=="larger-family":opts+=["--c4-poly-prime","4000"]
    if config=="wider-sieve":opts+=["--sieve-half","131072","--c4-poly-prime","8000"]
    return opts
bad=False
incomplete=False
for bits in a.bits:
    rows={k:[] for k in a.configs}
    for seed in range(a.seeds):
        n,expected=fixture(bits,seed)
        configs=a.configs[seed%len(a.configs):]+a.configs[:seed%len(a.configs)]
        for cfg in configs:
            rec={"bits":bits,"seed":seed,"config":cfg,"n":str(n),"threads":a.threads,"bound":a.bound,"position_budget":a.positions}
            cmd=[exe,"--threads",str(a.threads),"--rho-steps","0","--factor-base",str(a.bound),"--sieve-positions",str(a.positions),"--siqs-profile",*options(cfg),str(n)]
            start=time.monotonic()
            try:
                out=subprocess.run(cmd,capture_output=True,text=True,timeout=a.timeout,check=True)
                row=json.loads(out.stdout)
                vals=sorted(int(f["value"]) for f in row["factors"])
                if math.prod(vals)!=n or any(x<=1 or n%x for x in vals):
                    raise RuntimeError("invalid factor reconstruction")
                complete=row["status"] in ("complete_probable","complete_proven")
                if complete and vals!=expected:raise RuntimeError("wrong complete factorization")
                events=row["controller"]["attempts"]
                if cfg!="legacy" and not any(e["engine"]=="c4_balanced_siqs" and e["bits"]==bits for e in events):
                    raise RuntimeError("new balanced path not exercised")
                if cfg=="tuned-base":
                    t=row["core4"]
                    if not t["tune_base"] or not 1000<=t["tune_selected_bound"]<=a.bound:
                        raise RuntimeError("invalid selected factor-base")
                    if row["sieve_positions"]>a.positions or t["tune_spent_positions"]>a.positions//10:
                        raise RuntimeError("tuning exceeded shared position budget")
                    pilots=[e for e in events if e["engine"]=="c4_base_pilot"]
                    if len(pilots)!=t["tune_trials"] or sum(e["positions"] for e in pilots)!=t["tune_spent_positions"]:
                        raise RuntimeError("pilot accounting mismatch")
                rec.update(status=row["status"],elapsed_us=row["elapsed_us"],positions=row["sieve_positions"],relations=row["relations"],attempts=events,core4=row["core4"],siqs_profile=row.get("siqs_profile"),core3_math=row.get("core3_math"))
            except subprocess.TimeoutExpired:
                rec.update(status="timeout")
            except (subprocess.CalledProcessError,ValueError,KeyError,RuntimeError) as e:
                bad=True
                rec.update(status="error",error=str(e))
            rec["wall_s"]=time.monotonic()-start
            rows[cfg].append(rec)
            print(json.dumps(rec),flush=True)
    if a.check_simd_equivalence:
        for cfg,rs in rows.items():
            if not (cfg.startswith("simd-") or cfg=="cache-first"):continue
            for base,vector in zip(rows["balanced"],rs):
                fields=("status","positions","relations")
                ok=all(base.get(k)==vector.get(k) for k in fields) and base.get("status")=="unresolved" and base.get("core3_math",{}).get("candidates")==vector.get("core3_math",{}).get("candidates")
                bad |= not ok
                print(json.dumps({"summary":"simd_equivalence","bits":bits,"seed":base["seed"],"config":cfg,"equal":ok,"selected":vector.get("core4",{}).get("simd_selected"),"cache_sieve":vector.get("core4",{}).get("cache_sieve")}),flush=True)
    for cfg,rs in rows.items():
        ok=[x for x in rs if x["status"] in ("complete_probable","complete_proven")]
        incomplete |= len(ok)!=len(rs)
        print(json.dumps({"summary":"balanced_siqs","bits":bits,"config":cfg,"seeds":len(rs),"completed":len(ok),"timeouts":sum(x["status"]=="timeout" for x in rs),"unresolved":sum(x["status"]=="unresolved" for x in rs),"errors":sum(x["status"]=="error" for x in rs),"median_completed_s":statistics.median(x["wall_s"] for x in ok) if ok else None,"all_completed":len(ok)==len(rs)}),flush=True)
raise SystemExit(1 if bad or (a.require_all and incomplete) else 0)
