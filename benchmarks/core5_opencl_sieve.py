#!/usr/bin/env python3
"""Compare two OpenCL bucket-update kernels on synthetic sieve hits."""

import argparse
import json
import statistics
import time

import numpy as np
import pyopencl as cl

TILE_SIZE = 2048
GROUP_SIZE = 128

KERNELS = r"""
#define TILE_SIZE 2048

// Each work-group consumes the hit list for one independent sieve tile.
__kernel void global_scores(__global const ushort *offsets,
                            __global const uchar *weights,
                            __global uint *scores, const uint hits_per_tile) {
    const uint tile = get_group_id(0);
    const uint lane = get_local_id(0);
    const uint stride = get_local_size(0);
    const size_t first = (size_t)tile * hits_per_tile;
    __global uint *output = scores + (size_t)tile * TILE_SIZE;
    for (uint i = lane; i < TILE_SIZE; i += stride) output[i] = 0;
    barrier(CLK_GLOBAL_MEM_FENCE);
    for (uint j = lane; j < hits_per_tile; j += stride)
        atomic_add((volatile __global uint *)(output + offsets[first + j]), weights[first + j]);
}

__kernel void local_scores(__global const ushort *offsets,
                           __global const uchar *weights,
                           __global uint *scores, const uint hits_per_tile) {
    const uint tile = get_group_id(0);
    const uint lane = get_local_id(0);
    const uint stride = get_local_size(0);
    const size_t first = (size_t)tile * hits_per_tile;
    __local uint accumulation[TILE_SIZE];
    for (uint i = lane; i < TILE_SIZE; i += stride) accumulation[i] = 0;
    barrier(CLK_LOCAL_MEM_FENCE);
    for (uint j = lane; j < hits_per_tile; j += stride)
        atomic_add((volatile __local uint *)(accumulation + offsets[first + j]), weights[first + j]);
    barrier(CLK_LOCAL_MEM_FENCE);
    for (uint i = lane; i < TILE_SIZE; i += stride)
        scores[(size_t)tile * TILE_SIZE + i] = accumulation[i];
}
"""


def choose_device(kind):
    device_type = cl.device_type.GPU if kind == "gpu" else cl.device_type.CPU
    devices = [device for platform in cl.get_platforms() for device in platform.get_devices()
               if device.type & device_type]
    if not devices:
        raise RuntimeError(f"no OpenCL {kind.upper()} device found")
    return next((device for device in devices if "intel" in device.vendor.lower()), devices[0])


def measure(device, offsets, weights, rounds):
    context = cl.Context([device])
    properties = cl.command_queue_properties.PROFILING_ENABLE
    queue = cl.CommandQueue(context, properties=properties)
    program = cl.Program(context, KERNELS).build(options=["-cl-std=CL1.2"])
    tiles, hits = offsets.shape
    shape = (tiles, TILE_SIZE)
    expected = np.array([np.bincount(positions, weights=values, minlength=TILE_SIZE)
                         for positions, values in zip(offsets, weights)], dtype=np.uint32)
    actual = np.empty(shape, dtype=np.uint32)
    start = time.perf_counter()
    source = cl.mem_flags.READ_ONLY | cl.mem_flags.COPY_HOST_PTR
    positions = cl.Buffer(context, source, hostbuf=offsets)
    values = cl.Buffer(context, source, hostbuf=weights)
    output = cl.Buffer(context, cl.mem_flags.WRITE_ONLY, actual.nbytes)
    queue.finish()
    upload_s = time.perf_counter() - start

    records = {}
    for name in ("global_scores", "local_scores"):
        run = cl.Kernel(program, name)
        run.set_args(positions, values, output, np.uint32(hits))
        samples = []
        for index in range(rounds + 1):
            event = cl.enqueue_nd_range_kernel(queue, run, (tiles * GROUP_SIZE,), (GROUP_SIZE,))
            event.wait()
            if index:
                samples.append((event.profile.end - event.profile.start) / 1e9)
        start = time.perf_counter()
        cl.enqueue_copy(queue, actual, output).wait()
        download_s = time.perf_counter() - start
        if not np.array_equal(actual, expected):
            raise RuntimeError(f"{name} disagrees with the CPU score for at least one cell")
        records[name] = {"median_kernel_s": statistics.median(samples),
                         "download_s": download_s, "verified": True}
    return {"device": device.name, "vendor": device.vendor, "tiles": tiles,
            "hits_per_tile": hits, "upload_s": upload_s, "kernels": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=("gpu", "cpu"), default="gpu")
    parser.add_argument("--tiles", type=int, default=128)
    parser.add_argument("--hits-per-tile", type=int, default=32768)
    parser.add_argument("--rounds", type=int, default=5)
    args = parser.parse_args()
    if not 1 <= args.tiles <= 512 or not 1 <= args.hits_per_tile <= 131072 or not 1 <= args.rounds <= 50:
        parser.error("use 1–512 tiles, 1–131072 hits per tile and 1–50 measured rounds")

    rng = np.random.default_rng(42201)
    shape = (args.tiles, args.hits_per_tile)
    offsets = rng.integers(0, TILE_SIZE, size=shape, dtype=np.uint16)
    weights = rng.integers(1, 32, size=shape, dtype=np.uint8)
    # One tile puts all hits on one cell, exercising atomic collisions.
    offsets[0] = TILE_SIZE - 1
    print(json.dumps(measure(choose_device(args.device), offsets, weights, args.rounds)))


if __name__ == "__main__":
    main()
