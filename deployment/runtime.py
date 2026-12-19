#!/usr/bin/env python3
"""Stage a fixed synthetic exercise from checked local files, then run it once."""
import argparse
import csv
import hashlib
import lzma
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
JARS = runpy.run_path(str(ROOT / "scripts/locked_jars.py"))
NOBLE = runpy.run_path(str(HERE / "noble.py"))
CASE = Path("examples/data/measurements")
FIXTURES = {
    Path("mappings/openehr/r4-generic-storage.json"): "f28dfac6e9fdeeb844951b2a1ea7779a327e71f709812b4ccfbddc5b6ff5e9fa",
    CASE / "mapping.json": "a85e8add528042e900ec4cd0ec730a5682db7f0f4d3d6f29ee9837d1be29d18c",
    CASE / "questionnaire.json": "8bfaf4238cd722a54966fe927afa9f58a13ca57c28c1b8291a447c8c825aa307",
    CASE / "model.json": "321ad4d2c7662c6a01b4a33c6a8dbc0edabd6cea4470e34b2e2e1514faa41d11",
}
REQUEST = "19849bd8001d2dcbec21e4f1598b2112ae8f90b35f07fb7a7635d194edec1a43"
NOTICES = {
    "LICENSE": "92c7c2e1a77b25328276e5ad6a4397205a8eecab97a92fd0c8e5ecc2ef11208a",
    "core/NOTICES.md": "e37986be5801eaac5ebe42ddc4a28b252b6b89084d4601a425bf76fee7e30ee6",
}


def copy(source, target, digest=None):
    if source.resolve() != source or not source.is_file():
        raise ValueError("Unsafe input")
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as reader, target.open("xb") as writer:
        shutil.copyfileobj(reader, writer)
    if digest is not None:
        with target.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError("Checksum mismatch")


def libraries(work, name, locks):
    # Retain jar order and keep SDK classes and bridge classes on separate JVM classpaths.
    jars = []
    limit = (8 if name == "core" else 32) * JARS["MIB"]
    for manifest, cache in locks:
        with (ROOT / manifest).open() as stream:
            if manifest.endswith(".tsv"):
                entries = ((row["sha256"], row["jar"]) for row in csv.DictReader(stream, delimiter="\t"))
            else:
                entries = (line.split() for line in stream)
            for digest, entry in entries:
                source = JARS["artifact"](cache, entry)
                if source.stat().st_size > limit:
                    raise ValueError("Oversized dependency")
                jar = f"{name}/{Path(entry).name}"
                copy(source, work / jar)
                jars.append((jar, digest))
    # Check after staging every file so a manifest cannot silently add another dependency.
    if not jars:
        raise ValueError("Empty classpath")
    for jar, digest in jars:
        JARS["verify"](work / jar, digest, limit)
    (work / f"{name}.cp").write_text(":".join(jar for jar, _ in jars))


