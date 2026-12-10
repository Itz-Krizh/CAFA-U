#!/usr/bin/env python3
"""Paired C2/C3 comparison; JSON output. No hard-coded speed claims."""
import argparse,json,math,statistics,subprocess
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--build",default="build")
p.add_argument("--runs",type=int,default=3)
p.add_argument("--threads",type=int,default=4)
p.add_argument("--quick",action="store_true")
a=p.parse_args()
if a.runs<1: p.error("--runs must be positive")
cases=[8051,365382125599466362642146294845174718146775811763]
if not a.quick:
    cases += [24099152681124430580902558324150372835041452371171293853404163181457,
              21869955940053105909471227795986059058975273119372434018766800868191,
              15276891150515006260071516508550446589333082478268299468750747097651]
def run(core,n,profile=False):
    cmd=[str((Path(a.build)/core).resolve()),"--threads",str(a.threads),"--require-complete"]
    if profile:cmd.append("--siqs-profile")
    j=json.loads(subprocess.check_output(cmd+[str(n)],text=True,timeout=600))
    assert j["status"] in ("complete_proven","complete_probable")
    assert int(j["n"])==n
    assert math.prod(int(f["value"]) for f in j["factors"])==n
    return j
for n in cases:
    times={"cafa-c2":[],"cafa-c3":[]}
    expected=None
    counters=None
    for i in range(a.runs):
        order=list(times)
        if i%2:order.reverse()
        for core in order:
            j=run(core,n)
            factors=j["factors"]
            current=[j["sieve_positions"],j["relations"]]
            if expected is None:expected=factors;counters=current
            assert factors==expected,(core,n,j)
            assert current==counters,(core,n,current,counters)
            times[core].append(j["elapsed_us"])
    prof=run("cafa-c3",n,True)
    assert prof["factors"]==expected
    assert [prof["sieve_positions"],prof["relations"]]==counters
    med={k:statistics.median(v) for k,v in times.items()}
    print(json.dumps({"n":str(n),"factors":expected,"samples_us":times,"median_us":med,
          "speedup":med["cafa-c2"]/med["cafa-c3"],"profile":prof["siqs_profile"],
          "sieve_positions":counters[0],"relations":counters[1]}),flush=True)
