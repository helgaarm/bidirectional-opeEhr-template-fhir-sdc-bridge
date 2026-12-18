#!/usr/bin/env python3
"""Measure the compiled core on fixed synthetic inputs without changing the build."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CORE = ROOT / ".cache/core/classes"
CASES = ("inspect", "forward", "reverse", "response-new-plan", "response-2", "response-16", "response-64")
JVM = ["-Xms256m", "-Xmx256m", "-XX:+UseSerialGC"]


def metrics(values):
    if not values or any(type(ns) is not int or ns <= 0 for ns in values):
        raise ValueError("invalid timing")
    ordered = sorted(values)
    n = len(ordered)
    total = sum(ordered)
    return {
        "calls": n,
        "totalNs": total,
        "p50Ns": ordered[(50 * n - 1) // 100],
        "p95Ns": ordered[(95 * n - 1) // 100],
        "maxNs": ordered[-1],
        "callsPerSecond": round(n * 1_000_000_000 / total, 3),
    }


def summarize(runs, smoke):
    forks, warmup, count = (1, 2, 5) if smoke else (3, 100, 200)
    if len(runs) != forks:
        raise ValueError("missing JVM")
    first = runs[0]
    for run in runs:
        if (run["warmup"] != warmup or run["samples"] != count or run["runtime"] != first["runtime"]
                or tuple(run["cases"]) != CASES or run["collections"] < 0):
            raise ValueError("inconsistent run")
    results = {}
    for name in CASES:
        rows = [run["cases"][name] for run in runs]
        if any(len(row["elapsedNs"]) != count or row["allocatedBytes"] <= 0
               or row["bytes"] != rows[0]["bytes"] for row in rows):
            raise ValueError("inconsistent measurements for " + name)
        stats = metrics([ns for row in rows for ns in row["elapsedNs"]])
        results[name] = {
            "bytes": rows[0]["bytes"],
            **stats,
            "p50NsByJvm": [metrics(row["elapsedNs"])["p50Ns"] for row in rows],
            "meanThreadAllocatedBytes": round(sum(row["allocatedBytes"] for row in rows) / stats["calls"]),
        }
    return {
        "mode": "smoke" if smoke else "sample",
        "coreLockSha256": sha256((ROOT / "core/dependencies.sha256").read_bytes()).hexdigest(),
        "runtime": first["runtime"],
        "javaOptions": JVM,
        "warmupsPerCasePerJvm": warmup,
        "samplesPerCasePerJvm": count,
        "collectionsByJvm": [run["collections"] for run in runs],
        "cases": results,
    }


def verify(report, baseline):
    if report["coreLockSha256"] != baseline["coreLockSha256"]:
        raise ValueError("core lock changed, review the reference sample")
    if tuple(baseline["cases"]) != CASES or tuple(report["cases"]) != CASES:
        raise ValueError("incomplete case set")
    for name in CASES:
        if report["cases"][name]["bytes"] != baseline["cases"][name]["bytes"]:
            raise ValueError("changed input or output for " + name)


def command(args, timeout):
    return subprocess.run(args, check=True, cwd=ROOT, stdout=subprocess.PIPE, timeout=timeout).stdout


def measure(smoke):
    if not (CORE / "org/openehr/bridge/ClinicalData.class").is_file():
        raise SystemExit("Build the core first with python3 scripts/core.py build")
    deps = command([sys.executable, "scripts/core.py", "classpath"], 30).decode().strip()
    cp = str(CORE) + os.pathsep + deps
    with TemporaryDirectory() as classes:
        command(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-source", "21", "-target", "21",
                 "-encoding", "UTF-8", "-cp", cp, "-d", classes, str(HERE / "Benchmark.java")], 60)
        args = ["java", *JVM, "-cp", classes + os.pathsep + cp, "Benchmark", "smoke" if smoke else "sample"]
        runs = [json.loads(command(args, 180)) for _ in range(1 if smoke else 3)]
    return summarize(runs, smoke)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="one short JVM run for integrity checks only")
    result = measure(parser.parse_args().smoke)
    # Keep the candidate available for review even when the reference check fails.
    print(json.dumps(result, indent=2), flush=True)
    verify(result, json.loads((HERE / "evidence.json").read_bytes()))