def stage(work):
    m2 = Path(os.environ.get("BRIDGE_M2", ROOT / ".cache/m2")).resolve()
    sdk = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache")).resolve()
    hl7 = Path(os.environ.get("POC_CACHE", ROOT / ".cache/hl7")).resolve()
    libraries(work, "core", [("core/dependencies.sha256", m2)])
    libraries(work, "sdk", [("comparison/java/runtime.tsv", sdk / "java-m2"),
                             ("validation/instances/openehr/runtime.tsv", sdk / "instance-sdk")])
    fhir = runpy.run_path(str(ROOT / "validation/sdc/fhir/check.py"))
    for name, _, digest in fhir["HL7"]["artifacts"]():
        copy(hl7 / name, work / name, digest)
    copy(ROOT / "scripts/hl7-validator.lock.json", work / "hl7.json")
    for relative, digest in FIXTURES.items():
        copy(ROOT / relative, work / relative, digest)
    for relative, digest in NOTICES.items():
        copy(ROOT / relative, work / relative, digest)

    # Separate the previous record from the launch request without reserializing a single token.
    request = ROOT / "examples/sdc/population/measurements/request.json"
    if request.resolve() != request or request.stat().st_size > 524288:
        raise ValueError("Unsafe request")
    raw = request.read_bytes()
    if hashlib.sha256(raw).hexdigest() != REQUEST:
        raise ValueError("Unreviewed exercise")
    child = fhir["child"]
    record = child(child(child(child(raw, "source"), "records"), 0), "composition")
    before, after = raw.split(record)
    for name, part in [("prefix", before), ("composition.json", record), ("suffix", after)]:
        (work / name).write_bytes(part)

    for name in ("canonical-model", "reverse-result"):
        relative = Path("schemas") / f"{name}.schema.json"
        copy(ROOT / relative, work / relative)
    for source in sorted((ROOT / "core/src/main/java/org/openehr/bridge").glob("*.java")):
        copy(source, work / "src" / source.name)
    copy(ROOT / "validation/instances/openehr/ValidateComposition.java", work / "ValidateComposition.java")
    copy(ROOT / "web/src/preview/model.ts", work / "model.ts")
    for name in ("runtime.mjs", "compile.sh"):
        copy(HERE / name, work / name)
    for path in [work, *work.rglob("*")]:
        path.chmod(0o755 if path.is_dir() else 0o644)
        os.utime(path, (0, 0))


def docker(context, reproduce, export=None):
    # Keep both the context and the run on a local engine, even when a remote builder is selected.
    endpoint = os.environ.get("DOCKER_HOST") or subprocess.check_output(
        ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
        text=True, timeout=15).strip()
    if not endpoint.startswith("unix:///"):
        raise SystemExit("The synthetic exercise requires Docker on a local Unix socket.")
    cli = ["docker", "--host", endpoint]
    NOBLE["stage"](context / "updates")
    copy(HERE / "Dockerfile", context / "Dockerfile")

    def build():
        command = [*cli, "build", "--builder=default", "--quiet", "--network=none", "--platform=linux/amd64",
                   "--build-arg", "SOURCE_DATE_EPOCH=0", "--provenance=false", "--pull=false"]
        if reproduce:
            command.append("--no-cache")
        image = subprocess.check_output([*command, "."], cwd=context, text=True, timeout=600).strip()
        if not re.fullmatch(r"sha256:[a-f0-9]{64}", image):
            raise ValueError("Unexpected image identifier")
        return image

    pack = runpy.run_path(str(HERE / "reproducible.py"))
    image = pack["produce"](cli, build, reproduce, export)
    subprocess.run([
        *cli, "run", "--rm", "--pull=never", "--network=none", "--read-only",
        "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=1g,mode=1777",
        "--user", "10001:10001", "--cap-drop=ALL", "--security-opt=no-new-privileges",
        "--pids-limit=192", "--memory=4g", "--cpus=2", image,
    ], check=True, timeout=420)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid runtime arguments (see --help)\n")


def main():
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--docker", action="store_true", help="Build and run the isolated Linux amd64 image")
    parser.add_argument("--reproduce", action="store_true", help="Require two identical uncached Docker archives")
    parser.add_argument("--image-archive", type=Path, help="Write the verified untagged tar outside the checkout")
    args = parser.parse_args()
    if args.image_archive and not (args.docker or args.reproduce):
        parser.error("An image archive requires a Docker build")
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder) / "app"
        stage(work)
        if args.docker or args.reproduce:
            docker(Path(folder), args.reproduce, args.image_archive)
        else:
            subprocess.run(["sh", "compile.sh"], cwd=work, check=True, timeout=120)
            subprocess.run(["node", "--disable-warning=ExperimentalWarning", "runtime.mjs"],
                           cwd=work, check=True, timeout=420)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, LookupError, lzma.LZMAError, subprocess.SubprocessError):
        raise SystemExit("Exercise failed. Check locked caches, local tools and the last completed step.") from None
