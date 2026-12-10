#!/usr/bin/env python3
"""Time FLINT and the frozen Core IV binary on an existing blind corpus."""

import argparse
import collections
import csv
import json
import math
import os
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

from core4_blind import CASES, digest, read_rows, write_row

SHARDS = 20
THREADS = 4
TIMEOUT = 180
ENGINES = ("core4", "flint")


def time_one(engine, executable, case, cwd):
    options = [] if engine == "core4" else [str(THREADS)]
    start = time.perf_counter()
    try:
        process = subprocess.run(
            [str(executable), *options, case["n"]],
            cwd=cwd, timeout=TIMEOUT, capture_output=True, text=True,
            env={"PATH": os.environ["PATH"], "LC_ALL": "C"},
        )
    except subprocess.TimeoutExpired:
        return {"engine": engine, "wall_s": time.perf_counter() - start, "status": "timeout"}

    record = {"engine": engine, "wall_s": time.perf_counter() - start,
              "returncode": process.returncode}
    if process.returncode:
        return {**record, "status": "engine_error", "stderr": process.stderr[-2000:]}
    try:
        result = json.loads(process.stdout)
        if not isinstance(result, dict):
            raise ValueError("expected a JSON object")
        record["engine_us"] = result["elapsed_us"]
        if engine == "core4":
            if result["n"] != case["n"]:
                raise ValueError("wrong input in Core IV result")
            record["msiqs_hit"] = any(a["engine"] == "c4_msiqs" and a["hit"]
                                     for a in result["controller"]["attempts"])
            if result["status"] == "unresolved":
                return {**record, "status": "unresolved"}
            if (result["status"] not in ("complete_proven", "complete_probable") or
                    any(f["status"] not in ("prime", "probable_prime") for f in result["factors"])):
                raise ValueError("invalid Core IV status")
            factors = [item["value"] for item in result["factors"]]
        else:
            factors = result["factors"]
        return {**record, "status": "returned", "factors": sorted(map(int, factors))}
    except (KeyError, TypeError, ValueError) as error:
        return {**record, "status": "invalid_output", "error": str(error),
                "stdout": process.stdout[-2000:]}


