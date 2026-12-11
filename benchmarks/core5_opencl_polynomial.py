#!/usr/bin/env python3
"""Sieve and compact candidates for one real 320-bit SIQS polynomial with OpenCL."""

import argparse
import json
import math
import statistics
import time

from core5_siqs_sprint import N

TILE = 4096
GROUP = 128
KERNEL = r"""
#define TILE 4096

__kernel void score(__global const uint4 *roots, uint nroots, __global uint *scores) {
    const uint first = get_group_id(0) * TILE;
    const uint lane = get_local_id(0), stride = get_local_size(0);
    __local uint values[TILE];
    for (uint i = lane; i < TILE; i += stride) values[i] = 0;
    barrier(CLK_LOCAL_MEM_FENCE);
    for (uint i = lane; i < nroots; i += stride) {
        const uint4 entry = roots[i];
        const uint p = entry.x, base = first % p;
        const uint a = entry.y >= base ? entry.y - base : entry.y + p - base;
        const uint b = entry.z >= base ? entry.z - base : entry.z + p - base;
        for (uint j = a; j < TILE; j += p)
            atomic_add((volatile __local uint *)(values + j), entry.w);
        if (a != b) {
            for (uint j = b; j < TILE; j += p)
                atomic_add((volatile __local uint *)(values + j), entry.w);
        }
    }
    barrier(CLK_LOCAL_MEM_FENCE);
    for (uint i = lane; i < TILE; i += stride) scores[first + i] = values[i];
}

__kernel void shortlist(__global const uint *scores, uint cutoff,
                        __global uint *indices, __global uint *count) {
    const uint i = get_global_id(0);
    if (scores[i] >= cutoff) indices[atomic_inc((volatile __global uint *)count)] = i;
}
"""


