#!/usr/bin/env python3
"""Parse only the fixed AQL query using the locked offline EHRbase SDK."""
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
JAVA = runpy.run_path(str(ROOT / "scripts/comparison-java.py"))
QUERY_HASH = "83e02657d3e26a2a286af34821f3dbf3d2c706e3f523d68436f259a00746c3d0"


def main():
    cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache")).resolve()
    fixture = ROOT / "examples/sdc/aql/request.json"
    if cache.is_relative_to(ROOT) or os.pathsep in str(cache) or fixture.resolve() != fixture:
        raise ValueError("Unexpected path")
    with fixture.open("rb") as stream:
        data = stream.read(65537)
    if len(data) > 65536:
        raise ValueError("Oversized fixture")
    query = json.loads(data)["query"]["q"].encode("utf-8")
    if sha256(query).hexdigest() != QUERY_HASH:
        raise ValueError("Unreviewed query")
    with JAVA["LOCK"].open(encoding="utf-8") as stream:
        jars = [JAVA["jar"](item, cache / "java-m2", False) for item in csv.DictReader(stream, delimiter="\t")]
    with tempfile.TemporaryDirectory() as folder:
        if os.pathsep in folder:
            raise ValueError("Unexpected path")
        subprocess.run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none",
                        "-cp", os.pathsep.join(jars), "-d", folder, HERE / "ValidateAql.java"],
                       check=True, cwd=folder, timeout=60, capture_output=True)
        subprocess.run(["java", "-Xmx256m", "-cp", os.pathsep.join([folder, *jars]), "ValidateAql"],
                       check=True, cwd=folder, timeout=60, capture_output=True, input=query)
    print("EHRbase SDK 2.37.0 verified the fixed AQL syntax, parse tree and two controls.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, LookupError, AttributeError, TypeError, RecursionError, subprocess.SubprocessError):
        raise SystemExit("AQL check failed. Inspect the locked fixture, dependencies and SDK probe.") from None
