#!/usr/bin/env python3
"""CARC offline calibration: full solves, successive screening, held-out validation.

No pilot extrapolation, no automatic change to engine defaults. JSONL retains
every run, including timeouts, unresolved inputs and errors. Only complete
factorizations verified against independently generated primes count as wins.
"""
import argparse
import hashlib
import json
import math
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path
import sympy as sp


@dataclass(frozen=True)
class Config:
    bound: int = 1500000
    half: int = 65536
    lp: int = 32
    poly: int = 8000
    bias: int = 0
    effort: int = 256
    wheel: int = 7
    family: int = 8

    def flags(self):
        out = ["--factor-base", str(self.bound), "--sieve-half", str(self.half),
               "--lp-multiplier", str(self.lp), "--c4-poly-prime", str(self.poly),
               "--dlp-effort", str(self.effort), "--wheel-prime", str(self.wheel),
               "--family-trials", str(self.family)]
        if self.bias:
            out += ["--sieve-tighten" if self.bias < 0 else "--sieve-slack", str(abs(self.bias))]
        return out


BASE = Config()
def design(count, seed):
    # Structured one-at-a-time changes first; randomized interactions follow.
    pool = [replace(BASE, bound=x) for x in (500000, 750000, 1000000, 2000000)]
    pool += [replace(BASE, half=x) for x in (32768, 131072, 262144)]
    pool += [replace(BASE, lp=x) for x in (16, 64, 96)]
    pool += [replace(BASE, poly=x) for x in (4000, 16000)]
    pool += [replace(BASE, bias=x) for x in (-2, -4, 2)]
    pool += [replace(BASE, effort=x) for x in (128, 512)]
    pool += [replace(BASE, wheel=11), replace(BASE, family=16)]
    # Interleave dimensions so a small budget is not entirely spent on bounds.
    first = [pool[i] for i in (1, 5, 8, 10, 12, 15, 17, 2)]
    rest = [c for c in pool if c not in first]
    rng = random.Random(seed)
    rng.shuffle(rest)
    mixed = [replace(BASE,bound=1000000,half=131072,lp=64),
             replace(BASE,bound=750000,poly=4000,lp=64,bias=-2),
             replace(BASE,bound=1000000,half=32768,poly=4000,effort=128)]
    result = [BASE] + first + mixed + rest
    while len(result) < count:
        c = Config(rng.choice([500000,750000,1000000,1500000,2000000]),
                   rng.choice([32768,65536,131072,262144]),
                   rng.choice([16,32,64,96]), rng.choice([4000,8000,16000]),
                   rng.choice([-4,-2,0,2]), rng.choice([128,256,512]),
                   rng.choice([7,11]), rng.choice([8,16]))
        if c not in result:
            result.append(c)
    return result[:count]


