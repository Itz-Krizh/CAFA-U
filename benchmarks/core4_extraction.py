#!/usr/bin/env python3
"""Synthetic larger-input coverage; balanced cases are kept separate."""
import argparse,json,math,random,subprocess,statistics,time
from pathlib import Path
import sympy as sp
p=argparse.ArgumentParser()
p.add_argument("--build",default="build")
p.add_argument("--threads",type=int,default=4)
p.add_argument("--runs",type=int,default=1)
p.add_argument("--timeout",type=int,default=120)
p.add_argument("--balanced",action="store_true")
a=p.parse_args()
rng=random.Random(402026)
def prime(bits):
 while True:
  v=int(sp.nextprime(rng.randrange(1<<(bits-1),1<<bits)))
  if v.bit_length()==bits:return v
def pair(total,small):
 while True:
  x,y=prime(small),prime(total-small)
  if (x*y).bit_length()==total:return x,y
cases=[(256,40),(320,44),(384,48),(512,52),(768,56),(1024,60)]
if a.balanced:cases += [(256,128),(272,136),(288,144)]
for total,small in cases:
 x,y=pair(total,small);n=x*y;expected=sorted([x,y])
 configs=[("v0.6","cafa-c3-lp",a.threads,[]),("c4-serial","cafa-c4",1,[]),("c4-parallel","cafa-c4",a.threads,[])]
 if total>256 and total<=288 and small==total//2:
  configs=[("c4-sieve","cafa-c4",a.threads,["--c4-sieve","--factor-base","1000000","--sieve-positions","4500000000","--c4-stages","1"])]
 records=[]
 for i in range(a.runs):
  for label,exe,threads,extra in (configs if i%2==0 else configs[::-1]):
   cmd=[str((Path(a.build)/exe).resolve()),"--threads",str(threads),*extra,str(n)]
   start=time.monotonic();rec={"engine":label,"bits":total,"factor_bits":small,"n":str(n),"threads":threads,"round":i}
   try:
    proc=subprocess.run(cmd,text=True,capture_output=True,timeout=a.timeout,check=True)
    j=json.loads(proc.stdout);vals=sorted(int(f["value"]) for f in j["factors"])
    if math.prod(vals)!=n:raise RuntimeError("reconstruction error")
    complete=j["status"] in ("complete_proven","complete_probable")
    if complete and vals!=expected:raise RuntimeError("incorrect factors")
    rec.update(status=j["status"],elapsed_us=j["elapsed_us"],wall_s=time.monotonic()-start,core4=j.get("core4"),positions=j["sieve_positions"])
   except (subprocess.TimeoutExpired,subprocess.CalledProcessError,ValueError,RuntimeError) as e:
    rec.update(status="timeout" if isinstance(e,subprocess.TimeoutExpired) else "error",error=str(e))
   records.append(rec);print(json.dumps(rec),flush=True)
 for label,*_ in configs:
  completed=[r["elapsed_us"] for r in records if r["engine"]==label and r["status"] in ("complete_proven","complete_probable")]
  print(json.dumps({"summary":label,"bits":total,"factor_bits":small,"completed":len(completed),"runs":a.runs,"median_s":statistics.median(completed)/1e6 if len(completed)==a.runs else None}),flush=True)
