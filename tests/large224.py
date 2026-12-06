"""Reproduce the archived 224-bit milestone with the extended profile."""
import csv,json,math,pathlib,subprocess,sys,time
import sympy as sp
p=pathlib.Path(__file__).resolve().parents[1]
exe=str(pathlib.Path(sys.argv[1]).resolve()) if len(sys.argv)>1 else str(p/'build/cafa')
r=list(csv.DictReader(open(p/'data/large_targets.csv')))[6]
t=time.perf_counter()
a=subprocess.run([exe,'--profile','extended',r['n']],capture_output=True,text=True,check=True,timeout=300)
j=json.loads(a.stdout);f=[int(x['value']) for x in j['factors']]
assert j['status']!='unresolved' and math.prod(f)==int(r['n']) and sorted(f)==sorted(map(int,r['expected'].split())) and all(sp.isprime(v) for v in f)
print(json.dumps({'wall_s':time.perf_counter()-t,'result':j,'stderr':a.stderr},indent=2))
