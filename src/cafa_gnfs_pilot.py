"""Measure CADO's two sieve strategies on identical, short q ranges."""

import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

# This path belongs to the CADO image pinned by cafa_v.py.
SIEVE_BIN = "/usr/local/lib/cado-nfs-3.0.0/sieve"
MIN_PILOT_BUDGET = 180
PREP_BUDGET = 90
TRIAL_BUDGET = 32
WINDOW_WIDTH = 1500
MIN_RELATIONS = 100
MIN_GAIN = 1.12


def save_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value) + "\n")
    temporary.replace(path)


def newest_snapshot(directory):
    candidates = []
    for path in directory.glob("*.parameters_snapshot.*"):
        suffix = path.name.rsplit(".", 1)[-1]
        if suffix.isdecimal():
            candidates.append((int(suffix), path.name))
    return max(candidates)[1] if candidates else None


def read_parameters(snapshot):
    parameters = {}
    for line in snapshot.read_text().splitlines():
        key, equal, value = line.partition("=")
        if equal:
            parameters[key.strip()] = value.split("#", 1)[0].strip()
    return parameters


def sieve_inputs(directory, snapshot, threads):
    stem = snapshot.split(".parameters_snapshot.", 1)[0]
    parameters = read_parameters(directory / snapshot)
    poly = directory / (stem + ".poly")
    if not poly.is_file():
        raise ValueError("selected polynomial is unavailable")
    qmin = int(parameters["tasks.qmin"])
    qrange = int(parameters["tasks.sieve.qrange"])
    options = ["-poly", "/work/" + poly.name, "-t", str(min(threads, 2))]
    for key, default in (("A", None), ("I", None), ("lim0", None), ("lim1", None),
                         ("lpb0", None), ("lpb1", None)):
        value = parameters.get("tasks." + key, default)
        if value is not None:
            options.extend(("-" + key, value))
    for key in ("mfb0", "mfb1", "lambda0", "lambda1", "ncurves0", "ncurves1", "sqside"):
        value = parameters.get("tasks.sieve." + key)
        if value is not None:
            options.extend(("-" + key, value))
    return options, (qmin, qmin + 3 * qrange), parameters["tasks.lim1"]


def relation_keys(path):
    # LAS writes one relation per line and prefixes comments with '#'.
    # The first field identifies an (a,b) pair, including duplicates
    # that were encountered in more than one special-q range.
    with path.open("rb") as output:
        return {line.split(b":", 1)[0] for line in output
                if re.match(rb"^-?[0-9a-fA-F]+,[0-9a-fA-F]+:", line)}


def choose_sieve_strategy(directory, snapshot, threads, deadline, run):
    options, windows, limit = sieve_inputs(directory, snapshot, threads)
    counts = {0: set(), 2: set()}
    elapsed = {0: 0.0, 2: 0.0}
    with tempfile.TemporaryDirectory(prefix="sieve-pilot-", dir=directory) as path:
        sample_dir = Path(path)
        factor_base = f"/work/{sample_dir.name}/roots1"
        build = run([SIEVE_BIN + "/makefb", *options[:2], "-lim", limit,
                     "-side", "1", "-out", factor_base],
                    deadline, "core-v-pilot.log")
        if build.returncode:
            raise RuntimeError(f"pilot factor base exited {build.returncode}")
        for index, start_q in enumerate(windows):
            # Reverse order in the second window to reduce warm-cache bias.
            for strategy in ((0, 2) if index == 0 else (2, 0)):
                output = sample_dir / f"relations-{index}-{strategy}"
                arguments = [SIEVE_BIN + "/las", *options, "-fb1", factor_base,
                             "-q0", str(start_q), "-q1",
                             str(start_q + WINDOW_WIDTH),
                             "-adjust-strategy", str(strategy), "-out",
                             f"/work/{sample_dir.name}/{output.name}"]
                started = time.monotonic()
                result = run(arguments, deadline, "core-v-pilot.log")
                elapsed[strategy] += time.monotonic() - started
                if result.returncode:
                    raise RuntimeError(f"LAS pilot exited {result.returncode}")
                counts[strategy].update(relation_keys(output))
    samples = {str(strategy): {"unique_relations": len(counts[strategy]),
                               "wall_s": elapsed[strategy]}
               for strategy in counts}
    rates = {strategy: len(counts[strategy]) / elapsed[strategy] for strategy in counts}
    enough = all(len(values) >= MIN_RELATIONS for values in counts.values())
    best = 2 if enough and rates[2] >= MIN_GAIN * rates[0] else 0
    return {"status": "measured", "adjust_strategy": best, "samples": samples}


def prepare_sieve(directory, n, threads, deadline, run):
    state_path = directory / "core-v-sieve.json"
    fallback = {"status": "fallback", "adjust_strategy": 0}
    save_json(state_path, fallback)
    started = time.monotonic()
    try:
        result = run(["cado-nfs.py", "--no-colors", "--nfs", "-t", str(threads),
                      str(n), "workdir=/work", "tasks.sieve.run=false"],
                     min(deadline - TRIAL_BUDGET - 25, started + PREP_BUDGET),
                     "core-v-prepare.log")
        snapshot = newest_snapshot(directory)
        log = (directory / "core-v-prepare.log").read_text(errors="replace")
        if snapshot is None or "Finishing early:" not in log or not any(f"stopped at {stage}" in log for stage in ("factorbase", "sieve")):
            raise RuntimeError(f"CADO did not reach the sieve boundary ({result.returncode})")
        state = choose_sieve_strategy(directory, snapshot, threads,
                                      min(deadline - 20, time.monotonic() + TRIAL_BUDGET), run)
    except (KeyError, OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        state = {**fallback, "reason": str(error)}
    state["wall_s"] = time.monotonic() - started
    save_json(state_path, state)
    return state
