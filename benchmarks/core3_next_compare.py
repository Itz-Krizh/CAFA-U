#!/usr/bin/env python3
"""Compare C3.1 against C3.2 on known synthetic factors. No equal-work requirement."""
import argparse,json,math,statistics,subprocess
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--build",default="build")
p.add_argument("--runs",type=int,default=3)
p.add_argument("--threads",type=int,default=8)
p.add_argument("--quick",action="store_true")
p.add_argument("--gaussian",action="store_true")
p.add_argument("--float-sieve",action="store_true")
p.add_argument("--unblocked-sieve",action="store_true")
p.add_argument("--batch-multiplier",type=int,default=4)
p.add_argument("--sieve-half",type=int,default=65536)
p.add_argument("--bucket-size",type=int,default=16384)
a=p.parse_args()
if a.runs<1:p.error("positive runs required")
pairs=[(83,97),(604464144375204710810011,604472786350525575007433)]
if not a.quick:pairs += [(4724434399886685087524569354581353,5100960377754942572522226001057769),(4386146085343967874519645235860769,4986143989396566703589305150707839),(3057007401496196592417210823546153,4997335349282442083492848143311867)]
def run(core,n,expected,prof=False):
 cmd=[str((Path(a.build)/core).resolve()),"--threads",str(a.threads),"--require-complete"]
 if core.endswith("-next"):
  cmd+=["--batch-multiplier",str(a.batch_multiplier),"--sieve-half",str(a.sieve_half),"--bucket-size",str(a.bucket_size)]
  if a.gaussian:cmd+=["--gaussian"]
  if a.float_sieve:cmd+=["--float-sieve"]
  if a.unblocked_sieve:cmd+=["--unblocked-sieve"]
 if prof:cmd+=["--siqs-profile"]
 j=json.loads(subprocess.check_output(cmd+[str(n)],text=True,timeout=900))
 assert j["status"] in ("complete_proven","complete_probable")
 assert sorted(int(x["value"]) for x in j["factors"])==expected,(core,j)
 return j
for pp,qq in pairs:
 n=pp*qq;expected=sorted([pp,qq]);samples={"cafa-c3":[],"cafa-c3-next":[]};work={k:[] for k in samples}
 for i in range(a.runs):
  order=list(samples)
  if i%2:order.reverse()
  for core in order:
   j=run(core,n,expected);samples[core].append(j["elapsed_us"])
   work[core].append({k:j[k] for k in ("sieve_positions","relations")}|j.get("core3_next",{}))
 med={k:statistics.median(v) for k,v in samples.items()}
 prof=run("cafa-c3-next",n,expected,True)
 print(json.dumps({"n":str(n),"bits":n.bit_length(),"threads":a.threads,"median_us":med,"samples_us":samples,"speedup":med["cafa-c3"]/med["cafa-c3-next"],"work":work,"profile":prof["siqs_profile"],"solver":prof["core3_next"]}),flush=True)
