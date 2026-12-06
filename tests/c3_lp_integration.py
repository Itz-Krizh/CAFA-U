#!/usr/bin/env python3
"""Bounded end-to-end exercise of the experimental partial-relation collector."""
import json, math, subprocess, sys
from pathlib import Path
n=21869955940053105909471227795986059058975273119372434018766800868191
cap=33554432
cmd=[str(Path(sys.argv[1]).resolve()),"--threads","2","--triple-large-prime","--factor-base","500000","--sieve-positions",str(cap),"--rho-steps","0",str(n)]
p=subprocess.run(cmd,text=True,capture_output=True,timeout=180,check=True)
j=json.loads(p.stdout)
assert math.prod(int(f["value"]) for f in j["factors"])==n
assert 0<j["sieve_positions"]<=cap
lp=j["core3_lp"]
assert lp["triple_enabled"] and lp["triple_accepted"]>0
assert lp["lp_stored"]+lp["lp_dependencies"]+lp["lp_dropped"]>=lp["triple_accepted"]
print(json.dumps({"positions":j["sieve_positions"],"lp":lp,"status":j["status"]}))