def fixture(bits, seed):
    rng = random.Random(seed)
    exponent = math.lcm(*range(1,1001))
    def prime(b):
        while True:
            p = int(sp.nextprime(rng.randrange(1<<(b-1), 1<<b)))
            if p.bit_length() == b:
                return p
    while True:
        p, q = prime(bits//2), prime(bits-bits//2)
        n = p*q
        if n.bit_length() == bits and abs(p-q).bit_length() >= bits//2-4 and math.gcd(pow(2, exponent, n)-1, n)==1:
            return n, sorted([p,q])


def completed(row):
    return row["status"] in ("complete_probable", "complete_proven")


def score(rows, base_rows):
    # Every training seed is matched to its scalar control. Incomplete
    # candidates cannot win by spending less time on failed searches.
    by_seed = {r["seed"]: r for r in base_rows}
    pairs = [(r, by_seed.get(r["seed"])) for r in rows]
    ratios = [r["wall_s"]/b["wall_s"] for r,b in pairs if b and completed(r) and completed(b)]
    valid = len(ratios)==len(rows) and bool(rows)
    return (sum(completed(r) for r in rows), statistics.median(ratios) if valid else None,
            ratios)


def qualify(rows, base_rows):
    n, median, ratios = score(rows, base_rows)
    return bool(rows) and n==len(rows) and median is not None and median<=0.90 and max(ratios)<=1.10


def self_test():
    assert design(25, 1)==design(25, 1)
    assert len(set(design(40, 3)))==40
    b=[{"seed":i,"status":"complete_probable","wall_s":100} for i in range(3)]
    g=[dict(r,wall_s=80) for r in b]
    assert qualify(g,b)
    g[0]["status"]="timeout"
    assert not qualify(g,b)
    g[0]=dict(b[0],wall_s=111)
    assert not qualify(g,b)
    g[0]=dict(b[0],wall_s=95)
    assert qualify(g,b)
    n, f=fixture(64,123)
    assert n.bit_length()==64 and math.prod(f)==n and all(sp.isprime(x) for x in f)
    print("CARC calibration self-tests passed")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--build",default="build-lanczos")
    p.add_argument("--bits",type=int,default=256)
    p.add_argument("--screen-bits",type=int,default=240)
    p.add_argument("--configs",type=int,default=12)
    p.add_argument("--finalists",type=int,default=3,help="Non-baseline configurations advancing to full-width training")
    p.add_argument("--train-seeds",type=int,default=2)
    p.add_argument("--holdout-seeds",type=int,default=3)
    p.add_argument("--threads",type=int,default=4)
    p.add_argument("--seed",type=int,default=20261208)
    p.add_argument("--screen-timeout",type=float,default=90)
    p.add_argument("--timeout",type=float,default=240)
    p.add_argument("--positions",type=int,default=100000000000)
    p.add_argument("--out",default="carc-calibration",help="New output directory (never overwrite existing runs)")
    p.add_argument("--smoke",action="store_true",help="Two short bounded runs; exercise telemetry, not optimization")
    p.add_argument("--self-test",action="store_true")
    a=p.parse_args()
    if a.self_test:
        self_test()
        return 0
    if not (240<=a.screen_bits<=a.bits<=320 and 2<=a.configs<=100 and
            1<=a.finalists<a.configs and 1<=a.train_seeds<=20 and
            2<=a.holdout_seeds<=20 and 1<=a.threads<=16 and
            0<a.screen_timeout<=3600 and 0<a.timeout<=3600 and 131072<=a.positions<=10**12):
        p.error("invalid calibration bounds")
    exe=(Path(a.build)/"cafa-c4").resolve()
    if not exe.is_file():
        p.error("cafa-c4 not found; build Core IV with the pinned Lanczos solver")
    out=Path(a.out)
    out.mkdir(parents=True,exist_ok=False)
    configs=design(a.configs,a.seed)
    ids={c:i for i,c in enumerate(configs)}
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    worker=exe.with_name("cafa-lanczos-worker")
    cpu=""
    if Path("/proc/cpuinfo").exists():
        cpu=next((l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name")),"")
    meta={"settings":vars(a),"binary":str(exe),"binary_sha256":digest(exe),
          "worker_sha256":digest(worker) if worker.is_file() else None,
          "platform":platform.platform(),"cpu":cpu,"logical_cpus":os.cpu_count(),
          "affinity":sorted(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None,
          "sympy":sp.__version__,"configs":[asdict(c) for c in configs]}
    (out/"metadata.json").write_text(json.dumps(meta,indent=2)+"\n")
    fatal=False
    with (out/"runs.jsonl").open("w",buffering=1) as log:
        def run(stage,bits,seed,n,factors,c,timeout,positions):
            nonlocal fatal
            cmd=[str(exe),"--c4-balanced","--c4-probe","0","--c4-simd","scalar",
                 "--rho-steps","0","--threads",str(a.threads),"--lanczos-threads",str(a.threads),
                 "--sieve-positions",str(positions),"--siqs-profile",*c.flags(),str(n)]
            row={"stage":stage,"bits":bits,"seed":seed,"config":ids[c],"n":str(n),
                 "flags":c.flags(),"position_budget":positions,"timeout_s":timeout}
            start=time.monotonic()
            try:
                proc=subprocess.run(cmd,capture_output=True,text=True,timeout=timeout,check=True)
                data=json.loads(proc.stdout)
                row["engine"]=data
                vals=sorted(int(f["value"]) for f in data["factors"])
                if math.prod(vals)!=n or any(v<=1 or n%v for v in vals):
                    raise RuntimeError("invalid factor reconstruction")
                status=data["status"]
                if status not in ("complete_probable","complete_proven","unresolved"):
                    raise RuntimeError("invalid result status")
                if status!="unresolved" and vals!=factors:
                    raise RuntimeError("incorrect complete factors")
                if not data["core3_next"]["lanczos_available"]:
                    raise RuntimeError("Lanczos unavailable: not a valid Core IV calibration")
                if not any(e["engine"]=="c4_balanced_siqs" for e in data["controller"]["attempts"]):
                    raise RuntimeError("SIQS path not exercised")
                row["status"]=status
            except subprocess.TimeoutExpired:
                row["status"]="timeout"
            except (subprocess.CalledProcessError,ValueError,KeyError,RuntimeError,OSError) as e:
                row.update(status="error",error=str(e))
                if isinstance(e,subprocess.CalledProcessError):
                    row["stderr"]=str(e.stderr)[-2000:]
                fatal=True
            row["wall_s"]=time.monotonic()-start
            log.write(json.dumps(row)+"\n")
            print(json.dumps({k:v for k,v in row.items() if k!="engine"}),flush=True)
            return row

        def stage(name,bits,seeds,choices,timeout,positions):
            results={c:[] for c in choices}
            for seed in seeds:
                n,f=fixture(bits,seed)
                # Randomized within each matched block; never concurrent runs.
                order=list(choices)
                random.Random(seed^a.seed^bits).shuffle(order)
                for c in order:
                    results[c].append(run(name,bits,seed,n,f,c,timeout,positions))
                    if fatal:
                        return results
            return results

        def ranking(results):
            base=results[BASE]
            def key(c):
                n, ratio, _=score(results[c],base)
                return (-n, ratio if ratio is not None else math.inf, ids[c])
            return sorted((c for c in results if c!=BASE and len(results[c])==len(base)
                           and len(base)>0 and score(results[c],base)[1] is not None),key=key)

        if a.smoke:
            results=stage("smoke",a.bits,[a.seed+9000000],configs[:2],30,131072)
            return int(fatal or any(not r for r in results.values()))
        screening=stage("screen",a.screen_bits,[a.seed+100000],configs,a.screen_timeout,a.positions)
        if fatal:
            return 1
        shortlist=ranking(screening)[:a.finalists]
        # A failed screening control cannot establish a matched speedup.
        # Report no recommendation rather than ranking incomplete runs.
        if not shortlist:
            report={"accepted":False,"reason":"no completed matched screening pair"}
        else:
            training=stage("train",a.bits,[a.seed+200000+i for i in range(a.train_seeds)],
                           [BASE]+shortlist,a.timeout,a.positions)
            if fatal:
                return 1
            winners=ranking(training)
            if not winners or score(training[winners[0]],training[BASE])[1]>=1.0:
                report={"accepted":False,"reason":"no full-width training improvement"}
            else:
                winner=winners[0]
                holdout=stage("holdout",a.bits,[a.seed+300000+i for i in range(a.holdout_seeds)],
                              [BASE,winner],a.timeout,a.positions)
                if fatal:
                    return 1
                n,median,ratios=score(holdout[winner],holdout[BASE])
                accepted=qualify(holdout[winner],holdout[BASE])
                report={"accepted":accepted,"bits":a.bits,"threads":a.threads,
                        "candidate":asdict(winner),"flags":winner.flags(),
                        "holdout_completed":n,"holdout_count":a.holdout_seeds,
                        "median_runtime_ratio":median,"paired_ratios":ratios,
                        "reason":"held-out gate passed" if accepted else "held-out gate failed"}
        (out/"recommendation.json").write_text(json.dumps(report,indent=2)+"\n")
        print(json.dumps(report),flush=True)
        return 0


if __name__=="__main__":
    sys.exit(main())
