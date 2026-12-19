#!/usr/bin/env python3
"""Replay an R4 reverse conversion and emit a validated draft ADL2 entry or test evidence."""
import argparse
import csv
import json
import os
from pathlib import Path
import runpy
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
JAVAC = ["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none", "-encoding", "UTF-8"]


def snapshot(path, target):
    if path.is_symlink() or not path.is_file():
        raise SystemExit("Expected regular local files")
    # Recheck the opened file to reject symlink swaps, pipes and devices on Linux.
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise SystemExit("Expected regular local files")
        data = stream.read(1024 * 1024 + 1)
    if len(data) > 1024 * 1024:
        raise SystemExit("Input exceeds 1 MiB")
    with target.open("xb") as output:
        output.write(data)


def replay(m2, work, source, result, fhir="4.0.1"):
    # Compile the seven-JAR core separately. No SDK or alternative Jackson on its classpath.
    if any(os.pathsep in str(p) for p in (m2, work)):
        raise SystemExit("Unexpected path separator")
    core = work / "core"
    cp = subprocess.check_output([sys.executable, ROOT / "scripts/core.py", "--m2", m2, "classpath"],
                                 cwd=ROOT, text=True, stderr=subprocess.PIPE, timeout=60).strip()
    sources = sorted((ROOT / "core/src/main/java").rglob("*.java"))
    subprocess.run([*JAVAC, "-d", core, "-cp", cp, *sources], cwd=ROOT, check=True, capture_output=True, timeout=90)
    command = ["verify-reverse"] if fhir == "4.0.1" else ["verify-reverse-fhir", fhir]
    check = subprocess.run(["java", "-Xmx256m", "-cp", str(core) + os.pathsep + cp,
                            "org.openehr.bridge.Main", *command, source, result],
                           cwd=ROOT, capture_output=True, timeout=90)
    if check.returncode or json.loads(check.stdout).get("replayVerified") is not True:
        raise SystemExit("Reverse conversion replay failed")


def project(cache, work, result, test):
    # The same locked classpath and checksum verifier as the executed Java comparison.
    if cache.is_relative_to(ROOT) or os.pathsep in str(cache):
        raise SystemExit("Use a comparison cache outside the repository")
    sdk = runpy.run_path(str(ROOT / "scripts/comparison-java.py"))
    with sdk["LOCK"].open(encoding="utf-8") as lock:
        jars = [sdk["jar"](row, cache / "java-m2", False) for row in csv.DictReader(lock, delimiter="\t")]
    classes = work / "archie"
    subprocess.run([*JAVAC, "-cp", os.pathsep.join(jars), "-d", classes,
                    ROOT / "validation/archetype/Draft.java"], cwd=work, check=True, capture_output=True, timeout=90)
    cmd = ["java", "-Xmx512m", "-Duser.language=en", "-Duser.country=US", "-cp", os.pathsep.join([str(classes), *jars]), "Draft"]
    if test:
        cmd.append("test")
    # Suppress raw parser diagnostics. Only a complete validated draft may reach stdout.
    run = subprocess.run(cmd, cwd=work, input=result.read_bytes(), capture_output=True, timeout=90)
    if run.returncode or not run.stdout:
        raise SystemExit("Draft refused. Expected an eligible review result and successful Archie checks")
    sys.stdout.buffer.write(run.stdout + (b"\n" if test else b""))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=os.environ.get("COMPARISON_CACHE",
                                                                  "/workspace/bridge-comparison-cache"))
    parser.add_argument("--m2", type=Path, default=os.environ.get("BRIDGE_M2", ROOT / ".cache/m2"),
                        help="Core Maven cache")
    parser.add_argument("--test", action="store_true", help="Run negative controls and emit JSON evidence")
    parser.add_argument("source", type=Path, help="Original R4 Questionnaire JSON")
    parser.add_argument("result", type=Path, help="Extended reverse result JSON")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        work = Path(directory)
        source, result = work / "source.json", work / "result.json"
        # The replay and the ADL projection see exactly the same envelope bytes.
        snapshot(args.source, source)
        snapshot(args.result, result)
        replay(args.m2.resolve(), work, source, result)
        project(args.cache.resolve(), work, result, args.test)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit("Draft generation failed during setup or validation") from None
