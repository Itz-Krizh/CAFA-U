"""Run GNFS and SIQS sequentially with fresh state on the same Docker daemon."""
import argparse
import hashlib
import json
from pathlib import Path
import os
import platform
import re
import ssl
import subprocess
import sys
import time
import uuid

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
sys.path.insert(0, str(BENCH))
from core5_sub100_bench import engine_factors, verify_factors, PrimeVerifier

POWER = """
Add-Type -AssemblyName System.Windows.Forms
$cpu = (Get-Item 'HKLM:\\HARDWARE\\DESCRIPTION\\System\\CentralProcessor\\0').GetValue('ProcessorNameString')
$power = [System.Windows.Forms.SystemInformation]::PowerStatus
$scheme = (powercfg.exe /getactivescheme) -replace '.*?([0-9a-fA-F-]{36}).*','$1'
@{ac=$power.PowerLineStatus.ToString(); plan=$scheme; cpu=$cpu} | ConvertTo-Json -Compress
"""


def power():
    r = subprocess.check_output(['powershell.exe', '-NoProfile', '-NonInteractive',
                                 '-Command', POWER], text=True, timeout=20)
    data = json.loads(r)
    if not re.fullmatch(r'[0-9a-fA-F-]{36}', data['plan']) or '256V' not in data['cpu']:
        raise RuntimeError('Unknown power plan or processor: ' + repr(data))
    return data


def factors(engine, log, n):
    if engine == 'siqs':
        return engine_factors(log, n)
    lines = log.strip().splitlines()
    if not lines or not re.fullmatch(r'[0-9]+\s+[0-9]+', lines[-1].strip()):
        return []
    return sorted(map(int, lines[-1].split()))


def container(image, exe, work, name, threads, engine, n):
    return ['docker', 'run', '--pull=never', '--rm', '--name', name, '--network=none',
            '--hostname', 'cafa-gnfs-local', '--add-host', 'cafa-gnfs-local:127.0.0.1',
            '--cpus', str(threads), '--cpuset-cpus', f'0-{threads-1}', '--memory=8g',
            '--memory-swap=8g', '--cgroupns=private', '--user', f'{os.getuid()}:{os.getgid()}',
            '-v', f'{work}:/work', '-v', f'{exe}:/opt/msiqs:ro',
            '-v', f'{HERE / "inside.py"}:/opt/pair.py:ro', image,
            'python3', '/opt/pair.py', engine, str(threads), str(n)]


def save(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n')


def trial(root, index, engine, n, exe, meta, budget):
    baseline = meta['power']
    samples = []
    if baseline and power() != baseline:
        raise RuntimeError('Power state changed before trial')
    name = 'core5-' + uuid.uuid4().hex
    start = time.monotonic()
    work = root / f'{index}-{engine}'
    work.mkdir()
    cmd = container(meta['image'], exe, work, name, meta['threads'], engine, n)
    timed_out = False
    with (work/'stdout.txt').open('w') as out, (work/'stderr.txt').open('w') as err:
        child = subprocess.Popen(cmd, stdout=out, stderr=err)
        try:
            while True:
                left = budget - (time.monotonic() - start)
                if left <= 0:
                    timed_out = True
                    break
                try:
                    child.wait(timeout=min(20, left))
                    break
                except subprocess.TimeoutExpired:
                    if baseline:
                        try:
                            reading = power()
                        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                            reading = None
                        samples.append([time.monotonic()-start, reading])
        finally:
            if child.poll() is None:
                subprocess.run(['docker','rm','-f',name], capture_output=True, timeout=45)
                child.kill()
                child.wait()
    log = (work/'stdout.txt').read_text(errors='replace')
    parts = factors(engine, log, n) if child.returncode == 0 and not timed_out else []
    ok = bool(parts and verify_factors(n, parts))
    wall = time.monotonic()-start
    if baseline:
        try:
            samples.append([wall, power()])
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            samples.append([wall, None])
    accounting = work/'accounting.json'
    metrics = json.loads(accounting.read_text()) if accounting.exists() else {}
    result = dict(engine=engine, wall_s=wall, returncode=child.returncode,
                  status='timeout' if timed_out else 'verified' if ok else 'failed',
                  factors=list(map(str, parts)), power_samples=samples, **metrics)
    result['eligible'] = (ok and wall <= budget and metrics.get('limits') == meta['limits']
                          and all(value == baseline for _, value in samples))
    save(work/'result.json',result)
    print('TRIAL',json.dumps(result),flush=True)
    return result


def compare(rows, order):
    if [r['engine'] for r in rows] != order or not all(r['eligible'] for r in rows):
        return dict(status='incomplete or unmatched')
    if len({tuple(r['factors']) for r in rows}) != 1:
        return dict(status='inconsistent splits')
    pairs = []
    for i in range(0,len(rows),2):
        group = {row['engine']:row for row in rows[i:i+2]}
        pairs.append({key:group['gnfs'][key]/group['siqs'][key]
                      for key in ('wall_s','cpu_s','memory_peak_bytes')})
    return dict(status='matched', gnfs_over_siqs=pairs)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('program',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--hosted',action='store_true',help='Four-vCPU CI only, no laptop claims')
    p.add_argument('--repeat',action='store_true',help='Reverse the order for a second pair')
    p.add_argument('--seconds',type=int,default=1500)
    a = p.parse_args()
    if not sys.platform.startswith('linux') or a.seconds < 1:
        p.error('Use WSL/Linux with a positive timeout')
    sys.path.insert(0,str(BENCH.parent/'src'))
    from cafa_v import IMAGE
    exe = a.program.resolve(strict=True)
    root = a.output.resolve()
    n = int((BENCH/'core5_sub100_development.txt').read_text())
    if n.bit_length() != 320 or not n % 2 or not PrimeVerifier().prime(101):
        raise RuntimeError('Development modulus or OpenSSL verification preflight failed')
    threads = 4 if a.hosted else 8
    baseline = None if a.hosted else power()
    if baseline and baseline['ac'] != 'Online':
        raise RuntimeError('Connect AC power before running the laptop comparison')
    order = ['gnfs','siqs'] + (['siqs','gnfs'] if a.repeat else [])
    root.mkdir()
    probe = root/'probe'
    probe.mkdir()
    cmd = container(IMAGE, exe, probe, 'core5-'+uuid.uuid4().hex, threads,'probe',n)
    limits = json.loads(subprocess.check_output(cmd,text=True,timeout=60))
    if not a.hosted and '256V' not in limits['cpu']:
        raise RuntimeError('Docker engine is not reporting the requested laptop CPU')
    meta = dict(hosted=a.hosted, platform=platform.platform(), image=IMAGE, threads=threads,
                n=str(n), order=order, budget_s=a.seconds, limits=limits, power=baseline,
                verifier=ssl.OPENSSL_VERSION, sha256=hashlib.sha256(exe.read_bytes()).hexdigest())
    print('MACHINE',json.dumps(meta),flush=True)
    save(root/'machine.json',meta)
    rows = []
    for i, engine in enumerate(order):
        if i:
            time.sleep(60)
        print('Cold start',engine,flush=True)
        rows.append(trial(root,i,engine,n,exe,meta,a.seconds))
        summary = dict(machine=meta, runs=rows, comparison=compare(rows,order))
        save(root/'summary.json',summary)
    print('PAIR',json.dumps(summary),flush=True)
    return 0 if summary['comparison']['status']=='matched' else 1


if __name__ == '__main__':
    sys.exit(main())
