#!/usr/bin/env python3
"""Exact reconstruction, expected-factor verification and CLI tests."""
import csv, json, math, os, random, subprocess, sys, time
from pathlib import Path
import sympy as sp
P=Path(__file__).resolve().parents[1]
EX=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else P/'build/cafa'
quick='--quick' in sys.argv
rows=[]
def invoke(args, ns=None, expected_rc=0, timeout=30, env=None):
    p=subprocess.run([str(EX),*args],input=None if ns is None else '\n'.join(map(str,ns))+'\n',text=True,capture_output=True,timeout=timeout,env=env)
    assert p.returncode==expected_rc,(args,p.returncode,p.stderr[-1000:]);return p

def verify(ns, out, expected=None, require=True):
    js=[json.loads(s) for s in out.splitlines()];assert len(js)==len(ns)
    for i,(n,j) in enumerate(zip(ns,js)):
        n=int(n);assert int(j['n'])==n
        fac=[int(x['value']) for x in j['factors']];assert math.prod(fac)==n and min(fac)>1
        for x in j['factors']:
            assert x['status'] in ['prime','probable_prime','unresolved_composite'];assert bool(sp.isprime(int(x['value'])))==(x['status']!='unresolved_composite'),x
        comp=all(x['status']!='unresolved_composite' for x in j['factors']);assert (j['status']!='unresolved')==comp
        if require:assert comp,(n,j)
        if expected is not None and comp:assert sorted(fac)==sorted(expected[i]),(n,fac,expected[i])
    return js

def batch(label, ns, expected, args=(),require=True):
    t=time.perf_counter();p=invoke(list(args),ns,timeout=90);wall=time.perf_counter()-t
    js=verify(ns,p.stdout,expected,require);rows.append(dict(test=label,count=len(ns),complete=sum(j['status']!='unresolved' for j in js),internal_ms=sum(j['elapsed_us'] for j in js)/1000,wall_ms=1000*wall));print(rows[-1],flush=True)
    return js

for name in ['universal64','structured']:
    data=list(csv.DictReader(open(P/'data'/f'{name}.csv')))
    if quick:data=data[:200] if name=='universal64' else data[:12]
    for profile in ('standard','balanced','extended'):
        batch(name+'-'+profile,[x['n'] for x in data],[list(map(int,x['expected'].split())) for x in data],['--profile',profile])
# New bounded native test set with factors independent of prior datasets.
r=random.Random(20261205);ns=[r.randrange(2,1<<64) for _ in range(100 if quick else 1000)];ns+=list(range(2,202 if quick else 10002));ns += [(1<<k)-1 for k in range(2,65)]+[(1<<k)+1 for k in range(2,64)]
batch('fresh-native-and-boundaries',ns,None)
# Malformed argument/input and range boundaries.
for args in [['0'],['1'],['-1'],['2.0'],['1e10'],['12a'],['--threads','0','2'],['--threads','4junk','2'],['--factor-base','9999999','2'],['--rho-steps','-1','2'],['--sieve-positions','18446744073709551616','2'],['--profile','bad','2'],['--checkpoint'],['--not-a-flag'],[str(1<<4096)],['9'*1235]]:
    invoke(args,expected_rc=2)
# Deliberately difficult, known synthetic composite; explicitly disable rho and sieve.
n=17225178110301100473801494508648304495757932101745438629431976415567
args=['--profile','extended','--rho-steps','0','--sieve-positions','0',str(n)]
p=invoke(args);js=verify([n],p.stdout,require=False);assert js[0]['status']=='unresolved';invoke(['--require-complete',*args],expected_rc=3)
# Hidden research environment overrides must not contaminate public CLI.
p=invoke(['91'],env=dict(os.environ,CAFA_OPT='invalid',CAFA_COLLECT_THREADS='9999',CAFA_MEDIUM='unexpected'));verify([91],p.stdout,[[7,13]])
print('PASS: invalid input/options, unresolved exit codes, environment isolation',flush=True)
if not quick:
    for name in ('heldout','fresh_cautious'):
        data=list(csv.DictReader(open(P/'data'/f'{name}.csv')))
        for profile in ('standard','balanced'):
            batch(name+'-'+profile,[x['n'] for x in data],[list(map(int,x['expected'].split())) for x in data],['--profile',profile])
    with open(P/'benchmarks'/'release_validation.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print('PASS all',flush=True)
