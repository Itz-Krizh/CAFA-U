#!/usr/bin/env python3
"""CAFA-U Core V, a checkpointed experimental factorization frontend."""

import argparse
import fcntl
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import uuid
from pathlib import Path

IMAGE = ("registry.gitlab.com/cado-nfs/cado-nfs/factoring-full"
         "@sha256:7b04946e93ce337a9271757190f8ea3dfaaa7a0d7899ff0649f0ccd9f63b5449")
GNFS_MIN_BITS = 289
PRIME_LABELS = {"prime", "probable_prime"}


def decimal_number(value):
    if len(value) > 155 or not re.fullmatch(r"[0-9]+", value):
        raise argparse.ArgumentTypeError("expected a decimal integer from 2 through 512 bits")
    n = int(value)
    if n < 2 or n.bit_length() > 512:
        raise argparse.ArgumentTypeError("expected a decimal integer from 2 through 512 bits")
    return n


def case_budget(deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise subprocess.TimeoutExpired("Core V", 0)
    return seconds


def unresolved(n):
    return {"value": str(n), "status": "unresolved_composite"}


def base_split(executable, n, threads, deadline):
    result = subprocess.run([executable, "--threads", str(threads), str(n)],
                            text=True, capture_output=True, check=True,
                            timeout=case_budget(deadline))
    record = json.loads(result.stdout)
    pieces = record["factors"]
    if int(record["n"]) != n or math.prod(int(p["value"]) for p in pieces) != n:
        raise RuntimeError("the CAFA stage returned an invalid factorization")
    if any(int(p["value"]) < 2 or p["status"] not in PRIME_LABELS | {"unresolved_composite"}
           for p in pieces):
        raise RuntimeError("the CAFA stage returned an invalid factor")
    return pieces, record.get("controller", {}).get("attempts", [])


def remove_container(token):
    result = subprocess.run(["docker", "rm", "-f", token], text=True,
                            capture_output=True, timeout=15)
    if result.returncode and "No such container" not in result.stderr:
        raise RuntimeError(f"could not remove Core V container: {result.stderr.strip()}")


def clear_stale_local_clients(directory, snapshot):
    stem = snapshot.split(".parameters_snapshot.", 1)[0]
    database = directory / (stem + ".db")
    if not database.is_file():
        raise RuntimeError("GNFS snapshot is missing its database")
    # Process IDs from an earlier Docker namespace can alias unrelated
    # processes in a new one. The work-unit and relation tables carry
    # the mathematical state and remain available to CADO-NFS.
    with sqlite3.connect(database) as db:
        tables = {name for name, in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        clients = {"slaves_client_pids", "slaves_client_hosts"}
        if clients & tables and not clients <= tables:
            raise RuntimeError("incomplete GNFS local-client bookkeeping")
        if clients <= tables:
            db.execute("DELETE FROM slaves_client_pids")
            db.execute("DELETE FROM slaves_client_hosts")


def gnfs_split(n, threads, deadline, root):
    directory = root / str(n)
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".core-v.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest = directory / "core-v.json"
        settings = {"n": str(n), "image": IMAGE, "threads": threads}
        if manifest.exists():
            if json.loads(manifest.read_text()) != settings:
                raise RuntimeError("GNFS work directory uses different settings")
        else:
            if any(p.name != ".core-v.lock" for p in directory.iterdir()):
                raise RuntimeError("GNFS work directory contains unrecognized files")
            temporary = manifest.with_suffix(".tmp")
            temporary.write_text(json.dumps(settings) + "\n")
            temporary.replace(manifest)
        active = directory / ".core-v-container"
        if active.exists():
            previous = active.read_text().strip()
            if not re.fullmatch(r"cafa-v-[0-9a-f]{32}", previous):
                raise RuntimeError("invalid Core V container marker")
            remove_container(previous)
            active.unlink()
        snapshots = []
        for path in directory.glob("*.parameters_snapshot.*"):
            suffix = path.name.rsplit(".", 1)[-1]
            if suffix.isdecimal():
                snapshots.append((int(suffix), path.name))
        latest = max(snapshots)[1] if snapshots else None
        if latest:
            clear_stale_local_clients(directory, latest)
        options = (["/work/" + latest] if latest else
                   ["--nfs", "-t", str(threads), str(n), "workdir=/work"])
        token = "cafa-v-" + uuid.uuid4().hex
        active.write_text(token + "\n")
        command = [
            "docker", "run", "--rm", "--name", token, "--network=none",
            "--hostname", "cafa-gnfs-local", "--add-host", "cafa-gnfs-local:127.0.0.1",
            "--cpus", str(threads), "--memory=8g", "--user", f"{os.getuid()}:{os.getgid()}",
            "-v", f"{directory}:/work", IMAGE, "cado-nfs.py", "--no-colors", *options,
        ]
        started = time.monotonic()
        status = "error"
        factors = []
        with (directory / "core-v-last.log").open("w") as log:
            try:
                process = subprocess.run(command, text=True, stdout=subprocess.PIPE,
                                         stderr=log, timeout=case_budget(deadline))
                if process.returncode:
                    log_path = Path(log.name)
                    tail = log_path.read_text(errors="replace").splitlines()[-8:]
                    raise RuntimeError(f"CADO-NFS exited {process.returncode}. See {log.name}\n" +
                                       "\n".join(tail))
                lines = process.stdout.strip().splitlines()
                if not lines or not re.fullmatch(r"[0-9]+(?:\s+[0-9]+)+", lines[-1]):
                    raise RuntimeError(f"CADO-NFS did not return a factor list. See {log.name}")
                factors = sorted(map(int, lines[-1].split()))
                if not all(1 < factor < n for factor in factors) or math.prod(factors) != n:
                    raise RuntimeError("CADO-NFS returned an invalid factorization")
                status = "split"
            except subprocess.TimeoutExpired:
                status = "timeout"
                subprocess.run(["docker", "stop", "--signal=SIGINT", "--timeout=12", token],
                               capture_output=True, timeout=20)
            finally:
                remove_container(token)
                active.unlink()
        return factors, {"engine": "core5_gnfs", "status": status, "resumed": bool(latest),
                         "snapshot": latest, "workdir": str(directory),
                         "wall_s": time.monotonic() - started}


def factor(executable, n, threads, timeout, root):
    started = time.monotonic()
    deadline = started + timeout
    engine_attempts = []
    try:
        initial, engine_attempts = base_split(executable, n, threads, deadline)
    except subprocess.TimeoutExpired:
        initial = [unresolved(n)]
    result = []
    for piece in initial:
        remaining = int(piece["value"])
        if (piece["status"] != "unresolved_composite" or remaining.bit_length() < GNFS_MIN_BITS
                or time.monotonic() >= deadline):
            result.append(piece)
            continue
        factors, event = gnfs_split(remaining, threads, deadline, root)
        engine_attempts.append(event)
        if not factors:
            result.append(piece)
        else:
            for divisor in factors:
                try:
                    verified, _ = base_split(executable, divisor, threads, deadline)
                except subprocess.TimeoutExpired:
                    verified = [unresolved(divisor)]
                result.extend(verified)
    result.sort(key=lambda p: int(p["value"]))
    if math.prod(int(p["value"]) for p in result) != n:
        raise RuntimeError("result does not reconstruct the input")
    labels = {piece["status"] for piece in result}
    status = ("complete_proven" if labels == {"prime"} else
              "complete_probable" if labels <= PRIME_LABELS else "unresolved")
    return {"n": str(n), "status": status, "factors": result, "core": "V",
            "elapsed_us": (time.monotonic() - started) * 1e6, "attempts": engine_attempts}


def main():
    default_cafa = Path(__file__).resolve().with_name("cafa")
    cache = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache")))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", type=decimal_number)
    parser.add_argument("--cafa", default=str(default_cafa) if default_cafa.is_file() else "cafa")
    parser.add_argument("--threads", type=int, default=4, choices=range(1, 17))
    parser.add_argument("--timeout", type=int, default=900, help="wall seconds per input")
    parser.add_argument("--workdir", type=Path, default=cache / "cafa-v")
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    executable = shutil.which(args.cafa)
    if not executable:
        parser.error("build the sibling cafa executable or pass --cafa")
    try:
        result = factor(executable, args.number, args.threads, args.timeout, args.workdir.resolve())
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print(f"Core V error: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 3 if args.require_complete and result["status"] == "unresolved" else 0


if __name__ == "__main__":
    sys.exit(main())
