"""Offline comparison of the Norwegian CKM mirror index with Archie and the unmodified ADL reader."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import runpy
import stat
import struct
import subprocess
import tarfile
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARCHIVE = "86ee6ce9b39b0a4e4d6ce6cebf64697bad71e393df528e536724cb06cdfb60ae"
REMOTE_DUPLICATES = "2ff23d4077f380c80ab8c74740bbb0e465439fee970cd7602165074b08dffcb6"
FIELDS = ("original", "nb", "nn", "no", "nbPlaceholders", "nnPlaceholders", "nbKeysSha256")


def require(ok, reason):
    if not ok:
        raise SystemExit(reason)


def inputs(path, index):
    # Pin the complete bounded snapshot before opening the tar. Never extract to disk.
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "Expected a regular archive")
        snapshot = stream.read(4 * 1024 * 1024 + 1)
    require(sha256(snapshot).hexdigest() == ARCHIVE, "Wrong Norwegian mirror archive digest")
    with index.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    by_id = {row["id"]: row for row in rows}
    require(len(rows) == len(by_id) == 442, "Incomplete index or repeated identifier")
    sources = []
    with tarfile.open(fileobj=BytesIO(snapshot), mode="r|gz") as archive:
        for entry in archive:
            name = PurePosixPath(entry.name)
            if name.suffix != ".adl":
                continue
            require(entry.isfile() and 0 < entry.size <= 1 << 20, "Invalid ADL member")
            scope = {"local": "national", "remote": "remote"}.get(name.parts[1])
            row = by_id.pop(name.stem, None)
            data = archive.extractfile(entry).read()
            require(row and scope and scope == row["scope"] and sha256(data).hexdigest() == row["sha256"],
                    "Index identifier, scope or source digest mismatch")
            sources.append((row, data))
    require(not by_id and Counter(row["scope"] for row, _ in sources) == {"national": 349, "remote": 93},
            "Incomplete source comparison")
    return sources


def inspect(sources):
    tools = runpy.run_path(str(ROOT / "scripts/comparison-java.py"))
    cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache")).resolve()
    require(not cache.is_relative_to(ROOT), "Use a comparison cache outside the repository")
    with tools["LOCK"].open(encoding="utf-8") as stream:
        jars = [tools["jar"](row, cache / "java-m2", False) for row in csv.DictReader(stream, delimiter="\t")]
    with TemporaryDirectory(prefix="bridge-ckm-") as work:
        require(os.pathsep not in work, "Invalid classpath")
        java = ["java", "-Xmx384m", "-XX:+ExitOnOutOfMemoryError", "-Duser.language=en", "-Duser.country=US",
                f"-Djava.io.tmpdir={work}", f"-Duser.home={work}", "-Djavax.xml.accessExternalDTD=",
                "-Djavax.xml.accessExternalSchema=", "-Djavax.xml.accessExternalStylesheet="]
        subprocess.run([*java, "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none", "-encoding", "UTF-8",
                        "-cp", os.pathsep.join(jars), "-d", work, HERE / "ArchieAudit.java",
                        ROOT / "formats/java/AdlReader.java"], cwd=work, timeout=90, check=True)
        packet = b"".join(struct.pack(">I", len(data)) + data for _, data in sources) + bytes(4)
        result = subprocess.run([*java, "-cp", os.pathsep.join([work, *jars]), "ArchieAudit"], cwd=work,
                                input=packet, capture_output=True, check=True, timeout=240)
        return [json.loads(line) for line in result.stdout.splitlines()]


def compare(sources, results):
    totals = {name: Counter() for name in ("national", "remote")}
    for (row, _), parsed in zip(sources, results, strict=True):
        scope = row["scope"]
        # A template's dependency list supplies no subdomain for these historical files.
        if scope == "dependency":
            totals.setdefault(scope, Counter())
        stats = totals[scope]
        stats["files"] += 1
        require(parsed["sha256"] == row["sha256"], "Java input digest mismatch")
        require(parsed["raw"] == "ADLParseException", "Unexpected raw Archie result")
        require(parsed["rawRefused"] and parsed["withoutBomRefused"], "Unexpected bridge ADL acceptance")
        stats["rawArchieExceptions"] += 1
        stats["rawReaderRefused"] += 1
        stats["withoutBomReaderRefused"] += 1
        if row["sha256"] == REMOTE_DUPLICATES:
            require(scope == "remote" and parsed["withoutBom"] == "RuntimeException",
                    "Unexpected duplicate-key control result")
            stats["withoutBomArchieExceptions"] += 1
            continue
        require(parsed["withoutBom"] == "parsed" and parsed["idHash"] == sha256(row["id"].encode()).hexdigest(),
                "Archie parse or identifier mismatch")
        stats["withoutBomParsed"] += 1
        stats["withWarnings"] += int(parsed["withoutBomWarnings"] > 0)
        stats["warnings"] += parsed["withoutBomWarnings"]
        if scope in ("national", "dependency"):
            for field in FIELDS:
                require(str(parsed[field]) == row[field], "Archie comparison failed for " + field)
            stats[scope + "RowsCompared"] += 1
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True, help="Local pinned Arketyper-no/ckm tar.gz")
    items = inputs(parser.parse_args().archive, HERE / "archetypes.tsv")
    print(json.dumps(compare(items, inspect(items)), sort_keys=True, indent=2))
