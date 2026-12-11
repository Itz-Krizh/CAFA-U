#!/usr/bin/env python3
"""Measure SIQS yield from prime-power scores and a batch cofactor filter."""

import argparse
from array import array
from collections import defaultdict, deque
import heapq
import json
import math
import statistics
import time

from core5_opencl_host import OpenCL
from core5_opencl_polynomial import (KERNEL, TILE, factor_base, polynomial_from_roots,
                                    primes_through, square_root_mod)
from core5_opencl_relations import (LARGE_PRIME, RECOVERY, RelationSieve, is_prime,
                                   large_primes, score_reference)
from core5_siqs_sprint import N, P, Q


def power_strikes(polynomial, entries, size):
    a, b, c = polynomial
    strikes = []
    for p, first, second, weight in entries:
        if p > 127:
            break
        roots = {(i - size // 2) % p for i in (first, second)}
        modulus = p
        while roots and modulus * p <= 262144:
            larger = modulus * p
            lifted = set()
            for x in roots:
                value = (a * x + b) * x + c
                if p == 2:
                    for y in (x, x + modulus):
                        if ((a * y + b) * y + c) % larger == 0:
                            lifted.add(y)
                else:
                    derivative = (2 * a * x + b) % p
                    if derivative:
                        lifted.add(x + modulus * ((-value // modulus) * pow(derivative, -1, p) % p))
                    elif value % larger == 0:
                        lifted.update(x + offset * modulus for offset in range(p))
            for root in sorted(lifted):
                if ((a * root + b) * root + c) % larger:
                    raise RuntimeError("invalid prime-power hit")
                start = (root + size // 2) % larger
                strikes.append((larger, start, start, weight))
            roots, modulus = lifted, larger
    return strikes


def normalize(scores, polynomial):
    a, b, c = polynomial
    x = -len(scores) // 2
    norm = (a * x + b) * x + c
    delta = 2 * a * x + a + b
    output = array("i")
    for score in scores:
        output.append(score - round(8 * math.log2(abs(norm))))
        norm += delta
        delta += 2 * a
    return output


def multiplier_roots(bound, modulus):
    roots = []
    for p in primes_through(bound):
        residue = modulus % p
        if p == 2 or residue == 0 or pow(residue, (p - 1) // 2, p) == 1:
            roots.append((p, square_root_mod(residue, p) if residue else 0))
    return roots


def multiplier_polynomial(roots, size, signs, modulus, step):
    target = math.isqrt(modulus * 2) // (size // 2) if step == 1 else math.isqrt(modulus) // size
    start = max(3, int(target ** (1 / 9)))
    chosen = [(p, r) for p, r in roots if p >= start and r][:9]
    if len(chosen) != 9:
        raise ValueError("factor base is too small for the polynomial")
    a = math.prod(p for p, _ in chosen)
    excluded = {p for p, _ in chosen}
    b = 0
    for j, (p, root) in enumerate(chosen):
        coefficient = (a // p) * pow(a // p, -1, p)
        b += (-root if signs >> j & 1 else root) * coefficient
    b %= a
    if step == 2 and b % 2 == 0:
        b += a
    c, rem = divmod(b * b - modulus, step * step * a)
    if rem:
        raise RuntimeError("invalid polynomial")
    linear = 2 * b // step
    entries = []
    for p, root in roots:
        if p in excluded:
            continue
        if p == 2 and step == 2:
            hits = [(x + size // 2) % 2 for x in (0, 1) if ((a * x + linear) * x + c) % 2 == 0]
            if hits:
                entries.append((2, hits[0], hits[-1], 8))
        else:
            inverse = pow(step * a, -1, p)
            entries.append((p, ((root - b) * inverse + size // 2) % p,
                            ((-root - b) * inverse + size // 2) % p,
                            round(8 * math.log2(p))))
    return (a, linear, c), entries


def select(scores, target):
    cutoff = heapq.nlargest(target, scores)[-1]
    return {i for i, score in enumerate(scores) if score >= cutoff}


def extract(polynomial, entries, size, positions):
    a, b, c = polynomial
    remainders = {i: abs((a * (i - size // 2) + b) * (i - size // 2) + c)
                  for i in positions}
    for p, first, second, _ in entries:
        for root in {first, second}:
            for i in range(root, size, p):
                if i in remainders:
                    value = remainders[i]
                    if value % p:
                        raise RuntimeError("invalid root encountered during exact division")
                    while value % p == 0:
                        value //= p
                    remainders[i] = value
    return remainders


def product_tree(values):
    tree = [values]
    while len(tree[-1]) > 1:
        level = tree[-1]
        parents = [level[i] * level[i + 1] for i in range(0, len(level) - 1, 2)]
        if len(level) % 2:
            parents.append(level[-1])
        tree.append(parents)
    return tree


def batch_divisors(values, product):
    if not values:
        return []
    tree = product_tree(values)
    remainders = [product % tree[-1][0]]
    for level in reversed(tree[:-1]):
        remainders = [remainders[i // 2] % modulus for i, modulus in enumerate(level)]
    return [math.gcd(value, rest) for value, rest in zip(values, remainders)]


def certify_split(value, g, bound):
    if not 1 < g <= value:
        return None
    first = large_primes(g, bound)
    if first is None:
        return None
    second = large_primes(value // g, bound)
    if second is None or len(first) + len(second) > 3:
        return None
    factors = first + second
    if math.prod(factors) != value:
        raise RuntimeError("invalid factor product after cofactor screening")
    return factors


def cofactor_screen(remainders, bound, prime_product, pminus1=None):
    filtered = {}
    batch_hits = set()
    pminus_hits = set()
    eligible = [(i, value) for i, value in remainders.items()
                if bound < value <= LARGE_PRIME ** 3]
    divisors = batch_divisors([value for _, value in eligible], prime_product)
    for (i, value), g in zip(eligible, divisors):
        if g != 1:
            batch_hits.add(i)
            factors = certify_split(value, g, bound)
            if factors is not None:
                filtered[i] = factors
        if pminus1 is not None and i not in filtered:
            d = math.gcd(pow(2, pminus1, value) - 1, value)
            if 1 < d < value:
                pminus_hits.add(i)
                factors = certify_split(value, d, bound)
                if factors is not None:
                    filtered[i] = factors
    for i, value in remainders.items():
        if i not in filtered:
            factors = large_primes(value, bound)
            if factors is not None:
                filtered[i] = factors
    return filtered, batch_hits, pminus_hits


def peel_singletons(partials):
    """Count relations remaining after removing singleton large-prime columns."""
    incidence = defaultdict(set)
    columns = []
    for index, factors in enumerate(partials):
        parity = {p for p in factors if factors.count(p) % 2}
        columns.append(parity)
        for p in parity:
            incidence[p].add(index)
    singletons = deque(p for p, rows in incidence.items() if len(rows) == 1)
    removed = set()
    while singletons:
        prime = singletons.popleft()
        rows = incidence[prime]
        if len(rows) != 1:
            continue
        row = next(iter(rows))
        removed.add(row)
        for column in columns[row]:
            incident = incidence[column]
            incident.remove(row)
            if len(incident) == 1:
                singletons.append(column)
    return [i for i in range(len(partials)) if i not in removed]


def factor_over_base(value, base):
    factors = {}
    for prime, _ in base:
        if value == 1:
            break
        while value % prime == 0:
            factors[prime] = factors.get(prime, 0) + 1
            value //= prime
    if value != 1:
        raise RuntimeError("known factor-base component did not factor over the base")
    return factors


def relation_certificate(lhs, a, norm, residual, partial, modulus, step, base):
    left = lhs * pow(step, -1, modulus) % modulus
    factors = factor_over_base(a * (abs(norm) // residual), base)
    if norm < 0:
        factors[-1] = 1
    for prime in partial:
        factors[prime] = factors.get(prime, 0) + 1
    right = math.prod(pow(p, exponent) for p, exponent in factors.items())
    if right != a * norm or (left * left - right) % modulus:
        raise RuntimeError("invalid relation certificate")
    return left, factors


def try_dependency_split(modulus, relations):
    columns = {}
    basis = {}
    dependencies = 0
    for index, (_, factors) in enumerate(relations):
        parity = 0
        for prime, exponent in factors.items():
            if exponent % 2:
                column = columns.setdefault(prime, len(columns))
                parity ^= 1 << column
        provenance = 1 << index
        while parity:
            pivot = parity.bit_length() - 1
            if pivot not in basis:
                basis[pivot] = parity, provenance
                break
            row, used = basis[pivot]
            parity ^= row
            provenance ^= used
        else:
            dependencies += 1
            lhs, rhs = 1, 1
            combined = defaultdict(int)
            while provenance:
                bit = provenance & -provenance
                source = bit.bit_length() - 1
                value, exponents = relations[source]
                lhs = lhs * value % modulus
                for prime, exponent in exponents.items():
                    combined[prime] += exponent
                provenance ^= bit
            for prime, exponent in combined.items():
                if exponent % 2:
                    raise RuntimeError("matrix dependency has an odd exponent")
                rhs = rhs * pow(prime, exponent // 2, modulus) % modulus
            if (lhs * lhs - rhs * rhs) % modulus:
                raise RuntimeError("dependency failed square congruence")
            for candidate in (lhs - rhs, lhs + rhs):
                divisor = math.gcd(modulus, candidate)
                if 1 < divisor < modulus:
                    return sorted((divisor, modulus // divisor)), dependencies
    return [], dependencies


def residues_from_hits(polynomial, size, entries, hits):
    a, b, c = polynomial
    remainders = {}
    for i, indices in hits.items():
        x = i - size // 2
        norm = abs((a * x + b) * x + c)
        for index in indices:
            p = entries[index][0]
            if norm % p:
                raise RuntimeError("GPU returned an invalid prime strike")
            while norm % p == 0:
                norm //= p
        remainders[i] = norm
    return remainders


def run_opencl(args, started, base, prime_product, pminus1):
    size = args.tiles * TILE
    polynomial, entries = polynomial_from_roots(base, size)
    cutoffs = []
    relations, partials, times = [], [], []
    status = "sample_exhausted"
    previous = candidate_count = completed = 0
    with OpenCL(KERNEL + RECOVERY, args.opencl) as device:
        sieve = RelationSieve(device, args.tiles, len(entries), min(size, args.candidates * 8 + 64))
        for index in range(args.polynomials):
            if time.perf_counter() - started >= 100:
                status = "budget_exhausted"
                break
            block, order = divmod(index, 256)
            signs = order ^ (order >> 1)
            rotation = None
            if order == 0:
                offset = block * 9
                polynomial, entries = polynomial_from_roots(base, size, offset=offset)
                a, deltas = sieve.prepare_family(base, entries, offset)
                b = polynomial[1] // 2
                cutoff = heapq.nlargest(args.candidates, score_reference(entries, size))[-1]
                cutoffs.append(cutoff)
            else:
                changed = signs ^ previous
                bit = changed.bit_length() - 1
                direction = 1 if signs & changed else -1
                wrap, b = divmod(b + direction * deltas[bit], a)
                rotation = (bit, direction, wrap)
            previous = signs
            c, rem = divmod(b * b - N, a)
            if rem:
                raise RuntimeError("invalid GPU polynomial")
            polynomial = (a, 2 * b, c)
            hits, _, pipeline = sieve.collect(cutoff, rotation=rotation, fused=True)
            times.append(pipeline)
            candidates = residues_from_hits(polynomial, size, entries, hits)
            verified, _, _ = cofactor_screen(candidates, args.bound, prime_product, pminus1)
            for i, factors in verified.items():
                if any(not is_prime(p) for p in factors):
                    raise RuntimeError("invalid relation cofactor")
                x = i - size // 2
                norm = (a * x + 2 * b) * x + c
                certificate = relation_certificate(a * x + b, a, norm, candidates[i], factors, N, 1, base)
                relations.append(certificate)
                partials.append(factors)
            completed += 1
            candidate_count += len(candidates)
    survivors = peel_singletons(partials)
    factors, dependencies = try_dependency_split(N, [relations[i] for i in survivors])
    if factors and factors != [P, Q]:
        raise RuntimeError("factorization disagrees with the synthetic ground truth")
    elapsed = time.perf_counter() - started
    return {"device": device.device, "bits": N.bit_length(), "status": "complete" if factors else status,
            "polynomials": completed, "positions_per_polynomial": size, "families": len(cutoffs), "cutoffs": cutoffs,
            "candidates": candidate_count, "verified_relations": len(relations),
            "after_singleton_peel": len(survivors), "square_dependencies": dependencies,
            "median_opencl_pass_s": statistics.median(times) if times else None,
            "elapsed_s": elapsed, "factors": [str(p) for p in factors],
            "under_100_s": bool(factors and elapsed < 100)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--polynomials", type=int, default=16)
    parser.add_argument("--tiles", type=int, default=64)
    parser.add_argument("--bound", type=int, default=1100000)
    parser.add_argument("--candidates", type=int, default=512)
    parser.add_argument("--multiplier", type=int, choices=(1, 155), default=1)
    parser.add_argument("--double-step", action="store_true")
    parser.add_argument("--pminus1", type=int, default=0)
    parser.add_argument("--batch-factor", type=int, default=2)
    parser.add_argument("--opencl", choices=("gpu", "cpu"))
    args = parser.parse_args()
    if not (1 <= args.polynomials <= 2048 and 1 <= args.tiles <= 128
            and 70000 <= args.bound <= 6000000
            and 1 <= args.candidates <= min(4096, args.tiles * TILE)
            and 0 <= args.pminus1 <= 4096 and 2 <= args.batch_factor <= 8
            and args.bound * args.batch_factor <= 22000000):
        parser.error("invalid benchmark sizes")
    if args.opencl and (args.multiplier != 1 or args.double_step):
        parser.error("the resident OpenCL family requires multiplier 1 and a single step")
    started = time.perf_counter()
    modulus = N * args.multiplier
    step = 2 if args.double_step else 1
    if step == 2 and (args.multiplier == 1 or modulus % 4 != 1):
        parser.error("double step requires multiplier 155 and modulus congruent to 1 mod 4")
    base = factor_base(args.bound) if args.multiplier == 1 else multiplier_roots(args.bound, modulus)
    small_primes = [p for p in primes_through(args.batch_factor * args.bound) if p > args.bound]
    prime_product = product_tree(small_primes)[-1][0]
    pminus1 = math.lcm(*range(1, args.pminus1 + 1)) if args.pminus1 else None
    if args.opencl:
        print(json.dumps(run_opencl(args, started, base, prime_product, pminus1)))
        return
    size = args.tiles * TILE
    modes = {name: [0] * 7 for name in ("prime", "prime-power", "normalized")}
    retained = {name: [] for name in modes}
    certificates = {name: [] for name in modes}
    for j in range(args.polynomials):
        signs = j ^ (j >> 1)
        if args.multiplier == 1:
            polynomial, entries = polynomial_from_roots(base, size, signs)
        else:
            polynomial, entries = multiplier_polynomial(base, size, signs, modulus, step)
        plain = score_reference(entries, size)
        powers = power_strikes(polynomial, entries, size)
        boosted = array("I", plain)
        for prime_power, pos, _, weight in powers:
            for i in range(pos, size, prime_power):
                boosted[i] += weight
        shortlists = {name: select(scores, args.candidates)
                      for name, scores in (("prime", plain), ("prime-power", boosted),
                                           ("normalized", normalize(boosted, polynomial)))}
        remainders = extract(polynomial, entries, size, set.union(*shortlists.values()))
        verified, batch_hits, pminus_hits = cofactor_screen(remainders, args.bound, prime_product, pminus1)
        a, b, c = polynomial
        ready = {}
        for i, factors in verified.items():
            if math.prod(factors) != remainders[i] or any(not is_prime(p) for p in factors):
                raise RuntimeError("incorrect residual factorization")
            x = i - size // 2
            lhs = step * (a * x) + step * b // 2
            norm = (a * x + b) * x + c
            if lhs * lhs - modulus != step * step * a * norm:
                raise RuntimeError("incorrect polynomial")
            ready[i] = relation_certificate(lhs, a, norm, remainders[i], factors, N, step, base)
        for name, positions in shortlists.items():
            mode = modes[name]
            mode[0] += len(positions)
            mode[1] += len(positions & batch_hits)
            mode[2] += len(positions & pminus_hits)
            for i in positions & verified.keys():
                factors = verified[i]
                mode[3 + len(factors)] += 1
                retained[name].append(factors)
                certificates[name].append(ready[i])
    names = ("candidates", "batch_hits", "pminus1_hits", "smooth", "one_large_prime",
             "two_large_primes", "three_large_primes")
    profiles = {}
    verified_factors = []
    for name, values in modes.items():
        survivors = peel_singletons(retained[name])
        factors, dependencies = try_dependency_split(N, [certificates[name][i] for i in survivors])
        profiles[name] = {**dict(zip(names, values)), "after_singleton_peel": len(survivors),
                          "square_dependencies": dependencies}
        if factors:
            if factors != [P, Q]:
                raise RuntimeError("factorization disagrees with the synthetic ground truth")
            verified_factors = factors
    elapsed = time.perf_counter() - started
    print(json.dumps({"bits": N.bit_length(), "polynomials": args.polynomials,
                      "positions_per_polynomial": size, "factor_base_bound": args.bound,
                      "multiplier": args.multiplier, "step": step, "pminus1": args.pminus1,
                      "batch_bound": args.batch_factor * args.bound, "elapsed_s": elapsed,
                      "factors": [str(p) for p in verified_factors],
                      "under_100_s": bool(verified_factors and elapsed < 100),
                      "profiles": profiles}))


if __name__ == "__main__":
    main()
