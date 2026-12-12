#!/usr/bin/env python3
"""Run one cold native SIQS trial with Windows process telemetry and CPU affinity."""

import argparse
import ctypes as c
from ctypes import wintypes as w
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import struct
import subprocess
import sys
import time

from core5_sub100_bench import engine_factors, verify_factors


class Memory(c.Structure):
    _fields_ = [("size", w.DWORD), ("faults", w.DWORD), ("peak_working_set", c.c_size_t),
                ("working_set", c.c_size_t), ("peak_paged_pool", c.c_size_t),
                ("paged_pool", c.c_size_t), ("peak_nonpaged_pool", c.c_size_t),
                ("nonpaged_pool", c.c_size_t), ("pagefile", c.c_size_t), ("peak_pagefile", c.c_size_t)]


class Power(c.Structure):
    _fields_ = [("ac_status", w.BYTE), ("flags", w.BYTE), ("percent", w.BYTE), ("saver", w.BYTE),
                ("remaining_seconds", w.DWORD), ("full_seconds", w.DWORD)]


def winapi(dll, name, result, *arguments):
    fn = getattr(dll, name)
    fn.restype, fn.argtypes = result, arguments
    return fn


def cpu_sets():
    get_sets = winapi(c.windll.kernel32, "GetSystemCpuSetInformation", w.BOOL,
                     w.LPVOID, w.ULONG, c.POINTER(w.ULONG), w.HANDLE, w.ULONG)
    size = w.ULONG()
    get_sets(None, 0, c.byref(size), None, 0)
    data = c.create_string_buffer(size.value)
    if not get_sets(data, size, c.byref(size), None, 0):
        raise c.WinError()
    offset, cores = 0, []
    while offset < size.value:
        length, kind = struct.unpack_from("<II", data, offset)
        if length < 8 or offset + length > size.value:
            raise RuntimeError("invalid Windows CPU-set record")
        if kind == 0 and length >= 20:
            identifier, group, logical, core, cache, numa, efficiency, flags = struct.unpack_from(
                "<IH6B", data, offset + 8)
            cores.append({"id": identifier, "group": group, "logical": logical, "core": core,
                          "cache": cache, "numa": numa, "efficiency_class": efficiency, "flags": flags})
        offset += length
    return cores


def affinity(cores, core_class):
    if core_class == "all":
        return None
    classes = {core["efficiency_class"] for core in cores}
    if len(classes) != 2 or any(core["group"] != 0 for core in cores):
        raise RuntimeError("expected two reported core classes in one Windows processor group")
    selected = max(classes) if core_class == "performance" else min(classes)
    return sum(1 << core["logical"] for core in cores if core["efficiency_class"] == selected)


def seconds(value):
    return ((value.dwHighDateTime << 32) | value.dwLowDateTime) / 1e7


def sample(handle, start):
    get_times = winapi(c.windll.kernel32, "GetProcessTimes", w.BOOL, w.HANDLE,
                      *(c.POINTER(w.FILETIME),) * 4)
    get_memory = winapi(c.windll.psapi, "GetProcessMemoryInfo", w.BOOL, w.HANDLE,
                       c.POINTER(Memory), w.DWORD)
    values = [w.FILETIME() for _ in range(4)]
    if not get_times(handle, *(c.byref(value) for value in values)):
        raise c.WinError()
    cpu_s = sum(seconds(value) for value in values[2:])
    memory = Memory()
    memory.size = c.sizeof(memory)
    record = {"wall_s": time.perf_counter() - start, "process_cpu_s": cpu_s}
    if get_memory(handle, c.byref(memory), memory.size):
        record.update(working_set_bytes=memory.working_set, peak_working_set_bytes=memory.peak_working_set,
                      page_faults=memory.faults)
    get_system = winapi(c.windll.kernel32, "GetSystemTimes", w.BOOL, *(c.POINTER(w.FILETIME),) * 3)
    idle, kernel, user = (w.FILETIME() for _ in range(3))
    if get_system(c.byref(idle), c.byref(kernel), c.byref(user)):
        record.update(system_cpu_s=seconds(kernel) + seconds(user) - seconds(idle), system_idle_s=seconds(idle))
    return record


