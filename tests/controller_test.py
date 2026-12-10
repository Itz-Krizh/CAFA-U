#!/usr/bin/env python3
"""Controller routing, factor correctness, budgets and fresh toy inputs."""
import json, math, random, subprocess, sys
from pathlib import Path
import sympy as sp
exe=str(Path(sys.argv[1]).resolve())

def run(ns, *args, rc=0):
    p=subprocess.run([exe,*args],input='\n'.join(map(str,ns))+'\n',text=True,capture_output=True,timeout=120)
    assert p.returncode==rc,(p.returncode,p.stderr)
    rows=[json.loads(x) for x in p.stdout.splitlines()]
    assert len(rows)==len(ns)
    for n,j in zip(ns,rows):
        assert int(j['n'])==n
        assert math.prod(int(x['value']) for x in j['factors'])==n
        for x in j['factors']:
            assert bool(sp.isprime(int(x['value'])))==(x['status']!='unresolved_composite')
    return rows

close=6739986666787688794760386337103457143734425145685232870289219326579
mixed=6814275809644153751799281726658962651074191358875325937328422146931
balanced=365382125599466362642146294845174718146775811763
j=run([8051,close,mixed,balanced,91],'--threads','4')
assert all(x['status']!='unresolved' for x in j)
assert j[0]['controller']['native_calls']==1 and not j[0]['controller']['attempts']
assert j[1]['controller']['fermat_hits']==1 and j[1]['sieve_positions']==0
attempts=j[2]['controller']['attempts']
assert attempts[0]['engine']=='rho' and any(x['engine']=='ecm' and x['hit'] for x in attempts)
assert max(x['bits'] for x in attempts if x['engine']=='siqs')==149
assert j[4]['controller']['native_calls']==1 and not j[4]['controller']['attempts']
# Deterministic fresh synthetic balanced semiprimes (not third-party data).
rng=random.Random(2026120602)
ns=[]
for bits in (96,128,160):
    for _ in range(3):
        while True:
            p=int(sp.nextprime(rng.randrange(1<<(bits//2-1),1<<(bits//2))))
            q=int(sp.nextprime(rng.randrange(1<<(bits//2-1),1<<(bits//2))))
            if (p*q).bit_length()==bits and abs(p-q)>min(p,q)//100:break
        ns.append(p*q)
fresh=run(ns,'--threads','4')
assert all(x['status']!='unresolved' for x in fresh)
# Explicit budgets: zero disables sieve and rho; small positive limits are not exceeded.
zero=run([balanced],'--rho-steps','0','--sieve-positions','0')[0]
assert zero['rho_steps']==0 and zero['sieve_positions']==0
limited=run([balanced],'--rho-steps','5000','--sieve-positions','262144','--factor-base','22000')[0]
assert limited['rho_steps']<=5000 and limited['sieve_positions']<=262144
assert all(x['factor_base']==22000 for x in limited['controller']['attempts'] if x['engine']=='siqs')
manual=run([8051],'--profile','balanced')[0]
assert 'controller' not in manual
p=subprocess.run([exe,'--checkpoint','unused','91'],capture_output=True,text=True)
assert p.returncode==2
print('PASS controller routing, 9 fresh semiprimes, budget overrides, batch reset and manual compatibility')
print('Fresh auto internal milliseconds:',[round(x['elapsed_us']/1000,3) for x in fresh])
