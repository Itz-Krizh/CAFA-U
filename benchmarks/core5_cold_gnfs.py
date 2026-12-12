"""Time one fresh 320-bit CADO run via the pinned Core V Docker adapter (WSL/Linux)."""
import argparse
import json
import math
from pathlib import Path
import sys
import time

from core5_sub100_bench import verify_factors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('modulus', type=Path)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--threads', type=int, default=8)
    parser.add_argument('--seconds', type=float, default=900)
    args = parser.parse_args()
    if not 1 <= args.threads <= 8 or not math.isfinite(args.seconds) or args.seconds <= 0:
        parser.error("expected 1 to 8 threads and a finite positive budget")
    n = int(args.modulus.read_text())
    if n <= 0 or n.bit_length() != 320 or n % 2 == 0:
        parser.error("expected a positive odd 320-bit composite")
    if not sys.platform.startswith('linux'):
        parser.error('requires Linux or WSL with a running Docker daemon')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
    from cafa_v import IMAGE, gnfs_split
    start = time.monotonic()
    root = args.directory.resolve()
    root.mkdir()
    factors, event = gnfs_split(n, args.threads, start + args.seconds, root)
    if event['resumed']:
        raise RuntimeError('unexpected resumed run')
    verified = event['status'] == 'split' and verify_factors(n, factors)
    wall = time.monotonic() - start
    result = dict(n=str(n), image=IMAGE, threads=args.threads, budget_s=args.seconds,
                  factors=list(map(str, factors)), engine=event,
                  status='verified' if verified else ('timeout' if event['status'] == 'timeout' else 'unverified'),
                  verified_wall_s=wall, sub100=verified and wall < 100)
    (root / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result), flush=True)
    return 0 if verified else 1


if __name__ == '__main__':
    raise SystemExit(main())