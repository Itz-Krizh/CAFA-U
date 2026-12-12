"""This file runs in the same restricted container for each engine."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

CG = Path('/sys/fs/cgroup')


def read(name, default=None):
    path = CG / name
    return path.read_text().strip() if path.exists() else default


def stats():
    return {k: int(v) for k, v in (l.split() for l in read('cpu.stat').splitlines())}


def config(threads):
    quota, period = read('cpu.max').split()
    fields = dict(affinity=sorted(os.sched_getaffinity(0)), cpu_max=[quota, period],
                  memory_max=read('memory.max'), swap_max=read('memory.swap.max'),
                  cpu=next((l.split(':', 1)[1].strip() for l in
                            Path('/proc/cpuinfo').read_text().splitlines()
                            if l.startswith('model name')), 'unknown'))
    if (fields['affinity'] != list(range(threads)) or quota == 'max'
            or int(quota) != threads * int(period)
            or fields['memory_max'] != str(8 << 30) or fields['swap_max'] not in ('0', None)):
        raise RuntimeError('Container limits not in effect: ' + repr(fields))
    return fields


def main():
    engine, raw_threads, n = sys.argv[1:]
    config_data = config(int(raw_threads))
    if engine == 'probe':
        import shutil
        if not shutil.which('cado-nfs.py'):
            raise RuntimeError('CADO driver missing in pinned image')
        print(json.dumps(config_data))
        return 0

    cmd = (['/opt/msiqs', '-t', raw_threads, '-vv', n] if engine == 'siqs' else
           ['cado-nfs.py', '--no-colors', '--nfs', '-t', raw_threads, n, 'workdir=/work/job'])
    start = time.monotonic()
    before = stats()
    job = Path('/work/job')
    job.mkdir()
    child = subprocess.Popen(cmd, cwd=job)
    peak = 0
    with open('/work/usage.jsonl', 'x') as f:
        while True:
            rc = child.poll()
            peak = max(peak, int(read('memory.current')))
            counters = stats()
            row = dict(elapsed_s=time.monotonic()-start,
                       cpu_s=(counters['usage_usec']-before['usage_usec'])/1e6,
                       memory_bytes=int(read('memory.current')))
            print(json.dumps(row), file=f, flush=True)
            if rc is not None:
                break
            try:
                child.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
    kernel_peak = read('memory.peak')
    report = dict(limits=config_data, engine_s=row['elapsed_s'], cpu_s=row['cpu_s'],
                  core_equivalents=row['cpu_s']/row['elapsed_s'],
                  memory_peak_bytes=int(kernel_peak) if kernel_peak else peak,
                  peak_method='cgroup' if kernel_peak else 'sampled lower bound',
                  memory_events=read('memory.events'), exit_code=rc,
                  cpu_delta={k: v-before[k] for k, v in counters.items() if k in before})
    Path('/work/accounting.json').write_text(json.dumps(report, indent=2))
    return rc


if __name__ == '__main__':
    sys.exit(main())
