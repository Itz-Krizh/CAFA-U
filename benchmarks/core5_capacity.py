"""Native Windows scaling controls. Run from a fresh folder, on AC."""
import argparse
import ctypes as c
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from core5_native_windows import sample, power_status, cpu_sets

def limits():
    k = c.windll.kernel32
    job = c.c_int()
    handle = c.c_void_p(-1)
    rate = (c.c_uint * 2)()
    mask = c.c_size_t()
    system = c.c_size_t()
    info = {'processors': os.cpu_count(), 'sets': cpu_sets(), 'power': power_status()}
    if k.GetProcessAffinityMask(handle, c.byref(mask), c.byref(system)):
        info['affinity'] = mask.value
    if k.IsProcessInJob(handle, None, c.byref(job)):
        info['job'] = bool(job.value)
        if job.value and k.QueryInformationJobObject(None, 15, rate, 8, None):
            info['current_job_rate_flags_value'] = list(rate)
    return info

def cpu_control(workers, duration):
    # CPython releases the GIL for large hashlib updates. No shared writes.
    barrier = threading.Barrier(workers + 1)
    counts = [0] * workers
    times = [0.] * workers
    def burn(i):
        data = bytes([i]) * 262144
        barrier.wait()
        start = time.thread_time()
        end = time.perf_counter() + duration
        n = 0
        while time.perf_counter() < end:
            hashlib.sha256(data).digest()
            n += 1
        counts[i] = n
        times[i] = time.thread_time() - start
    pool = [threading.Thread(target=burn, args=(i,)) for i in range(workers)]
    for t in pool:
        t.start()
    start = time.perf_counter()
    a = sample(c.c_void_p(-1), start)
    barrier.wait()
    for t in pool:
        t.join()
    b = sample(c.c_void_p(-1), start)
    wall = b['wall_s'] - a['wall_s']
    return dict(threads=workers, wall=wall, thread_cpu_s=times,
                cores=(b['process_cpu_s']-a['process_cpu_s'])/wall,
                busy=(b['system_cpu_s']-a['system_cpu_s'])/wall,
                idle=(b['system_idle_s']-a['system_idle_s'])/wall,
                MiB_s=sum(counts)/4/wall)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('program', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--polys', type=int, default=32768)
    p.add_argument('--duration', type=float, default=3.)
    p.add_argument('--qos-only', action='store_true', help='Run just the four paired SIQS scheduling trials')
    args = p.parse_args()
    if not 1 <= args.polys <= 8000000 or not math.isfinite(args.duration) or args.duration <= 0:
        p.error('invalid polynomial count or duration')
    out = args.output
    out.mkdir()
    here = Path(__file__).resolve().parent
    with (out/'capacity.jsonl').open('x') as f:
        def record(x):
            print(json.dumps(x), file=f, flush=True)
            print(x, flush=True)
        record(limits())
        order = (1, 2, 4, 8, 8, 4, 2, 1)
        trials = []
        if not args.qos_only:
            for n in order:
                record(cpu_control(n, args.duration))
            trials.extend((str(i), n, False) for i, n in enumerate(order))
        trials.extend(('clean' + str(i), 8, high)
                      for i, high in enumerate((False, True, True, False)))
        expected = None
        for label, n, high in trials:
            d = out / label
            subprocess.run([sys.executable,here/'core5_native_windows.py',args.program,
                            here/'core5_sub100_development.txt',d,'--threads',str(n),
                            '--polynomials',str(args.polys),'--seconds','120',
                            *(['--high-qos'] if high else [])], check=True)
            r = json.loads((d/'result.json').read_text())
            s = r['final_sample']
            record(dict(label=label, threads=n, high=high, power=r['power'], prefix=r['prefix'],status=r['status'],
                        cores=s['process_cpu_s']/s['wall_s'],wall=s['wall_s'],
                        busy=(s['system_cpu_s']-r['process_samples'][0]['system_cpu_s'])/s['wall_s']))
            if r['status'] != 'work_limit' or r['prefix']['polynomials'] != args.polys:
                raise RuntimeError(f'{label}: prefix did not finish normally')
            if expected is None:
                expected = r['prefix']
            if r['prefix'] != expected:
                raise RuntimeError(f'{label}: different mathematical work')


if __name__ == '__main__':
    main()