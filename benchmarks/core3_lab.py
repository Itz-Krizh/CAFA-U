#!/usr/bin/env python3
"""Paired synthetic factorization measurements; every returned factor checked."""
import argparse,csv,json,math,os,platform,random,statistics,subprocess,time
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--case",type=int,choices=range(3),required=True)
p.add_argument("--threads",type=int,default=4)
p.add_argument("--runs",type=int,default=3)
p.add_argument("--timeout",type=int,default=90)
p.add_argument("--build",default="build-lab")
p.add_argument("--output",default="lab-results")
a=p.parse_args()
if not 1<=a.threads<=16 or not 1<=a.runs<=20 or a.timeout<1:p.error("invalid options")
pairs=[
(4724434399886685087524569354581353,5100960377754942572522226001057769),
(4386146085343967874519645235860769,4986143989396566703589305150707839),
(3057007401496196592417210823546153,4997335349282442083492848143311867)]
expected=sorted(pairs[a.case]);n=math.prod(expected)
build=Path(a.build).resolve();out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
def cmd(*args):return subprocess.run(args,capture_output=True,text=True,check=False).stdout.strip()
meta={"case":a.case,"n":str(n),"threads":a.threads,"runs":a.runs,"timeout_s":a.timeout,"commit":cmd("git","rev-parse","HEAD"),"platform":platform.platform(),"cpu":cmd("lscpu"),"compiler":cmd("c++","--version"),"flint_package":cmd("dpkg-query","-W","libflint-dev"),"cpu_affinity":len(os.sched_getaffinity(0))}
(out/"environment.json").write_text(json.dumps(meta,indent=2))
configs={"v0.4":("cafa-c3-periodic",[]),"v0.5":("cafa-c3-math",[]),"v0.6":("cafa-c3-lp",[]),"v0.6-triple":("cafa-c3-lp",["--triple-large-prime"]),"FLINT":("flint-big",[])}
records=[]
def execute(label,round_id):
 exe,extra=configs[label]
 argv=[str(build/exe),str(a.threads),str(n)] if label=="FLINT" else [str(build/exe),"--threads",str(a.threads),"--require-complete",*extra,str(n)]
 rec={"engine":label,"round":round_id,"case":a.case,"n":str(n),"threads":a.threads}
 start=time.monotonic()
 try:
  proc=subprocess.run(argv,capture_output=True,text=True,timeout=a.timeout)
  rec["wall_s"]=time.monotonic()-start
  rec["returncode"]=proc.returncode
  if proc.returncode:raise RuntimeError(f"exit {proc.returncode}: {proc.stderr[-1000:]} {proc.stdout[-1000:]}")
  j=json.loads(proc.stdout)
  vals=[int(x if label=="FLINT" else x["value"]) for x in j["factors"]]
  if sorted(vals)!=expected:raise RuntimeError("incorrect or incomplete factorization")
  rec.update(status="ok",elapsed_us=j["elapsed_us"],positions=j.get("sieve_positions"),relations=j.get("relations"),telemetry=j.get("core3_lp"))
 except (RuntimeError,ValueError,KeyError,OSError,subprocess.TimeoutExpired) as e:
  rec.update(status="timeout" if isinstance(e,subprocess.TimeoutExpired) else "error",error=str(e),wall_s=time.monotonic()-start)
 records.append(rec)
 print(json.dumps(rec),flush=True)
 with (out/"samples.jsonl").open("a") as f:f.write(json.dumps(rec)+"\n")
rng=random.Random(20261206+a.case)
(out/"samples.jsonl").write_text("")
for i in range(a.runs):
 order=list(configs);rng.shuffle(order)
 for label in order:execute(label,i)
rows=[]
for label in configs:
 samples=[r for r in records if r["engine"]==label and r["status"]=="ok"]
 rows.append({"engine":label,"completed":len(samples),"attempts":a.runs,"median_s":statistics.median(r["elapsed_us"] for r in samples)/1e6 if len(samples)==a.runs else None,"median_positions":statistics.median(r["positions"] for r in samples) if len(samples)==a.runs and label!="FLINT" else None})
baseline=next(r["median_s"] for r in rows if r["engine"]=="v0.5")
for r in rows:
 r["speedup_vs_v05"]=baseline/r["median_s"] if baseline and r["median_s"] else None
 r["regression_gt_5pct"]=r["median_s"]>baseline*1.05 if baseline and r["median_s"] else None
(out/"summary.json").write_text(json.dumps(rows,indent=2))
with (out/"summary.csv").open("w",newline="") as f:
 writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
lines=[f"### 224-bit synthetic case {a.case+1} ({a.threads} threads)", "", "| Engine | Complete | Median seconds | vs v0.5 |", "|---|---:|---:|---:|"]
for r in rows:
 sec="—" if r["median_s"] is None else f'{r["median_s"]:.3f}'
 ratio="—" if r["speedup_vs_v05"] is None else f'{r["speedup_vs_v05"]:.3f}x'
 lines.append(f'| {r["engine"]} | {r["completed"]}/{r["attempts"]} | {sec} | {ratio} |')
lines+=["","Incomplete runs are excluded from speed claims; regression flag is descriptive, not a significance test. FLINT version is recorded in environment.json."]
report="\n".join(lines)+"\n"
(out/"summary.md").write_text(report)
if os.environ.get("GITHUB_STEP_SUMMARY"):
 with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:f.write(report)
print(report)
