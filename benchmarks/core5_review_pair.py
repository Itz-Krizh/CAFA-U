"""Independently validate an exported Core V summary before comparing costs."""
import json
import math
from pathlib import Path
import sys

from core5_lucas import check

HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def review(summary):
    meta, runs = summary['machine'], summary['runs']
    n = int((HERE/'core5_sub100_development.txt').read_text())
    proof = json.loads((HERE/'core5_dev_lucas.json').read_text())
    check(n, proof)
    require(str(n) == meta['n'], 'Wrong development case')
    require(meta['hosted'] in (True, False), 'Missing host identity')
    count = 4 if meta['hosted'] else 8
    expected = ['gnfs','siqs']
    require(meta['order'] in (expected,expected+expected[::-1]), 'Wrong test order')
    require([r['engine'] for r in runs] == meta['order'], 'Incomplete pair')
    limits = meta['limits']
    q, period = map(int,limits['cpu_max'])
    require(meta['threads'] == count and limits['affinity'] == list(range(count))
            and q == period*count and period > 0, 'Processor limits differ')
    require(int(limits['memory_max']) == 8 << 30 and limits['swap_max'] in (None,'0'),
            'Incorrect memory limits')
    if not meta['hosted']:
        require('256V' in limits['cpu'] and meta['power']['ac'] == 'Online'
                and '256V' in meta['power']['cpu'] and meta['power']['plan'],
                'Laptop power or hardware identity missing')
    expected_factors = sorted(map(int, proof['factors']))
    for r in runs:
        require(r['status'] == 'verified' and r['eligible']
                and r['returncode'] == r['exit_code'] == 0, 'Incomplete run')
        require(sorted(map(int,r['factors'])) == expected_factors, 'Split differs from proof')
        require(r['limits'] == limits, 'Limits changed')
        if not meta['hosted']:
            require(r['power_samples'] and all(v == meta['power'] for _,v in r['power_samples']),
                    'Power change or missing reading')
        require(0 < r['engine_s'] <= r['wall_s'] <= meta['budget_s'], 'Invalid wall time')
        require(0 < r['cpu_s'] and math.isclose(r['cpu_s'],r['cpu_delta']['usage_usec']/1e6),
                'CPU accounting error')
        require(0 < r['memory_peak_bytes'], 'Missing memory counter')
    output = []
    for i in range(0,len(runs),2):
        pair = {r['engine']:r for r in runs[i:i+2]}
        ratios = {key:pair['gnfs'][key]/pair['siqs'][key] for key in ('wall_s','cpu_s')}
        if all(r['peak_method']=='cgroup' for r in pair.values()):
            ratios['memory_peak_bytes'] = pair['gnfs']['memory_peak_bytes']/pair['siqs']['memory_peak_bytes']
        output.append(ratios)
    return dict(environment='hosted' if meta['hosted'] else 'laptop',
                gnfs_divided_by_siqs=output,
                laptop_sub100=[] if meta['hosted'] else [r['engine'] for r in runs if r['wall_s'] < 100])


if __name__ == '__main__':
    print(json.dumps(review(json.loads(Path(sys.argv[1]).read_text())),indent=2))
