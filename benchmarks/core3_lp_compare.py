#!/usr/bin/env python3
"""Equal-thread C3.5/C3.6 comparisons and optional large-prime experiments.
Uses synthetic inputs with independently known factors; no claims from tuning cases.
"""
import argparse,json,statistics,subprocess,random
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--build",default="build")
p.add_argument("--runs",type=int,default=3)
p.add_argument("--threads",type=int,default=8)
p.add_argument("--quick",action="store_true")
p.add_argument("--input",type=int,help="Run only one of the known synthetic inputs, 0-based index")
p.add_argument("--tune",action="store_true")
p.add_argument("--triple",action="store_true",help="Enable experimental triple-large-prime mode")
p.add_argument("--config",action="append",help="Restrict --tune to named configurations")
p.add_argument("--heldout",type=int,default=0)
p.add_argument("--fast-args",nargs=argparse.REMAINDER,default=[])
a=p.parse_args()
if a.runs<1 or not 1<=a.threads<=16 or a.heldout<0:p.error("invalid benchmark options")
pairs=[(83,97),(604464144375204710810011,604472786350525575007433)]
if not a.quick:pairs += [(4724434399886685087524569354581353,5100960377754942572522226001057769),(4386146085343967874519645235860769,4986143989396566703589305150707839),(3057007401496196592417210823546153,4997335349282442083492848143311867)]
if a.heldout:
 import sympy as sp
 rng=random.Random(202612061503)
 for _ in range(a.heldout):
  while True:
   x=int(sp.nextprime(rng.randrange(1<<111,1<<112)));y=int(sp.nextprime(rng.randrange(1<<111,1<<112)))
   if (x*y).bit_length()==224 and abs(x-y)>min(x,y)//100:break
  pairs.append((x,y))
if a.input is not None:pairs=[pairs[a.input]]
if a.triple:a.fast_args=["--triple-large-prime",*a.fast_args]
def run(core,n,expected,extra=(),profile=False):
 cmd=[str((Path(a.build)/core).resolve()),"--threads",str(a.threads),"--require-complete",*extra]
 if profile:cmd+=["--siqs-profile"]
 proc=subprocess.run(cmd+[str(n)],text=True,capture_output=True,timeout=900)
 if proc.returncode:raise RuntimeError(f"{core} rc={proc.returncode}: {proc.stderr[-3000:]} {proc.stdout[-2000:]}")
 j=json.loads(proc.stdout)
 assert j["status"] in ("complete_proven","complete_probable")
 assert sorted(int(x["value"]) for x in j["factors"])==expected
 return j
def compact(j):
 return {"elapsed_us":j["elapsed_us"],"positions":j["sieve_positions"],"relations":j["relations"],"solver":j.get("core3_next",{}),"fast":j.get("core3_fast",{}),"periodic":j.get("core3_periodic",{}),"math":j.get("core3_math",{}),"lp":j.get("core3_lp",{})}
configs={"triple2":["--triple-large-prime","--triple-span","2"],"triple4":["--triple-large-prime","--triple-span","4"],"triple8":["--triple-large-prime","--triple-span","8"],"baseline_math":[],"random_family":["--family-trials","1"],"no_two_powers":["--no-two-powers"],"no_probe":["--no-filter-probe"],"strict_cofactors":["--strict-cofactors"],"dlp512":["--dlp-effort","512"],"dlp1024":["--dlp-effort","1024"],"pilot350k":["--pilot-bound","350000"],"pilot650k":["--pilot-bound","650000"],"pilot750k":["--pilot-bound","750000"],"no_wheel":["--no-wheel"],"wheel11":["--wheel-prime","11"],"gmp_lift":["--gmp-lift"],"full_log":["--full-log"],"saturating":["--saturating-add"],"default":[],"float":["--float-sieve"],"scale128":["--score-scale","128"],"tighten1":["--sieve-tighten","1"],"lp48":["--lp-multiplier","48"],"lp64":["--lp-multiplier","64"],"interval128k":["--sieve-half","131072"],"interval32k":["--sieve-half","32768"],"bound350k":["--factor-base","350000"],"bound750k":["--factor-base","750000"],"unblocked":["--unblocked-sieve"],"queue2":["--batch-multiplier","2"]}
if a.config:
 if not a.tune:p.error("--config requires --tune")
 if any(k not in configs for k in a.config):p.error("unknown configuration")
 configs={k:configs[k] for k in a.config}
for x,y in pairs:
 n=x*y;expected=sorted([x,y])
 if a.tune:
  if n.bit_length()!=224:continue
  for label,args in configs.items():
   try:
    samples=[compact(run("cafa-c3-lp",n,expected,[*a.fast_args,*args])) for _ in range(a.runs)]
    print(json.dumps({"n":str(n),"configuration":label,"args":args,"median_us":statistics.median(j["elapsed_us"] for j in samples),"samples":samples}),flush=True)
   except (RuntimeError,subprocess.TimeoutExpired) as e:
    print(json.dumps({"n":str(n),"configuration":label,"error":str(e)}),flush=True)
  continue
 cores=["cafa-c3-math","cafa-c3-lp"];samples={k:[] for k in cores}
 for i in range(a.runs):
  for core in (cores if i%2==0 else cores[::-1]):
   j=run(core,n,expected,a.fast_args if core.endswith("-lp") else [])
   samples[core].append(compact(j))
 med={k:statistics.median(j["elapsed_us"] for j in v) for k,v in samples.items()}
 prof=run(cores[1],n,expected,a.fast_args,True)
 print(json.dumps({"n":str(n),"bits":n.bit_length(),"threads":a.threads,"median_us":med,"speedup":med[cores[0]]/med[cores[1]],"samples":samples,"profile":prof["siqs_profile"],"fast":prof["core3_fast"],"solver":prof["core3_next"],"math":prof["core3_math"],"lp":prof["core3_lp"]}),flush=True)
