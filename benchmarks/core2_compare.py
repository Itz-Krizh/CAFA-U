#!/usr/bin/env python3
"""Paired synthetic benchmarks. Report every case, including unresolved cases."""
import argparse, json, random, secrets, statistics, subprocess, time
from pathlib import Path
import sympy as sp

p=argparse.ArgumentParser()
p.add_argument('baseline');p.add_argument('candidate')
p.add_argument('--bits',type=int,nargs='+',default=[96,128,160,192,224])
p.add_argument('--cases',type=int,default=3);p.add_argument('--repeats',type=int,default=3)
p.add_argument('--threads',type=int,default=1);p.add_argument('--seed',type=int)
p.add_argument('--candidate-bound',type=int);p.add_argument('--timeout',type=float,default=180)
p.add_argument('--flint',action='store_true')
a=p.parse_args()
if min(a.bits)<66 or max(a.bits)>256 or min(a.cases,a.repeats,a.threads)<1 or a.threads>16 or a.timeout<=0:p.error('invalid bounds')
seed=a.seed if a.seed is not None else secrets.randbits(64)
rng=random.Random(seed)
engines={'baseline':str(Path(a.baseline).resolve()),'candidate':str(Path(a.candidate).resolve())}
if a.flint:
    import flint
    flint.ctx.threads=a.threads
    flint.fmpz(91).factor()
print(json.dumps({'seed':seed,'bits':a.bits,'cases':a.cases,'repeats':a.repeats,'threads':a.threads,'candidate_bound':a.candidate_bound,'flint_version':flint.__version__ if a.flint else None,'executables':engines}),flush=True)

def case(bits):
    h=bits//2;k=bits-h
    while True:
        u=int(sp.nextprime(rng.randrange(1<<(h-1),1<<h)))
        v=int(sp.nextprime(rng.randrange(1<<(k-1),1<<k)))
        if (u*v).bit_length()==bits and abs(u-v)>min(u,v)//100:return u*v,sorted([u,v])

def run(name,n,expected):
    t=time.perf_counter()
    try:
        if name=='flint':
            f=flint.fmpz(n);t=time.perf_counter();out=f.factor();elapsed=time.perf_counter()-t
            factors=sorted(int(q) for q,e in out for _ in range(int(e)))
            return {'ok':factors==expected,'internal_s':elapsed,'wall_s':elapsed}
        cmd=[engines[name],'--threads',str(a.threads)]
        if name=='candidate' and a.candidate_bound:cmd+=['--factor-base',str(a.candidate_bound)]
        cmd+=[str(n)]
        q=subprocess.run(cmd,capture_output=True,text=True,timeout=a.timeout,check=True)
        wall=time.perf_counter()-t;j=json.loads(q.stdout)
        factors=sorted(int(x['value']) for x in j['factors'])
        ok=int(j['n'])==n and j['status'] in ('complete_proven','complete_probable') and factors==expected and all(x['status'] in ('prime','probable_prime') for x in j['factors'])
        return {'ok':ok,'internal_s':j['elapsed_us']/1e6,'wall_s':wall,'status':j['status'],'positions':j['sieve_positions'],'relations':j['relations']}
    except Exception as e:return {'ok':False,'error':str(e),'wall_s':time.perf_counter()-t}

names=list(engines)+(['flint'] if a.flint else [])
for bits in a.bits:
    summaries={name:[] for name in names};completed={name:0 for name in names}
    for i in range(a.cases):
        n,expected=case(bits);runs={name:[] for name in names}
        for j in range(a.repeats):
            order=names[:];rng.shuffle(order)
            for name in order:runs[name].append(run(name,n,expected))
        med={}
        for name,records in runs.items():
            if all(r['ok'] for r in records):
                med[name]=statistics.median(r['internal_s'] for r in records);summaries[name].append(med[name]);completed[name]+=1
        print(json.dumps({'bits':bits,'n':str(n),'expected':list(map(str,expected)),'runs':runs,'median_internal_s':med}),flush=True)
    print(json.dumps({'bits':bits,'completed_cases':completed,'total_cases':a.cases,'median_of_case_medians_s':{name:statistics.median(v) if v else None for name,v in summaries.items()}}),flush=True)
