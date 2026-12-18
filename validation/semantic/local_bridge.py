"""Run the local Java CLI using only the prebuilt classes and pinned dependencies."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def command(*args, expected=0):
    locked = subprocess.check_output([sys.executable, "scripts/core.py", "classpath"], cwd=ROOT,
                                     text=True, timeout=15).strip()
    cp = os.pathsep.join((".cache/core/classes", locked))
    run = subprocess.run(["java", "-Xmx256m", "-cp", cp, "org.openehr.bridge.Main", *args],
                         cwd=ROOT, capture_output=True, timeout=45)
    if run.returncode != expected or run.stderr:
        raise AssertionError("Unexpected local bridge process outcome")
    return run.stdout
