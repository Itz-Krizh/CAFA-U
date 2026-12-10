#!/usr/bin/env python3
"""Generate, run, and independently verify a blind Core IV benchmark."""

import argparse
import collections
import csv
import hashlib
import json
import math
import os
import secrets
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

CASES = 100
SHARDS = 10
TIMEOUT = 120


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def write_row(file, row):
    print(json.dumps(row, sort_keys=True), file=file, flush=True)


def generate(directory):
    from sympy import isprime

    directory.mkdir(parents=True, exist_ok=True)
    used = set()

    def prime():
        while True:
            candidate = (1 << 127) | secrets.randbits(127) | 1
            if isprime(candidate):
                return candidate

    with ((directory / "inputs.jsonl").open("w") as inputs,
          (directory / "answers.jsonl").open("w") as answers):
        while len(used) < CASES:
            p, q = sorted((prime(), prime()))
            n = p * q
            if p == q or n.bit_length() != 256 or n in used:
                continue
            used.add(n)
            key = {"case": len(used), "n": str(n)}
            write_row(inputs, key)
            write_row(answers, {**key, "factors": [str(p), str(q)]})
    print(f"Generated {CASES} fresh inputs. Input SHA-256 {digest(directory / 'inputs.jsonl')}")


def measure(executable, input_path, output_path, shard):
    cases = read_rows(input_path)
    if [case["case"] for case in cases] != list(range(1, CASES + 1)):
        raise ValueError("Wrong number or order of input cases")
    cpu = next(line.split(":", 1)[1].strip()
               for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    affinity = len(os.sched_getaffinity(0))
    binary_sha = digest(executable)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as cwd, output_path.open("w") as output:
        for case in cases[shard::SHARDS]:
            record = {**case, "cpu": cpu, "cpu_affinity": affinity, "binary_sha256": binary_sha}
            start = time.perf_counter()
            try:
                proc = subprocess.run(
                    [str(executable), case["n"]], cwd=cwd, timeout=TIMEOUT,
                    capture_output=True, text=True,
                    env={"PATH": os.environ["PATH"], "LC_ALL": "C"},
                )
            except subprocess.TimeoutExpired:
                record["wall_s"] = time.perf_counter() - start
                record["status"] = "timeout"
            else:
                record["wall_s"] = time.perf_counter() - start
                record["returncode"] = proc.returncode
                record["status"] = "engine_error" if proc.returncode else "returned"
                try:
                    record["result"] = json.loads(proc.stdout)
                except json.JSONDecodeError:
                    record["status"] = "engine_error" if proc.returncode else "invalid_output"
                if record["status"] in ("engine_error", "invalid_output"):
                    record["stderr"] = proc.stderr[-2000:]
                    record["stdout"] = proc.stdout[-2000:]
            write_row(output, record)
            print(f"{case['case']:03d} {record['status']} {record['wall_s']:.3f}s", flush=True)


def verify(inputs, answers, shards_dir, manifest_path, output_dir):
    manifest = json.loads(manifest_path.read_text())
    input_rows, answer_rows = read_rows(inputs), read_rows(answers)
    ids = list(range(1, CASES + 1))
    if (digest(inputs) != manifest["input_sha256"] or
            digest(answers) != manifest["answer_sha256"] or
            [row["case"] for row in input_rows] != ids or
            [row["case"] for row in answer_rows] != ids or
            len({row["n"] for row in input_rows}) != CASES):
        raise ValueError("Corpus differs from the frozen input manifest")

    primes = []
    for given, answer in zip(input_rows, answer_rows):
        p, q = map(int, answer["factors"])
        if (given["n"] != answer["n"] or not p < q or
                p.bit_length() != 128 or q.bit_length() != 128 or
                (p * q).bit_length() != 256 or str(p * q) != given["n"]):
            raise ValueError(f"Invalid semiprime corpus entry {given['case']}")
        primes.extend((p, q))
    gp_check = "v=[" + ",".join(map(str, primes)) + "];print(sum(i=1,#v,isprime(v[i])));quit\n"
    proof = subprocess.run(["gp", "-q"], input=gp_check, capture_output=True, text=True, check=True)
    if proof.stdout.strip() != str(2 * CASES) or proof.stderr.strip():
        raise ValueError(f"PARI primality check failed: {proof.stdout} {proof.stderr}")

    measured = {}
    for shard_path in sorted(shards_dir.rglob("results-*.jsonl")):
        shard = int(shard_path.stem.split("-")[1])
        if not 0 <= shard < SHARDS:
            raise ValueError(f"Unexpected shard {shard}")
        for row in read_rows(shard_path):
            case = row["case"]
            if case not in ids or case in measured or (case - 1) % SHARDS != shard:
                raise ValueError(f"Unexpected or duplicate measurement for case {case}")
            if row["n"] != input_rows[case - 1]["n"] or row["binary_sha256"] != manifest["binary_sha256"]:
                raise ValueError(f"Wrong input or binary for case {case}")
            measured[case] = row

    output_dir.mkdir(parents=True, exist_ok=True)
    details = []
    for expected in answer_rows:
        row = measured.get(expected["case"], {})
        result = row.get("result", {})
        status = row.get("status", "missing")
        if status == "returned":
            try:
                values = sorted((factor["value"] for factor in result["factors"]), key=int)
                complete = result["status"] in ("complete_proven", "complete_probable")
                valid_status = all(factor["status"] in ("prime", "probable_prime")
                                   for factor in result["factors"])
                if result["n"] != expected["n"]:
                    status = "invalid_output"
                elif complete:
                    status = "verified" if values == expected["factors"] and valid_status else "wrong_factors"
                else:
                    status = "unresolved" if result["status"] == "unresolved" else "invalid_output"
            except (KeyError, TypeError, ValueError):
                status = "invalid_output"
        controller = result.get("controller", {}) if isinstance(result, dict) else {}
        used_msiqs = status == "verified" and any(
            attempt.get("engine") == "c4_msiqs" and attempt.get("hit")
            for attempt in controller.get("attempts", [])
        )
        details.append({
            "case": expected["case"], "n": expected["n"],
            "p": expected["factors"][0], "q": expected["factors"][1], "status": status,
            "wall_s": row.get("wall_s"), "engine_us": result.get("elapsed_us"),
            "msiqs_hit": used_msiqs, "cpu": row.get("cpu"), "cpu_affinity": row.get("cpu_affinity"),
        })

    times = sorted(row["wall_s"] for row in details if row["status"] == "verified")
    summary = {
        **manifest, "cases": CASES, "measured": len(measured),
        "outcomes": dict(collections.Counter(row["status"] for row in details)),
        "msiqs_hits": sum(row["msiqs_hit"] for row in details),
        "verified_at_or_under_30s": sum(value <= 30 for value in times),
        "timeout_s": TIMEOUT,
    }
    if times:
        summary["wall_s"] = {
            "min": times[0], "median": statistics.median(times),
            "p95": times[math.ceil(0.95 * len(times)) - 1], "max": times[-1],
        }
    with (output_dir / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(details[0]))
        writer.writeheader()
        writer.writerows(details)
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, sort_keys=True))
    if any(row["status"] in ("missing", "invalid_output", "wrong_factors", "engine_error") for row in details):
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    generator = commands.add_parser("generate")
    generator.add_argument("directory", type=Path)
    runner = commands.add_parser("measure")
    runner.add_argument("executable", type=Path)
    runner.add_argument("inputs", type=Path)
    runner.add_argument("output", type=Path)
    runner.add_argument("shard", type=int, choices=range(SHARDS))
    verifier = commands.add_parser("verify")
    for name in ("inputs", "answers", "shards", "manifest", "output"):
        verifier.add_argument(name, type=Path)
    args = parser.parse_args()
    if args.command == "generate":
        generate(args.directory)
    elif args.command == "measure":
        measure(args.executable.resolve(), args.inputs, args.output, args.shard)
    else:
        verify(args.inputs, args.answers, args.shards, args.manifest, args.output)


if __name__ == "__main__":
    main()