def measure(prepared, output, shard):
    inputs = prepared / "inputs.jsonl"
    manifest = json.loads((prepared / "manifest.json").read_text())
    executables = {"core4": (prepared / "cafa").resolve(),
                   "flint": (prepared / "flint-big").resolve()}
    if (digest(inputs) != manifest["input_sha256"] or
            digest(executables["core4"]) != manifest["binary_sha256"] or
            digest(executables["flint"]) != manifest["flint_sha256"]):
        raise ValueError("Input or executable checksum mismatch")
    cases = read_rows(inputs)
    if [case["case"] for case in cases] != list(range(1, CASES + 1)):
        raise ValueError("Wrong case IDs")
    cpu = next(line.split(":", 1)[1].strip()
               for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    affinity = len(os.sched_getaffinity(0))
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as cwd, output.open("w") as handle:
        for index, case in enumerate(cases[shard::SHARDS]):
            order = ENGINES if (index + shard) % 2 == 0 else ENGINES[::-1]
            for engine in order:
                result = time_one(engine, executables[engine], case, cwd)
                write_row(handle, {**case, "cpu": cpu, "cpu_affinity": affinity,
                                   "first_engine": order[0], **result})
                print(f"{case['case']:03d} {engine} {result['status']} "
                      f"{result['wall_s']:.3f}s", flush=True)


def describe(times):
    times = sorted(times)
    if not times:
        return None
    return {"min": times[0], "median": statistics.median(times),
            "p95": times[math.ceil(0.95 * len(times)) - 1], "max": times[-1]}


def verify(prepared, answers, measured, report):
    inputs = prepared / "inputs.jsonl"
    manifest = json.loads((prepared / "manifest.json").read_text())
    if digest(inputs) != manifest["input_sha256"] or digest(answers) != manifest["answer_sha256"]:
        raise ValueError("Input or answer checksum mismatch")
    given, expected = read_rows(inputs), read_rows(answers)
    ids = list(range(1, CASES + 1))
    if [row["case"] for row in given] != ids or [row["case"] for row in expected] != ids:
        raise ValueError("Wrong case IDs")
    results = {}
    for path in sorted(measured.rglob("pairs-*.jsonl")):
        shard = int(path.stem.split("-")[1])
        for row in read_rows(path):
            case, engine = row["case"], row["engine"]
            key = (case, engine)
            if (case not in ids or engine not in ENGINES or key in results or
                    (case - 1) % SHARDS != shard or row["n"] != given[case - 1]["n"]):
                raise ValueError(f"Unexpected result {key} in {path}")
            results[key] = row

    rows = []
    ratios = []
    cpu_counts = collections.Counter()
    for case in expected:
        case_id = case["case"]
        factors = list(map(int, case["factors"]))
        if (case["n"] != given[case_id - 1]["n"] or str(math.prod(factors)) != case["n"] or
                any(f.bit_length() != 128 for f in factors)):
            raise ValueError(f"Corrupt answer key on case {case_id}")
        pair = [results.get((case_id, engine), {}) for engine in ENGINES]
        if all(pair):
            for key in ("cpu", "cpu_affinity", "first_engine"):
                if pair[0][key] != pair[1][key]:
                    raise ValueError(f"Unpaired results on case {case_id}")
            cpu_counts[pair[0]["cpu"]] += 1

        entry = {"case": case_id, "n": case["n"], "p": factors[0], "q": factors[1],
                 "cpu": (pair[0] or pair[1]).get("cpu"),
                 "cpu_affinity": (pair[0] or pair[1]).get("cpu_affinity"),
                 "first_engine": (pair[0] or pair[1]).get("first_engine")}
        for engine, result in zip(ENGINES, pair):
            status = result.get("status", "missing")
            if status == "returned":
                status = "verified" if result["factors"] == factors else "wrong_factors"
            entry[f"{engine}_status"] = status
            entry[f"{engine}_wall_s"] = result.get("wall_s")
            entry[f"{engine}_engine_us"] = result.get("engine_us")
        entry["core4_msiqs_hit"] = pair[0].get("msiqs_hit", False)
        ratio = None
        if all(entry[f"{engine}_status"] == "verified" for engine in ENGINES):
            ratio = entry["flint_wall_s"] / entry["core4_wall_s"]
            ratios.append(ratio)
        entry["flint_over_core4"] = ratio
        rows.append(entry)

    summary = {**manifest, "cases": CASES, "threads": THREADS, "timeout_s": TIMEOUT,
               "cpu_pairs": dict(cpu_counts), "verified_pairs": len(ratios),
               "paired_flint_over_core4": describe(ratios),
               "core4_wins_on_verified_pairs": sum(ratio > 1 for ratio in ratios),
               "flint_wins_on_verified_pairs": sum(ratio < 1 for ratio in ratios),
               "core4_msiqs_hits": sum(row["core4_msiqs_hit"] for row in rows)}
    for engine in ENGINES:
        times = [row[f"{engine}_wall_s"] for row in rows if row[f"{engine}_status"] == "verified"]
        summary[engine] = {
            "outcomes": dict(collections.Counter(row[f"{engine}_status"] for row in rows)),
            "verified_at_or_under_30s": sum(t <= 30 for t in times),
            "wall_s": describe(times),
        }

    report.mkdir(parents=True, exist_ok=True)
    with (report / "paired-results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (report / "paired-summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, sort_keys=True))
    unexpected = {"missing", "invalid_output", "wrong_factors", "engine_error"}
    if any(unexpected.intersection(summary[engine]["outcomes"]) for engine in ENGINES):
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    runner = commands.add_parser("measure")
    runner.add_argument("prepared", type=Path)
    runner.add_argument("output", type=Path)
    runner.add_argument("shard", type=int, choices=range(SHARDS))
    verifier = commands.add_parser("verify")
    for name in ("prepared", "answers", "measured", "report"):
        verifier.add_argument(name, type=Path)
    args = parser.parse_args()
    if args.command == "measure":
        measure(args.prepared, args.output, args.shard)
    else:
        verify(args.prepared, args.answers, args.measured, args.report)


if __name__ == "__main__":
    main()
