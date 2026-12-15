"""Compare equal work on native Windows. No result of this screen is a factorization."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ORDER = ('control', 'window', 'window', 'control')
CAP = 131072
THRESHOLD = 0.90


def check(condition, message):
    if not condition:
        raise ValueError(message)


def capture(pattern, log):
    values = re.findall(pattern, log, re.M)
    check(len(values) == 1, 'Missing or ambiguous engine counter ' + pattern)
    return [int(v) for v in values[0]]


def trial(directory, variant):
    r = json.loads((directory / 'result.json').read_text())
    raw = (directory / 'engine.log').read_bytes()
    log = raw.decode(errors='replace')
    check(r['program'] == f'cafa-{variant}.exe' and r['status'] == 'work_limit'
          and not r['factors'] and not r['sub100'], 'Unexpected exit')
    check(r['threads'] == 8 and r['core_class'] == 'all'
          and r['scheduling']['after'] == [1, 1, 0], 'Wrong scheduling')
    check(r['n'] == (HERE / 'core5_sub100_development.txt').read_text().strip(),
          'Expected the development composite')
    check(r['settings'] == dict(pair_scale=1, pair_confirmed=True, block_kib=None,
                               sparse_avx2=False, fb_scale=1.0, polynomials=CAP),
          'Configuration mismatch')
    final = r['final_sample']
    samples = [r['power']] + [s['power'] for s in r['process_samples']] + [final['power']]
    good_power = all(s == {'ac': 'online', 'battery_saver': False} for s in samples)
    marker = re.findall(r'^# cafa window 16 first (\d+) end (\d+) runs (\d+) length (\d+)', log, re.M)
    check(len(marker) == int(variant == 'window'), 'Unexpected window activation')
    families, polys, candidates, useful = capture(
        r'^# siqs used (\d+) families, (\d+) polynomials, (\d+) candidates, (\d+) LP-free', log)
    smooth, one, two = capture(r'^# siqs accepted (\d+) smooth, (\d+) one-LP, (\d+) two-LP', log)
    rank, labels = capture(r'^# siqs LP combination rank (\d+) across (\d+) labels', log)
    originals = smooth + one + two
    check(polys == CAP and originals-rank == useful and r['prefix'] ==
          dict(polynomials=CAP, raw_relations=originals, lp_free=useful, target=62431),
          'Incomplete or inconsistent prefix')
    counts = dict(families=families, polynomials=polys, candidates=candidates,
                  smooth=smooth, one_lp=one, two_lp=two, originals=originals,
                  rank=rank, labels=labels, lp_free=useful)
    return dict(variant=variant, exe_sha256=r['sha256'], log_sha256=hashlib.sha256(raw).hexdigest(),
                wall_s=r['engine_wall_s'], cpu_s=final['process_cpu_s'],
                peak_bytes=final['peak_working_set_bytes'], power_samples=len(samples),
                ac_without_saver=good_power, counts=counts,
                window=list(map(int, marker[0])) if marker else None)


def summarize(rows):
    check([x['variant'] for x in rows] == list(ORDER), 'Wrong sequence')
    for i, j in ((0, 3), (1, 2)):
        check(rows[i]['exe_sha256'] == rows[j]['exe_sha256'], 'Executable changed')
    check(all(x['counts'] == rows[0]['counts'] for x in rows), 'Different mathematical work')
    ratios = {k: [rows[i][k]/rows[j][k] for i, j in ((1, 0), (2, 3))]
              for k in ('wall_s', 'cpu_s')}
    eligible = all(x['ac_without_saver'] for x in rows)
    return dict(kind='incomplete native Windows development prefixes', trials=rows,
                consistent_power=eligible, window_over_control=ratios,
                mean_of_paired_ratios={k: statistics.mean(v) for k, v in ratios.items()},
                advance_to_full=eligible and all(max(v) <= THRESHOLD for v in ratios.values()))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('binaries', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--review', action='store_true', help='Only check existing trial directories')
    args = p.parse_args()
    if not args.review:
        args.output.mkdir()
    rows = []
    for i, variant in enumerate(ORDER):
        dest = args.output / f'{i}-{variant}'
        if not args.review:
            subprocess.run([sys.executable, str(HERE / 'core5_native_windows.py'),
                            str(args.binaries / f'cafa-{variant}.exe'),
                            str(HERE / 'core5_sub100_development.txt'), str(dest),
                            '--threads', '8', '--seconds', '150', '--high-qos',
                            '--polynomials', str(CAP)], check=True)
        rows.append(trial(dest, variant))
        check(rows[-1]['counts'] == rows[0]['counts'], 'Prefix counts differ')
    data = json.dumps(summarize(rows), indent=2)
    if not args.review:
        (args.output / 'screen.json').write_text(data + '\n')
    print(data)


if __name__ == '__main__':
    main()
