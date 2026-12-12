"""Post-run Lucas certificates. Checking needs only Python and the original N."""
import argparse
import json
import math
from pathlib import Path
import subprocess


def check_node(n, factors, a):
    return (1 < a < n and math.prod(factors) == n - 1 and
            pow(a, n - 1, n) == 1 and
            all(math.gcd(pow(a, (n - 1) // q, n) - 1, n) == 1 for q in set(factors)))


def check(n, certificate):
    primes = {2}
    for item in certificate['nodes']:
        v, factors, witness = int(item['p']), list(map(int, item['p_minus_one'])), item['a']
        if not set(factors) <= primes or not check_node(v, factors, witness):
            raise ValueError(f'failed proof at {v}')
        primes.add(v)
    p, q = map(int, certificate['factors'])
    if not (p in primes and q in primes and p != q and p*q == n and
            p.bit_length() == q.bit_length() == 160 and n.bit_length() == 320):
        raise ValueError('incorrect or unbalanced split')


def build(result, program):
    if result['status'] != 'verified':
        raise ValueError('need a finished run')
    nodes = []
    done = {2}
    def prove(n):
        if n in done:
            return
        # This helper is used only to construct a proof. The checker
        # makes no primality assumptions about the helper's output.
        line = subprocess.check_output([program, str(n - 1)], text=True, timeout=30).strip()
        left, right = line.split(':')
        factors = list(map(int, right.split()))
        if int(left) != n - 1 or min(factors) < 2 or math.prod(factors) != n - 1:
            raise ValueError('invalid helper factorization')
        for q in sorted(set(factors)):
            prove(q)
        a = next(a for a in range(2, min(n, 10000)) if check_node(n, factors, a))
        nodes.append(dict(p=str(n), p_minus_one=list(map(str, factors)), a=a))
        done.add(n)
    for p in result['factors']:
        prove(int(p))
    return dict(factors=result['factors'], nodes=nodes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('modulus', type=Path)
    parser.add_argument('certificate', type=Path)
    parser.add_argument('--build', nargs=2, metavar=('RESULT_JSON', 'MSIQS'))
    args = parser.parse_args()
    n = int(args.modulus.read_text())
    if args.build:
        path, program = map(Path, args.build)
        certificate = build(json.loads(path.read_text()), program.resolve(strict=True))
        check(n, certificate)
        with args.certificate.open('x') as f:
            json.dump(certificate, f, indent=2)
            f.write('\n')
    check(n, json.loads(args.certificate.read_text()))
    print("Proved two distinct 160-bit primes and the exact 320-bit product.")


if __name__ == '__main__':
    main()