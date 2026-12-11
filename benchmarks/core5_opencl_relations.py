#!/usr/bin/env python3
"""Recover and verify SIQS relations from real OpenCL sieve hits."""

import argparse
from array import array
from ctypes import c_int
import heapq
import json
import math
import statistics
import time

from core5_siqs_sprint import N
from core5_opencl_polynomial import (GROUP, KERNEL, TILE, factor_base,
                                    polynomial_from_roots, polynomial_prime_target,
                                    polynomial_terms)
from core5_opencl_host import OpenCL, uint

MAX_HITS = 64
LARGE_PRIME = 218095855
BUCKET_CAPACITY = 8192

RECOVERY = r"""
#define MAX_HITS 64

inline uint shift_root(uint root, int delta, int prime) {
    int next = (int)root + delta;
    if (next < 0) next += prime;
    if (next >= prime) next -= prime;
    return (uint)next;
}

__kernel void rotate_roots(__global uint4 *roots, __global const uint *corrections,
                           uint nroots, uint width, uint bit, int direction, int wrap) {
    const uint i = get_global_id(0);
    if (i >= nroots) return;
    uint4 entry = roots[i];
    const int delta = direction * (int)corrections[i * width + bit] + wrap;
    entry.y = shift_root(entry.y, delta, (int)entry.x);
    entry.z = shift_root(entry.z, delta, (int)entry.x);
    roots[i] = entry;
}

__kernel void tag(__global const uint *scores, uint cutoff, uint capacity,
                  __global uint *map, __global uint *positions, __global uint *count) {
    const uint i = get_global_id(0);
    map[i] = 0;
    if (scores[i] < cutoff) return;
    const uint next = atomic_inc((volatile __global uint *)count);
    if (next < capacity) {
        map[i] = next + 1;
        positions[next] = i;
    }
}

inline void record(uint slot, __global uint *counts, __global uint *hits, uint prime_index) {
    if (slot == 0) return;
    const uint offset = slot - 1;
    const uint next = atomic_inc((volatile __global uint *)(counts + offset));
    if (next < MAX_HITS) hits[offset * MAX_HITS + next] = prime_index;
}

__kernel void recover(__global const uint4 *roots, uint nroots, uint root_stride,
                      __global const uint *map, __global uint *counts, __global uint *hits) {
    const uint linear = get_global_id(0);
    const uint index = linear % root_stride;
    if (index >= nroots) return;
    const uint first = (linear / root_stride) * TILE;
    const uint4 entry = roots[index];
    const uint p = entry.x, base = first % p;
    const uint a = entry.y >= base ? entry.y - base : entry.y + p - base;
    const uint b = entry.z >= base ? entry.z - base : entry.z + p - base;
    for (uint j = a; j < TILE; j += p) record(map[first + j], counts, hits, index);
    if (a != b) {
        for (uint j = b; j < TILE; j += p) record(map[first + j], counts, hits, index);
    }
}

inline void bucket_strike(uint position, uint prime_index, uint stride,
                          __global uint *sizes, __global uint *buckets, __global uint *status) {
    const uint tile = position / TILE;
    const uint offset = atomic_inc((volatile __global uint *)(sizes + tile));
    if (offset < stride)
        buckets[tile * stride + offset] = prime_index * TILE + position % TILE;
    else
        atomic_or((volatile __global uint *)status, 1u);
}

__kernel void scatter_sparse(__global const uint4 *roots, uint first_sparse, uint nroots,
                             uint size, uint stride, __global uint *sizes,
                             __global uint *buckets, __global uint *status) {
    const uint index = first_sparse + get_global_id(0);
    if (index >= nroots) return;
    const uint4 entry = roots[index];
    for (uint pos = entry.y; pos < size; pos += entry.x)
        bucket_strike(pos, index, stride, sizes, buckets, status + 1);
    if (entry.y != entry.z) {
        for (uint pos = entry.z; pos < size; pos += entry.x)
            bucket_strike(pos, index, stride, sizes, buckets, status + 1);
    }
}

__kernel void fused(__global const uint4 *roots, uint nscan, uint cutoff, uint capacity,
                    __global uint *positions, __global uint *count,
                    __global uint *counts, __global uint *hits, uint bucket_capacity,
                    __global const uint *sizes, __global const uint *buckets) {
    const uint tile = get_group_id(0), first = tile * TILE;
    const uint lane = get_local_id(0), stride = get_local_size(0);
    const uint bucket_size = bucket_capacity ? min(sizes[tile], bucket_capacity) : 0;
    const uint bucket_offset = tile * bucket_capacity;
    __local uint cells[TILE];
    for (uint i = lane; i < TILE; i += stride) cells[i] = 0;
    barrier(CLK_LOCAL_MEM_FENCE);
    for (uint index = lane; index < nscan; index += stride) {
        const uint4 entry = roots[index];
        const uint p = entry.x, base = first % p;
        const uint a = entry.y >= base ? entry.y - base : entry.y + p - base;
        const uint b = entry.z >= base ? entry.z - base : entry.z + p - base;
        for (uint j = a; j < TILE; j += p)
            atomic_add((volatile __local uint *)(cells + j), entry.w);
        if (a != b) {
            for (uint j = b; j < TILE; j += p)
                atomic_add((volatile __local uint *)(cells + j), entry.w);
        }
    }
    for (uint i = lane; i < bucket_size; i += stride) {
        const uint strike = buckets[bucket_offset + i];
        atomic_add((volatile __local uint *)(cells + strike % TILE), roots[strike / TILE].w);
    }
    barrier(CLK_LOCAL_MEM_FENCE);
    for (uint i = lane; i < TILE; i += stride) {
        uint slot = 0;
        if (cells[i] >= cutoff) {
            const uint next = atomic_inc((volatile __global uint *)count);
            if (next < capacity) {
                positions[next] = first + i;
                slot = next + 1;
            }
        }
        cells[i] = slot;
    }
    barrier(CLK_LOCAL_MEM_FENCE);
    for (uint index = lane; index < nscan; index += stride) {
        const uint4 entry = roots[index];
        const uint p = entry.x, base = first % p;
        const uint a = entry.y >= base ? entry.y - base : entry.y + p - base;
        const uint b = entry.z >= base ? entry.z - base : entry.z + p - base;
        for (uint j = a; j < TILE; j += p) record(cells[j], counts, hits, index);
        if (a != b) {
            for (uint j = b; j < TILE; j += p) record(cells[j], counts, hits, index);
        }
    }
    for (uint i = lane; i < bucket_size; i += stride) {
        const uint strike = buckets[bucket_offset + i];
        record(cells[strike % TILE], counts, hits, strike / TILE);
    }
}
"""


