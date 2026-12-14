"""Audit one recorded matched pair. Optional phase logs come from that same run."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

from core5_review_pair import require, review


def gnfs_trace(log):
    """Read each actual purge, ignoring duplicate totals in CADO's final recap."""
    matrix = None
    passes = []
    current = {}
    timers = {}
    for line in log.splitlines():
        if match := re.search(r'Lattice Sieving: Total number of relations: (\d+)', line):
            current['raw'] = int(match[1])
        if match := re.search(r'(\d+) unique relations remain in total', line):
            current['unique'] = int(match[1])
        if match := re.search(r'After purge, (\d+) relations with (\d+) primes .*excess (-?\d+)', line):
            rows, primes, excess = map(int, match.groups())
            require(rows-primes == excess and 'raw' in current and 'unique' in current,
                    'Inconsistent purge, or partial CADO log')
            passes.append(dict(**current, rows=rows, primes=primes, excess=excess))
            current = {}
        if match := re.search(r'Merged matrix has (\d+) rows and total weight (\d+)', line):
            matrix = dict(rows=int(match[1]), weight=int(match[2]))
        if match := re.search(r'Total cpu/real time for (\w+): ([\d.]+)/([\d.]+)', line):
            # These totals are cumulative. The recap repeats the final values.
            timers[match[1]] = dict(cpu_s=float(match[2]), real_s=float(match[3]))
    require(passes and 'bwc' in timers and 'sqrt' in timers and matrix,
            'Incomplete CADO trace')
    return dict(purges=passes, merged_matrix=matrix, cumulative_timers=timers)


def siqs_trace(log):
    collection = re.search(r'# siqs collection (?:(\d+)m )?([\d.]+)s \(target reached\)', log)
    matrix = re.search(r'# siqs matrix: (\d+) rows x (\d+) columns, (\d+) nonzeros', log)
    stages = re.search(r'# siqs solve: matrix ([\d.]+)s, Lanczos ([\d.]+)s, dependencies ([\d.]+)s', log)
    require(collection and matrix and stages, 'Incomplete SIQS trace')
    return dict(collection_s=60*int(collection[1] or 0)+float(collection[2]),
                matrix_rows=int(matrix[1]), matrix_columns=int(matrix[2]), nonzeros=int(matrix[3]),
                matrix_s=float(stages[1]), lanczos_s=float(stages[2]), dependencies_s=float(stages[3]))


def read_logs(directory, summary):
    require(json.loads((directory/'summary.json').read_text()) == summary,
            'Raw logs belong to a different summary')
    traces = {}
    for i, row in enumerate(summary['runs']):
        engine = row['engine']
        folder = directory / f'{i}-{engine}'
        require(json.loads((folder/'result.json').read_text()) == row, 'Wrong trial record')
        stdout = (folder/'stdout.txt').read_bytes()
        factors = stdout.decode().strip().splitlines()[-1].split(':')[-1].split()
        require(sorted(map(int, factors)) == sorted(map(int, row['factors'])), 'Wrong log factors')
        raw = (folder/'stderr.txt').read_bytes() if engine == 'gnfs' else stdout
        parse = gnfs_trace if engine == 'gnfs' else siqs_trace
        traces[engine] = dict(sha256=hashlib.sha256(raw).hexdigest(), **parse(raw.decode()))
    return traces


def audit(summary, directory=None):
    checked = review(summary)
    meta, rows = summary['machine'], summary['runs']
    require(len(rows) == 2, 'Expected one pair for this analysis')
    require(summary['comparison']['status'] == 'matched', 'Missing matched status')
    require(summary['comparison']['gnfs_over_siqs'] == checked['gnfs_divided_by_siqs'],
            'Recorded ratios differ from verified times')
    gnfs, siqs = rows
    for r in rows:
        cpu = r['cpu_delta']
        require(abs(cpu['usage_usec'] - cpu['system_usec'] - cpu['user_usec']) <= 2,
                'Inconsistent group CPU totals')
        require(math.isclose(r['cpu_s']/r['engine_s'], r['core_equivalents']),
                'Inconsistent core equivalents')
        if not meta['hosted']:
            times = [t for t, _ in r['power_samples']]
            require(times == sorted(times) and min(times) > 0 and times[-1] == r['wall_s'],
                    'Inconsistent power timeline')
    delta = {k: gnfs[k]-siqs[k] for k in ('wall_s','cpu_s','engine_s')}
    for kind in ('user', 'system'):
        field = kind + '_usec'
        delta[kind+'_cpu_s'] = (gnfs['cpu_delta'][field]-siqs['cpu_delta'][field])/1e6
    result = dict(verified=checked, gnfs_minus_siqs=delta,
                  cpu_ratio=gnfs['cpu_s']/siqs['cpu_s'],
                  occupancy_ratio_siqs_over_gnfs=siqs['core_equivalents']/gnfs['core_equivalents'],
                  inner_ratio=gnfs['engine_s']/siqs['engine_s'],
                  siqs_seconds_at_full_occupancy_fixed_cpu_cost=siqs['cpu_s']/meta['threads'],
                  siqs_wall_speedup_to_100=siqs['wall_s']/100)
    if directory:
        result['phases'] = read_logs(directory, summary)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('summary', type=Path)
    parser.add_argument('--logs', type=Path, help='Original pair-results directory')
    args = parser.parse_args()
    print(json.dumps(audit(json.loads(args.summary.read_text()), args.logs), indent=2))
