#!/usr/bin/env python3
"""Run fixed synthetic FHIRPath examples with the R4 engine in the pinned HL7 CLI."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HL7 = runpy.run_path(str(ROOT / "scripts/validate-questionnaires.py"))
EXAMPLES = ROOT / "examples/sdc/expressions"
FIXTURES = {
    "request-stu3.json": "045fa551c0b55258e436439bfca58d0cac0637a309b725f13675b3a12e573f9f",
    "request.json": "528d6049cd829557bd523d43fab4a7e75e688be7ca12df2d425bf8357eefdee8",
    "resource.json": "b6e08a036b98654cc7a794650ae8c58c68c0824a946d17084726f11a8de19bad",
}


def stage(examples, cache, folder):
    for name, digest in FIXTURES.items():
        path = examples / name
        HL7["require"](path.is_file() and path.resolve() == path, "Invalid fixture path")
        with path.open("rb") as stream:
            raw = stream.read(65537)
        HL7["require"](len(raw) <= 65536 and HL7["digest"](raw) == digest, "Unreviewed fixture")
        (folder / name).write_bytes(raw)

    # The engine uses the compiled R4 model. No IG or package cache is needed.
    jar = HL7["JAR"]
    source = cache / jar
    HL7["require"](source.is_file() and not source.is_symlink(), "Missing or invalid validator JAR")
    shutil.copyfile(source, folder / jar)
    HL7["require"](HL7["file_digest"](folder / jar) == HL7["PIN"]["validator"]["sha256"],
                   "Validator JAR hash mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=os.environ.get("POC_CACHE", ".cache/hl7"))
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        stage(EXAMPLES, args.cache, folder)
        result = subprocess.run(
            ["java", "-Xmx256m", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
             "-Duser.language=en", "-Duser.country=US", "-cp", HL7["JAR"], HERE / "CheckFhirPath.java"],
            cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=60)
        checks = json.loads(result.stdout, object_pairs_hook=HL7["unique_object"])
    report = {"validator": HL7["PIN"]["validator"], "engine": "org.hl7.fhir.r4.fhirpath.FHIRPathEngine",
              "fhir": "4.0.1", "fixtureSha256": FIXTURES, "checks": checks}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        sys.exit("FHIRPath checks failed. Check the trusted synthetic fixtures, Java 21 and validator cache.")