PRIME_WITNESSES = (2, 325, 9375, 28178, 450775, 9780504, 1795265022)
FIRST_THIRTEEN_PRIMES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)
# Sorenson and Webster, Strong Pseudoprimes to Twelve Prime Bases.
PRIME_WITNESS_LIMIT = 3317044064679887385961981


def is_prime(n):
    if n < 2:
        return False
    if n >= PRIME_WITNESS_LIMIT:
        raise ValueError("integer outside deterministic Miller–Rabin range")
    for p in FIRST_THIRTEEN_PRIMES:
        if n % p == 0:
            return n == p
    d = n - 1
    s = (d & -d).bit_length() - 1
    d >>= s
    witnesses = PRIME_WITNESSES if n < 1 << 64 else FIRST_THIRTEEN_PRIMES
    for base in witnesses:
        if base % n == 0:
            continue
        x = pow(base, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def large_primes(residual, bound):
    if residual == 1:
        return ()
    if residual <= bound or residual > LARGE_PRIME * LARGE_PRIME:
        return None
    if is_prime(residual):
        return (residual,) if residual <= LARGE_PRIME else None
    for constant in (1, 3):
        x = y = 2
        for _ in range(5000):
            x = (x * x + constant) % residual
            y = (y * y + constant) % residual
            y = (y * y + constant) % residual
            divisor = math.gcd(x - y, residual)
            if divisor != 1:
                other = residual // divisor
                if (bound < divisor <= LARGE_PRIME and bound < other <= LARGE_PRIME
                        and is_prime(divisor) and is_prime(other)):
                    return (divisor, other)
                break
    return None


def score_reference(entries, size):
    scores = array("I", [0]) * size
    for p, a, b, weight in entries:
        for start in {a, b}:
            for position in range(start, size, p):
                scores[position] += weight
    return scores


class RelationSieve:
    def __init__(self, device, tiles, nroots, capacity, family_bits=9, *, bucketed=False):
        self.device = device
        self.size = tiles * TILE
        self.tiles = tiles
        self.capacity = capacity
        self.nroots = nroots
        self.family_bits = family_bits
        self.bucket_capacity = BUCKET_CAPACITY if bucketed else 0
        self.first_sparse = nroots
        if bucketed and nroots > (1 << 32) // TILE:
            raise ValueError("prime index cannot fit into the strike record")
        self.stride = ((nroots + GROUP - 1) // GROUP) * GROUP
        self.roots = device.buffer(nroots * 4)
        self.scores = device.buffer(self.size)
        self.map = device.buffer(self.size)
        self.positions = device.buffer(capacity)
        self.count = device.buffer(2)
        self.counts = device.buffer(capacity)
        self.hits = device.buffer(capacity * MAX_HITS)
        self.corrections = None
        self.score = device.kernel("score", self.roots, uint(nroots), self.scores)
        self.tag = device.kernel("tag", self.scores, uint(0), uint(capacity),
                                 self.map, self.positions, self.count)
        self.recover = device.kernel("recover", self.roots, uint(nroots), uint(self.stride),
                                     self.map, self.counts, self.hits)
        self.bucket_sizes = device.buffer(tiles) if bucketed else self.count
        self.buckets = device.buffer(tiles * self.bucket_capacity) if bucketed else self.count
        if bucketed:
            self.scatter = device.kernel("scatter_sparse", self.roots, uint(0), uint(nroots),
                                         uint(self.size), uint(self.bucket_capacity),
                                         self.bucket_sizes, self.buckets, self.count)
        self.fused = device.kernel("fused", self.roots, uint(nroots), uint(0), uint(capacity),
                                   self.positions, self.count, self.counts, self.hits,
                                   uint(self.bucket_capacity), self.bucket_sizes, self.buckets)

    def upload(self, entries):
        if self.bucket_capacity:
            self.first_sparse = next((i for i, entry in enumerate(entries) if entry[0] >= TILE), len(entries))
        values = array("I", (value for row in entries for value in row))
        self.device.write(self.roots, values)

    def prepare_family(self, base, entries, offset=0, minimum_prime=65000):
        a, terms = polynomial_terms(base, offset, minimum_prime, self.family_bits)
        deltas = [(-2 * term) % a for _, term in terms]
        corrections = array("I")
        for p, _, _, _ in entries:
            inverse = pow(a, -1, p)
            corrections.extend(-delta * inverse % p for delta in deltas)
        if self.corrections is None:
            self.corrections = self.device.buffer(len(corrections))
            self.rotate = self.device.kernel("rotate_roots", self.roots, self.corrections,
                                             uint(self.nroots), uint(self.family_bits), uint(0),
                                             c_int(1), c_int(0))
        self.device.write(self.corrections, corrections)
        self.upload(entries)
        return a, deltas

    def collect(self, cutoff, entries=None, rotation=None, *, fused=False):
        device = self.device
        started = time.perf_counter()
        events = []
        if entries is not None:
            self.upload(entries)
        if rotation is not None:
            bit, direction, wrap = rotation
            device.arguments(self.rotate, self.roots, self.corrections, uint(self.nroots),
                             uint(self.family_bits), uint(bit), c_int(direction), c_int(wrap))
            events.append(device.launch(self.rotate, self.stride, GROUP))
        device.clear(self.count, 2)
        device.clear(self.counts, self.capacity)
        if fused:
            if self.bucket_capacity:
                device.clear(self.bucket_sizes, self.tiles)
                sparse = self.nroots - self.first_sparse
                if sparse:
                    device.arguments(self.scatter, self.roots, uint(self.first_sparse), uint(self.nroots),
                                     uint(self.size), uint(self.bucket_capacity), self.bucket_sizes,
                                     self.buckets, self.count)
                    events.append(device.launch(self.scatter, ((sparse + GROUP - 1) // GROUP) * GROUP, GROUP))
            device.arguments(self.fused, self.roots, uint(self.first_sparse), uint(cutoff),
                             uint(self.capacity), self.positions, self.count, self.counts, self.hits,
                             uint(self.bucket_capacity), self.bucket_sizes, self.buckets)
            events.append(device.launch(self.fused, self.tiles * GROUP, GROUP))
        else:
            device.arguments(self.tag, self.scores, uint(cutoff), uint(self.capacity),
                             self.map, self.positions, self.count)
            events.append(device.launch(self.score, self.tiles * GROUP, GROUP))
            events.append(device.launch(self.tag, self.size, GROUP))
            events.append(device.launch(self.recover, self.tiles * self.stride, GROUP))
        n, overflow = device.read(self.count, array("I", [0, 0]))
        if overflow:
            raise RuntimeError("sparse bucket capacity exceeded")
        if n > self.capacity:
            raise RuntimeError(f"candidate capacity exceeded: {n} > {self.capacity}")
        positions = device.read(self.positions, array("I", [0]) * n)
        counts = device.read(self.counts, array("I", [0]) * n)
        if any(count > MAX_HITS for count in counts):
            raise RuntimeError("prime-hit capacity exceeded")
        hits = device.read(self.hits, array("I", [0]) * (n * MAX_HITS))
        wall = time.perf_counter() - started
        elapsed = sum(device.seconds(event) for event in events)
        return {position: hits[i * MAX_HITS:i * MAX_HITS + counts[i]]
                for i, position in enumerate(positions)}, elapsed, wall


def factor_candidates(polynomial, entries, size, hits, scores, bound):
    a, b, c = polynomial
    counts = [0, 0, 0]
    for index, (position, matched) in enumerate(sorted(hits.items())):
        x = position - size // 2
        norm = (a * x + b) * x + c
        if len(set(matched)) != len(matched) or sum(entries[i][3] for i in matched) != scores[position]:
            raise RuntimeError("GPU prime hits disagree with the verified score")
        if index < 8:
            manual = {i for i, (p, _, _, _) in enumerate(entries) if norm % p == 0}
            if manual != set(matched):
                raise RuntimeError("GPU prime hits disagree with exact trial division")
        residual = abs(norm)
        known = 1
        for i in matched:
            p = entries[i][0]
            if residual % p:
                raise RuntimeError("GPU reported a prime that does not divide the norm")
            while residual % p == 0:
                residual //= p
                known *= p
        partial = large_primes(residual, bound)
        if partial is not None:
            if known * math.prod(partial) != abs(norm) or (a * x + b // 2) ** 2 - N != a * norm:
                raise RuntimeError("invalid SIQS relation")
            counts[len(partial)] += 1
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=("gpu", "cpu"), default="gpu")
    parser.add_argument("--tiles", type=int, default=64)
    parser.add_argument("--polynomials", type=int, default=8)
    parser.add_argument("--candidates", type=int, default=512)
    parser.add_argument("--bound", type=int, default=1100000)
    parser.add_argument("--upload-roots", action="store_true")
    parser.add_argument("--fused", action="store_true")
    parser.add_argument("--bucketed", action="store_true")
    parser.add_argument("--a-factors", type=int, choices=(9, 12), default=9)
    args = parser.parse_args()
    if args.bucketed and not args.fused:
        parser.error("the sparse buckets require the fused kernel")
    if not (1 <= args.tiles <= 128 and 1 <= args.polynomials <= 256
            and 1 <= args.candidates <= min(4096, args.tiles * TILE)
            and 70000 <= args.bound <= 2000000):
        parser.error("invalid interval, polynomial count, shortlist size, or factor-base bound")

    base = factor_base(args.bound)
    nroots = len(base) - args.a_factors
    size = args.tiles * TILE
    target_prime = polynomial_prime_target(size, args.a_factors)
    candidates = 0
    gpu_seconds, pipeline_seconds = [], []
    totals = [0, 0, 0]
    started = time.perf_counter()
    with OpenCL(KERNEL + RECOVERY, args.device) as device:
        sieve = RelationSieve(device, args.tiles, nroots,
                              min(size, args.candidates * 8 + 64), args.a_factors,
                              bucketed=args.bucketed)
        previous = 0
        polynomial, entries = polynomial_from_roots(base, size, minimum_prime=target_prime,
                                                    factor_count=args.a_factors)
        if not args.upload_roots:
            a, deltas = sieve.prepare_family(base, entries, minimum_prime=target_prime)
            b = polynomial[1] // 2
        for index in range(args.polynomials):
            family = index ^ (index >> 1)
            polynomial, entries = polynomial_from_roots(base, size, family, minimum_prime=target_prime,
                                                        factor_count=args.a_factors)
            scores = score_reference(entries, size)
            cutoff = heapq.nlargest(args.candidates, scores)[-1]
            rotation = None
            if index and not args.upload_roots:
                bit = (family ^ previous).bit_length() - 1
                direction = 1 if family >> bit & 1 else -1
                wrap, b = divmod(b + direction * deltas[bit], a)
                if polynomial[1] != 2 * b:
                    raise RuntimeError("root update uses a different polynomial from the reference")
                rotation = bit, direction, wrap
            hits, elapsed, wall = sieve.collect(cutoff, entries if args.upload_roots else None,
                                                rotation, fused=args.fused)
            previous = family
            if hits.keys() != {index for index, score in enumerate(scores) if score >= cutoff}:
                raise RuntimeError("GPU candidate positions disagree with the reference")
            candidates += len(hits)
            gpu_seconds.append(elapsed)
            pipeline_seconds.append(wall)
            verified = factor_candidates(polynomial, entries, size, hits, scores, args.bound)
            totals = [a + b for a, b in zip(totals, verified)]
    print(json.dumps({"device": device.device, "bits": N.bit_length(),
                      "polynomials": args.polynomials, "positions_per_polynomial": size,
                      "a_factors": args.a_factors,
                      "bucketed": args.bucketed,
                      "factor_base": nroots, "candidates": candidates, "smooth": totals[0],
                      "resident_roots": not args.upload_roots, "fused": args.fused,
                      "one_large_prime": totals[1], "two_large_primes": totals[2],
                      "median_gpu_kernel_s": statistics.median(gpu_seconds),
                      "median_gpu_pipeline_s": statistics.median(pipeline_seconds),
                      "verification_wall_s": time.perf_counter() - started, "verified": True}))


if __name__ == "__main__":
    main()