def power_status():
    get_power = winapi(c.windll.kernel32, "GetSystemPowerStatus", w.BOOL, c.POINTER(Power))
    status = Power()
    if get_power(c.byref(status)):
        return {"ac": {0: "offline", 1: "online"}.get(status.ac_status, "unknown"),
                "battery_saver": bool(status.saver)}
    return {"ac": "unknown"}


def read_profiles(log):
    rows = []
    for line in log.splitlines():
        if not line.startswith("# cafa profile "):
            continue
        _, _, _, elapsed, polys, originals, free, target, *fields = line.split()
        details = {key: int(value) for key, value in (item.split("=") for item in fields)}
        rows.append({"engine_wall_s": float(elapsed), "polynomials": int(polys),
                     "raw_relations": int(originals), "lp_free": int(free), "target": int(target),
                     **details})
    return rows


def read_prefix(log):
    for line in reversed(log.splitlines()):
        if line.startswith("# cafa prefix "):
            return dict(zip(("polynomials", "raw_relations", "lp_free", "target"), map(int, line.split()[3:])))
    return None


def scheduling(handle, high):
    kernel = c.windll.kernel32
    data = (w.ULONG * 3)(1, 0, 0)
    get = winapi(kernel, "GetProcessInformation", w.BOOL, w.HANDLE, c.c_int, w.LPVOID, w.DWORD)
    put = winapi(kernel, "SetProcessInformation", w.BOOL, w.HANDLE, c.c_int, w.LPVOID, w.DWORD)
    def read():
        return list(data) if get(handle, 4, data, 12) else None
    before = read()
    if high:
        data[:] = (1, 1, 0)  # ProcessPowerThrottling, EXECUTION_SPEED only
        if not put(handle, 4, data, 12):
            raise c.WinError()
    return dict(before=before, after=read(), high_requested=high)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--seconds", type=float, default=120)
    parser.add_argument("--core-class", choices=("all", "performance", "efficiency"), default="all")
    parser.add_argument("--block-kib", type=int)
    parser.add_argument("--sparse-avx2", action="store_true")
    parser.add_argument("--fb-scale", type=float, default=1.0)
    parser.add_argument("--polynomials", type=int)
    parser.add_argument("--high-qos", action="store_true")
    parser.add_argument("--pair-scale", type=int, choices=(1, 2, 4, 8), default=1)
    args = parser.parse_args()
    if sys.platform != "win32" or args.threads < 1 or not 0 < args.seconds < float("inf"):
        parser.error("Windows, a positive worker count, and a finite positive budget are required")
    if args.block_kib not in (None, 0) and not 4 <= args.block_kib <= 128:
        parser.error("block size must be zero or 4–128 KiB")
    if not 0.75 <= args.fb_scale <= 1.25:
        parser.error("factor-base scale must be 0.75–1.25")
    if args.polynomials is not None and not 1 <= args.polynomials <= 8000000:
        parser.error("polynomial budget must be 1–8,000,000")
    cores = cpu_sets()
    mask = affinity(cores, args.core_class)
    if mask is not None and args.threads > mask.bit_count():
        parser.error("worker count exceeds the number of selected logical processors")
    executable = args.program.resolve(strict=True)
    n = int(args.input.read_text(encoding="ascii"))
    if n <= 0 or n.bit_length() != 320 or not n & 1:
        parser.error("the input must be an odd 320-bit number")
    with executable.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    started = time.perf_counter()
    directory = args.output.resolve()
    directory.mkdir()
    log_path = directory / "engine.log"
    samples, final_sample = [], None
    power = power_status()
    environment = os.environ.copy()
    environment.pop("CAFA_NATIVE_BLOCK_KIB", None)
    if args.block_kib is not None:
        environment["CAFA_NATIVE_BLOCK_KIB"] = str(args.block_kib)
    environment["CAFA_NATIVE_SPARSE_AVX2"] = str(int(args.sparse_avx2))
    environment["CAFA_NATIVE_FB_SCALE"] = str(args.fb_scale)
    environment["CAFA_NATIVE_PAIR_SCALE"] = str(args.pair_scale)
    environment.pop("CAFA_NATIVE_POLYS", None)
    if args.polynomials is not None:
        environment["CAFA_NATIVE_POLYS"] = str(args.polynomials)
    with log_path.open("wb") as log:
        with subprocess.Popen([str(executable), "-t", str(args.threads), "-vv"], cwd=directory,
                              env=environment, stdin=subprocess.PIPE, stdout=log,
                              stderr=subprocess.STDOUT) as program:
            handle = int(program._handle)
            try:
                qos = scheduling(handle, args.high_qos)
                if mask is not None:
                    set_mask = winapi(c.windll.kernel32, "SetProcessAffinityMask", w.BOOL, w.HANDLE, c.c_size_t)
                    if not set_mask(handle, mask):
                        raise c.WinError()
                program.stdin.write(f"{n}\n".encode("ascii"))
                program.stdin.close()
                while program.poll() is None:
                    samples.append(dict(sample(handle, started), power=power_status()))
                    remaining = args.seconds - (time.perf_counter() - started)
                    if remaining <= 0:
                        program.kill()
                        program.wait()
                        status = "timeout"
                        break
                    try:
                        program.wait(timeout=min(10, remaining))
                    except subprocess.TimeoutExpired:
                        continue
                else:
                    status = "unverified" if program.returncode == 0 else "error"
                final_sample = dict(sample(handle, started), power=power_status())
            finally:
                if program.poll() is None:
                    program.kill()
                    program.wait()
    completed = time.perf_counter()
    log = log_path.read_text(errors="replace")
    factors = engine_factors(log, n) if status == "unverified" else []
    if factors and verify_factors(n, factors):
        status = "verified"
    bounds = re.search(r"LP (\d+), R (\d+), pmin \d+, pmax (\d+)", log)
    applied = None
    if bounds:
        lp, residual, largest = map(int, bounds.groups())
        applied = residual == lp * largest * args.pair_scale
    if args.pair_scale != 1 and applied is not True and status != "timeout":
        status = "settings_mismatch"
    elapsed = time.perf_counter() - started
    profiles = read_profiles(log)
    prefix = read_prefix(log)
    if prefix is None and profiles:
        prefix = {key: profiles[-1][key] for key in ("polynomials", "raw_relations", "lp_free", "target")}
    if (status == "error" and program.returncode == 1 and args.polynomials and prefix
            and prefix["polynomials"] == args.polynomials and "work limit reached" in log):
        status = "work_limit"
    result = {"scheduling": qos, "n": str(n), "program": executable.name, "sha256": digest, "threads": args.threads,
              "core_class": args.core_class, "processor_mask": mask, "cpu_sets": cores,
              "platform": platform.platform(), "budget_s": args.seconds, "status": status,
              "settings": {"pair_scale": args.pair_scale, "pair_confirmed": applied,
                           "block_kib": args.block_kib, "sparse_avx2": args.sparse_avx2,
                           "fb_scale": args.fb_scale, "polynomials": args.polynomials}, "power": power,
              "engine_wall_s": completed - started, "verified_wall_s": elapsed,
              "sub100": status == "verified" and elapsed < 100,
              "factors": [str(p) for p in factors], "process_samples": samples,
              "final_sample": final_sample, "prefix": prefix, "collector_profiles": profiles}
    (directory / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("program", "threads", "core_class", "status",
                                                   "verified_wall_s", "factors", "sub100")}), flush=True)


if __name__ == "__main__":
    main()
