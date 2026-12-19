"""Run the isolated ADL mutation suite and optionally compare a second parser, offline."""
import argparse
import csv
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--independent", action="store_true", help="Also compile the pinned Ehrtslib parser with Node 24")
    options = args.parse_args()
    java = runpy.run_path(str(ROOT / "scripts/comparison-java.py"))
    cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache")).resolve()
    if cache.is_relative_to(ROOT) or os.pathsep in str(cache):
        raise SystemExit("Invalid comparison cache")
    with java["LOCK"].open(encoding="utf-8") as stream:
        jars = [java["jar"](item, cache / "java-m2", False) for item in csv.DictReader(stream, delimiter="\t")]
    with tempfile.TemporaryDirectory(prefix="bridge-adl-") as work:
        subprocess.run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none", "-encoding", "UTF-8",
                        "-cp", os.pathsep.join(jars), "-d", work, HERE.parent / "java/AdlReader.java",
                        HERE / "AdlTests.java"], cwd=ROOT, check=True, timeout=90)
        cp = os.pathsep.join([work, *jars])
        cmd = ["java", "-Xmx256m", "-cp", cp, "AdlTests"]
        if options.independent:
            result = subprocess.run([*cmd, "--samples"], cwd=ROOT, check=True, timeout=90, stdout=subprocess.PIPE)
            subprocess.run(["node", HERE / "check.mjs", work, cache], cwd=ROOT, check=True, timeout=120,
                           input=result.stdout)
        else:
            subprocess.run(cmd, cwd=ROOT, check=True, timeout=90)


if __name__ == "__main__":
    main()
