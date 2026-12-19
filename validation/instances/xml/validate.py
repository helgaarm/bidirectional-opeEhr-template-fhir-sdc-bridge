"""Check synthetic R4 XML with the independent parser in the pinned HL7 validator JAR."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import stat
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CASES = ("medicines", "measurements")
ADAPTER = runpy.run_path(str(HERE / "adapter.py"))
from_xml, to_xml = ADAPTER["from_xml"], ADAPTER["to_xml"]
LIMIT = ADAPTER["LIMIT"]


def _tokens(data):
    # Compare decimal scale too. Native Python equality would equate false and zero.
    def number(text):
        return ("number", text)

    return json.loads(data, parse_int=number, parse_float=number)


def _fixture(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise SystemExit("Expected a regular file")
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise SystemExit("Fixture too large")
    return data


def check():
    pin = json.loads((ROOT / "scripts/hl7-validator.lock.json").read_bytes())["validator"]
    source = Path(os.environ.get("POC_CACHE", ".cache/hl7")) / "validator_cli.jar"
    if source.is_symlink() or not source.is_file():
        raise SystemExit("Prepare the pinned HL7 validator first")
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        jar = folder / source.name
        shutil.copyfile(source, jar)
        with jar.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != pin["sha256"]:
                raise SystemExit("HL7 validator digest mismatch")

        expected = {}
        for case in CASES:
            base = ROOT / "examples/data" / case
            data = _fixture(base / "response.json")
            xml = _fixture(base / "response.xml")
            if to_xml(data) != xml or _tokens(from_xml(xml)) != _tokens(data):
                raise SystemExit("Response fixture mismatch")
            expected[case] = _tokens(data)
            (folder / (case + ".xml")).write_bytes(xml)

        subprocess.run(["java", "-Xmx384m", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                        "-Djavax.xml.accessExternalDTD=", "-Djavax.xml.accessExternalSchema=",
                        "-Djdk.xml.maxElementDepth=20", "-cp", jar.name, HERE / "ReadResponse.java"],
                       cwd=folder, check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for case in CASES:
            if _tokens(_fixture(folder / (case + ".json"))) != expected[case]:
                raise SystemExit("HL7 parser readback mismatch")
    print(f"HL7 {pin['version']} R4 parser matched {len(CASES)} XML responses and refused unknown content.")


if __name__ == "__main__":
    try:
        check()
    except (OSError, ValueError, RecursionError, subprocess.SubprocessError):
        raise SystemExit("Independent R4 XML check failed") from None
