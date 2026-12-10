"""A bounded interruption/replay comparison on an archived synthetic 192-bit semiprime."""
import csv,json,math,subprocess,sys,tempfile,re, pathlib
P=pathlib.Path(__file__).resolve().parents[1]
EX=str(pathlib.Path(sys.argv[1]).resolve()) if len(sys.argv)>1 else str(P/'build/cafa')
SEED=str(pathlib.Path(sys.argv[2]).resolve()) if len(sys.argv)>2 else EX
r=list(csv.DictReader(open(P/'data/large_targets.csv')))[4];n=r['n'];expected=sorted(map(int,r['expected'].split()))
def run(pos,workers,checkpoint=None,expected_rc=0,bound=250000,executable=EX):
    args=['--profile','extended','--threads',str(workers),'--factor-base',str(bound),'--sieve-positions',str(pos)]
    if checkpoint:args+=['--checkpoint',str(checkpoint)]
    a=subprocess.run([executable,*args,n],capture_output=True,text=True,timeout=25)
    assert a.returncode==expected_rc,(a.returncode,a.stderr)
    if expected_rc:return a.stderr
    j=json.loads(a.stdout);assert math.prod(int(x['value']) for x in j['factors'])==int(n)
    print(json.dumps(dict(workers=workers,positions=pos,elapsed_us=j['elapsed_us'],status=j['status'],relations=j['relations'],diagnostics=a.stderr.strip())),flush=True)
    return j,a.stderr
with tempfile.TemporaryDirectory() as d:
    d=pathlib.Path(d)
    first,_=run(134217728,4,d,executable=SEED)
    resumed,log=run(469762048,4,d)
    clean,_=run(469762048,1)
    assert resumed['status']!='unresolved' and sorted(int(x['value']) for x in resumed['factors'])==expected
    for k in ('n','factors','status','relations','sieve_positions'):assert resumed[k]==clean[k],k
    assert 'replayed_positions=134217728' in log,log
    replay,log=run(469762048,4,d)
    assert replay['factors']==resumed['factors'] and 'generated_positions=0' in log,log
    assert 'parameters differ' in run(134217728,4,d,expected_rc=1,bound=260000)
    blocks=list((d/n).glob('*.rel'));assert blocks
    blocks[0].write_bytes(blocks[0].read_bytes()+b'corrupted')
    assert 'checksum mismatch' in run(469762048,4,d,expected_rc=1)
    print('PASS replay, serial/parallel equivalence, mismatch and corruption rejection')
