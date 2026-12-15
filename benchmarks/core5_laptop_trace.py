"""Audit the 414.120 s laptop pair against concatenated GNFS stderr and SIQS stdout."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from core5_costs import audit, gnfs_trace, require, siqs_trace

HERE = Path(__file__).resolve().parent


def capture(pattern, text):
    rows = re.findall(pattern, text, re.M)
    require(len(rows) == 1, 'Missing or ambiguous trace field ' + pattern)
    return tuple(map(int, rows[0]))


def parse(raw):
    summary = json.loads((HERE / 'core5_pair_laptop.json').read_text())
    audit(summary)
    n = summary['machine']['n']
    gnfs, siqs = summary['runs']
    a, b = raw.decode().replace('\r\n', '\n').split('# psiqs 8 workers, asynchronous family collection\n')
    require('Factoring ' + n + '\n' in a and '# siqs trying ' + n + ' (320 bits)\n' in b,
            'Composite mismatch')
    for row, factors in [(gnfs, capture(r'^Info:Square Root: Factors: (\d+) (\d+)$', a)),
                          (siqs, capture('^' + n + r': (\d+) (\d+)$', b))]:
        require(sorted(factors) == sorted(map(int, row['factors'])), 'Different factor pair')
    cado = gnfs_trace(a)
    qs = siqs_trace(b)
    families, polys, candidates, useful = capture(
        r'^# siqs used (\d+) families, (\d+) polynomials, (\d+) candidates, (\d+) LP-free relations$', b)
    smooth, one, two = capture(r'^# siqs accepted (\d+) smooth, (\d+) one-LP, (\d+) two-LP$', b)
    rank, labels = capture(r'^# siqs LP combination rank (\d+) across (\d+) labels$', b)
    count, target, originals = capture(r'^# siqs relations (\d+)/(\d+) LP-free, (\d+) originals$', b)
    require(count == useful == originals-rank and smooth+one+two == originals and count >= target,
            'Inconsistent SIQS graph')
    progress = []
    for m, s, free, goal, raw_count in re.findall(
            r'^# siqs (?:(\d+)m )?(\d+)s of est .*?\. (\d+)/(\d+) LP-free, (\d+) orig,', b, re.M):
        t = int(m or 0)*60+int(s)
        previous = progress[-1] if progress else dict(s=0, lp_free=0, originals=0)
        require(previous['s'] < t <= qs['collection_s'] and int(goal) == target and
                previous['lp_free'] <= int(free) <= useful and
                previous['originals'] <= int(raw_count) <= originals, 'Nonmonotone collection log')
        progress.append(dict(s=t, lp_free=int(free), originals=int(raw_count)))
    require(progress, 'No collection progress recorded')
    qs.update(progress=progress, families=families, polynomials=polys, candidates=candidates, originals=originals,
              smooth=smooth, one_lp=one, two_lp=two, rank=rank, labels=labels,
              lp_free=useful, target=target)
    return dict(source='Operator-supplied concatenation of GNFS stderr and SIQS stdout',
                sha256=sha256(raw).hexdigest(), gnfs=cado, siqs=qs)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('combined', type=Path)
    print(json.dumps(parse(p.parse_args().combined.read_bytes()), indent=2))