def primes_through(limit):
    sieve = bytearray(b"\x01") * (limit + 1)
    sieve[:2] = b"\x00\x00"
    for p in range(2, math.isqrt(limit) + 1):
        if sieve[p]:
            sieve[p * p::p] = b"\x00" * ((limit - p * p) // p + 1)
    return (p for p, prime in enumerate(sieve) if prime)


def square_root_mod(n, p):
    if p == 2:
        return n % p
    if p % 4 == 3:
        return pow(n, (p + 1) // 4, p)
    q = p - 1
    m = (q & -q).bit_length() - 1
    q >>= m
    nonresidue = 2
    while pow(nonresidue, (p - 1) // 2, p) != p - 1:
        nonresidue += 1
    c, t, root = pow(nonresidue, q, p), pow(n, q, p), pow(n, (q + 1) // 2, p)
    while t != 1:
        i, square = 0, t
        while square != 1:
            i += 1
            square = square * square % p
        b = pow(c, 1 << (m - i - 1), p)
        root, c = root * b % p, b * b % p
        t, m = t * c % p, i
    return root


def factor_base(bound, modulus=N):
    roots = []
    for p in primes_through(bound):
        residue = modulus % p
        if p == 2 or pow(residue, (p - 1) // 2, p) == 1:
            roots.append((p, square_root_mod(residue, p)))
    return roots


def polynomial_inputs(bound, size):
    return polynomial_from_roots(factor_base(bound), size)


def polynomial_prime_target(size, factor_count, modulus=N):
    if factor_count == 9:
        return 65000
    target = math.isqrt(2 * modulus) // (size // 2)
    return round(target ** (1 / factor_count))


def polynomial_terms(roots, offset=0, minimum_prime=65000, factor_count=9):
    if factor_count == 9:
        selected = [(p, r) for p, r in roots if p >= minimum_prime][offset:offset + factor_count]
    else:
        # Grow outward on both sides of the target to keep log(A) stable.
        pivot = next((i for i, (prime, _) in enumerate(roots) if prime >= minimum_prime), len(roots))
        half = factor_count // 2
        lo, hi = pivot - offset // 2, pivot + offset // 2
        selected = roots[max(0, lo - half):max(0, lo)] + roots[hi:hi + half]
    if len(selected) != factor_count:
        raise ValueError("factor base is too small for the polynomial")
    a = math.prod(p for p, _ in selected)
    terms = [(p, r * (a // p) * pow(a // p, -1, p) % a) for p, r in selected]
    return a, terms


def polynomial_from_roots(roots, size, signs=0, offset=0, minimum_prime=65000, factor_count=9,
                          modulus=N):
    a, terms = polynomial_terms(roots, offset, minimum_prime, factor_count)
    selected = {p for p, _ in terms}
    b = sum(-term if signs >> i & 1 else term for i, (_, term) in enumerate(terms)) % a
    c, rem = divmod(b * b - modulus, a)
    if rem:
        raise RuntimeError("invalid SIQS polynomial")
    entries = []
    for p, r in roots:
        if p not in selected:
            inverse = pow(a, -1, p)
            entries.append((p, ((r - b) * inverse + size // 2) % p,
                            ((-r - b) * inverse + size // 2) % p, round(8 * math.log2(p))))
    return (a, 2 * b, c), entries


def cpu_scores(entries, size):
    import numpy as np

    scores = np.zeros(size, dtype=np.uint32)
    for p, a, b, weight in entries:
        scores[a::p] += weight
        if a != b:
            scores[b::p] += weight
    return scores


def opencl_device(kind):
    import pyopencl as cl

    option = cl.device_type.GPU if kind == "gpu" else cl.device_type.CPU
    devices = [device for platform in cl.get_platforms() for device in platform.get_devices()
               if device.type & option]
    if not devices:
        raise RuntimeError(f"no OpenCL {kind} available")
    return devices[0]


def measure(device, entries, expected, rounds):
    import numpy as np
    import pyopencl as cl

    size = len(expected)
    wanted = max(32, size // TILE)
    cutoff = int(np.partition(expected, size - wanted)[size - wanted])
    reference = np.flatnonzero(expected >= cutoff)
    context = cl.Context([device])
    queue = cl.CommandQueue(context, properties=cl.command_queue_properties.PROFILING_ENABLE)
    program = cl.Program(context, KERNEL).build(options=["-cl-std=CL1.2"])
    start = time.perf_counter()
    flags = cl.mem_flags.READ_ONLY | cl.mem_flags.COPY_HOST_PTR
    roots = cl.Buffer(context, flags, hostbuf=np.asarray(entries, dtype=np.uint32))
    score_buffer = cl.Buffer(context, cl.mem_flags.READ_WRITE, size * 4)
    indices = cl.Buffer(context, cl.mem_flags.WRITE_ONLY, size * 4)
    count = cl.Buffer(context, cl.mem_flags.READ_WRITE, 4)
    queue.finish()
    setup_s = time.perf_counter() - start
    score = cl.Kernel(program, "score")
    shortlist = cl.Kernel(program, "shortlist")
    score.set_args(roots, np.uint32(len(entries)), score_buffer)
    shortlist.set_args(score_buffer, np.uint32(cutoff), indices, count)
    count_host = np.empty(1, dtype=np.uint32)
    device_times, pipeline_times = [], []
    for run in range(rounds + 1):
        start = time.perf_counter()
        cl.enqueue_fill_buffer(queue, count, np.uint32(0), 0, 4)
        score_event = cl.enqueue_nd_range_kernel(queue, score, (size // TILE * GROUP,), (GROUP,))
        shortlist_event = cl.enqueue_nd_range_kernel(queue, shortlist, (size,), (GROUP,))
        cl.enqueue_copy(queue, count_host, count).wait()
        if int(count_host[0]) != len(reference):
            raise RuntimeError("GPU returned an unexpected number of candidates")
        found = np.empty(len(reference), dtype=np.uint32)
        cl.enqueue_copy(queue, found, indices).wait()
        elapsed = time.perf_counter() - start
        if not np.array_equal(np.sort(found), reference):
            raise RuntimeError("GPU candidate indices disagree with CPU reference")
        if run:
            device_times.append(sum(event.profile.end - event.profile.start
                                    for event in (score_event, shortlist_event)) / 1e9)
            pipeline_times.append(elapsed)
    scores = np.empty_like(expected)
    cl.enqueue_copy(queue, scores, score_buffer).wait()
    if not np.array_equal(scores, expected):
        raise RuntimeError("GPU score array disagrees with CPU reference")
    return reference, {"device": device.name, "candidates": len(reference), "buffer_setup_s": setup_s,
                       "gpu_kernel_s": statistics.median(device_times),
                       "gpu_pipeline_s": statistics.median(pipeline_times)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=("cpu", "gpu"), default="gpu")
    parser.add_argument("--tiles", type=int, default=64)
    parser.add_argument("--bound", type=int, default=600000)
    parser.add_argument("--rounds", type=int, default=9)
    args = parser.parse_args()
    if not 1 <= args.tiles <= 512 or not 70000 <= args.bound <= 5000000 or not 1 <= args.rounds <= 50:
        parser.error("use 1–512 tiles, bound 70,000–5,000,000 and 1–50 rounds")
    size = args.tiles * TILE
    (a, b, c), entries = polynomial_inputs(args.bound, size)
    scores = cpu_scores(entries, size)
    candidates, report = measure(opencl_device(args.device), entries, scores, args.rounds)
    for index in candidates[:8]:
        x = int(index) - size // 2
        norm = (a * x + b) * x + c
        exact = sum(weight for p, _, _, weight in entries if norm % p == 0)
        if exact != scores[index]:
            raise RuntimeError("CPU root scores disagree with exact polynomial evaluation")
    report.update(bits=N.bit_length(), positions=size, factor_base=len(entries), verified=True)
    print(json.dumps(report))


if __name__ == "__main__":
    main()

