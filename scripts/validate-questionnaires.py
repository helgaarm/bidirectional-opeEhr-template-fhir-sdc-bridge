#!/usr/bin/env python3
"""Offline HL7 checks on local R4 Questionnaire or conversion JSON files."""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

LOCK = Path(__file__).with_name("hl7-validator.lock.json")
PIN = json.loads(LOCK.read_bytes())
SDC_LOCK = LOCK.with_name("hl7-sdc-extensions.lock.json")
SDC_ARCHIVE = "hl7.fhir.uv.sdc.tgz"
SDC_DIR = "sdc-extensions"
BASE = "http://hl7.org/fhir/StructureDefinition/"
JAR = "validator_cli.jar"
LIMIT = 1024 * 1024
ERROR_PATHS = {"que-2": "Questionnaire", "que-1": "Questionnaire.item[0]"}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def artifacts(sdc=None):
    cli = PIN["validator"]
    release = "https://github.com/hapifhir/org.hl7.fhir.core/releases/download/"
    yield JAR, release + cli["version"] + "/" + JAR, cli["sha256"]
    for package in PIN["packages"]:
        name, version = package["name"], package["version"]
        url = f"https://packages2.fhir.org/packages/{name}/{version}"
        if name == "hl7.fhir.r4.core":
            url = "https://hl7.org/fhir/R4/hl7.fhir.r4.core.tgz"
        yield name + ".tgz", url, package["sha256"]
    if sdc is not None:
        yield SDC_ARCHIVE, "https://hl7.org/fhir/uv/sdc/STU4/package.tgz", sdc["sha256"]


def prepare(cache, folder, fetch, sdc=None):
    # Only acquisition mode may download. It never consumes a questionnaire.
    for name, url, expected in artifacts(sdc):
        source = cache / name
        require(not source.is_symlink(), "Unexpected cache symlink")
        if fetch and not source.exists():
            with TemporaryDirectory(dir=cache) as directory:
                tmp = Path(directory) / name
                subprocess.run(["curl", "-qfsSL", "--proto", "=https", "--proto-redir", "=https",
                                "--max-time", "180", "--retry", "2", url, "-o", str(tmp)],
                               timeout=560, check=True)
                require(file_digest(tmp) == expected, "Download hash mismatch for " + name)
                tmp.replace(source)
        require(source.is_file(), "Missing " + name + ". Prepare the cache with --fetch-only.")
        # Verify the exact local bytes used in the isolated validation directory.
        target = source if fetch else Path(shutil.copyfile(source, folder / name))
        require(file_digest(target) == expected, "Cache hash mismatch for " + name)
    if not fetch:
        for package in PIN["packages"]:
            name, version = package["name"], package["version"]
            with tarfile.open(folder / (name + ".tgz"), "r:gz") as archive:
                archive.extractall(folder / ".fhir/packages" / f"{name}#{version}", filter="data")
        if sdc is not None:
            # Load only the two pinned extension definitions. No profile or transitive IG loading.
            definitions = folder / SDC_DIR
            definitions.mkdir()
            with tarfile.open(folder / SDC_ARCHIVE, "r:gz") as archive:
                for stem in ("calculatedExpression", "initialExpression"):
                    name = f"StructureDefinition-sdc-questionnaire-{stem}.json"
                    member = archive.getmember("package/" + name)
                    require(member.isfile() and member.size <= LIMIT, "Invalid SDC definition")
                    with archive.extractfile(member) as stream:
                        raw = stream.read()
                    require(digest(raw) == sdc["definitions"][name], "SDC definition hash mismatch")
                    (definitions / name).write_bytes(raw)


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def unsupported_number(_):
    raise SystemExit("Only integer JSON number tokens are supported by this milestone")


def load(path):
    require(path.is_file() and not path.is_symlink(), "Expected regular input file")
    with path.open("rb") as source:
        raw = source.read(LIMIT + 1)
    require(len(raw) <= LIMIT, "Input exceeds 1 MiB")
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                     parse_float=unsupported_number, parse_constant=unsupported_number)
    require(isinstance(doc, dict), "Expected JSON object")
    q = doc if "resourceType" in doc else doc.get("questionnaire")
    require(isinstance(q, dict) and q.get("resourceType") == "Questionnaire",
            "Expected Questionnaire or a conversion envelope with questionnaire")
    require(isinstance(q.get("item"), list) and q["item"] and
            isinstance(q["item"][0], dict) and isinstance(q["item"][0].get("linkId"), str),
            "A first item with linkId is needed for negative controls")
    source_hash = None
    if q is not doc:
        # Record the envelope's stated provenance only. The bridge replay verifies linkage.
        source_hash = doc["report"]["source"]["sha256"]
        require(re.fullmatch("[0-9a-f]{64}", source_hash), "Invalid envelope source digest")
    return digest(raw), q, source_hash


def controls(q):
    duplicate = deepcopy(q)
    duplicate["item"].append({"type": "boolean", "linkId": q["item"][0]["linkId"], "text": "Probe"})
    empty = deepcopy(q)
    empty["item"] = [{"type": "group", "linkId": "probe", "text": "Probe"}]
    return [("duplicate-link", duplicate, "que-2"), ("empty-group", empty, "que-1")]


def extension(obj, key, field):
    values = [e[field] for e in obj.get("extension", []) if e["url"] == BASE + key]
    require(len(values) == 1, "Missing or duplicate validator metadata")
    return values[0]


def summarize(outcome, expected):
    # Never echo raw validator messages, source paths or clinical text.
    require(outcome["resourceType"] == "OperationOutcome" and outcome["issue"], "Invalid outcome")
    messages = Counter()
    errors = []
    for issue in outcome["issue"]:
        severity = issue["severity"]
        require(severity in ("information", "warning", "error", "fatal"), "Unknown severity")
        ids = [e["valueCode"] for e in issue.get("extension", [])
               if e["url"] == BASE + "operationoutcome-message-id"]
        code = ids[0] if len(ids) == 1 else ""
        key = {
            BASE + "DomainResource#dom-6": "dom-6",
            BASE + "Questionnaire#que-1": "que-1",
            BASE + "Questionnaire#que-2": "que-2",
            "TERMINOLOGY_TX_WARNING": "terminology-warning",
        }.get(code, "other")
        if key == "terminology-warning" and issue.get("expression") == ["Questionnaire.language"]:
            key = "language-terminology-warning"
        messages[(severity, key)] += 1
        if severity in ("error", "fatal"):
            errors.append((severity, key, issue.get("expression")))
    passed = errors == ([("error", expected, [ERROR_PATHS[expected]])] if expected else [])
    return {"matchedExpectation": passed, "messages": [
        {"severity": severity, "category": key, "count": count}
        for (severity, key), count in sorted(messages.items())]}


def validate(folder, inputs, sdc=None):
    cases = {}
    for i, (input_hash, q, source_hash) in enumerate(inputs, 1):
        cases[f"input-{i}"] = (q, input_hash, source_hash, None)
    for name, q, expected in controls(inputs[0][1]):
        cases[name] = (q, None, None, expected)
    records = {}
    for name, (q, input_hash, source_hash, expected) in cases.items():
        raw = json.dumps(q, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        file = name + ".json"
        (folder / file).write_bytes(raw)
        records[file] = {"case": name, "validatedBytesSha256": digest(raw)}
        if expected:
            records[file]["expectedError"] = expected
            records[file]["expectedExpression"] = ERROR_PATHS[expected]
        else:
            records[file]["inputSha256"] = input_hash
            if source_hash:
                records[file]["declaredSourceSha256"] = source_hash

    extensions = ["-ig", SDC_DIR] if sdc is not None else []
    subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                    "-jar", JAR, "-version", "4.0.1", "-tx", "n/a", "-no-http-access",
                    "-allow-example-urls", "true", *extensions, "-output", "results.json", *records],
                   cwd=folder, timeout=180, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # -output can exit zero with validation errors. Match each OperationOutcome by file.
    result = json.loads((folder / "results.json").read_bytes())
    require(result["resourceType"] == "Bundle" and result["type"] == "collection", "Invalid result")
    pending = set(records)
    for entry in result["entry"]:
        outcome = entry["resource"]
        file = extension(outcome, "operationoutcome-file", "valueString")
        require(file in pending, "Unexpected or duplicate outcome")
        pending.remove(file)
        records[file].update(summarize(outcome, records[file].get("expectedError")))
    require(not pending, "Missing outcome")
    return {"validator": PIN["validator"], "packages": PIN["packages"], "lockSha256": file_digest(LOCK),
            **({"sdcExtensions": sdc, "sdcLockSha256": file_digest(SDC_LOCK)} if sdc is not None else {}),
            "fhir": "4.0.1", "http": False, "terminologyServer": False,
            "allowExampleUrls": True, "cases": list(records.values())}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=os.environ.get("POC_CACHE", ".cache/hl7"))
    cli.add_argument("--fetch-only", action="store_true", help="Fetch pinned tools only, then stop")
    cli.add_argument("--sdc-extensions", action="store_true",
                     help="Include only the SDC 4.0.0 calculatedExpression and initialExpression definitions")
    cli.add_argument("inputs", nargs="*", type=Path)
    args = cli.parse_args()
    sdc = None
    if args.sdc_extensions:
        sdc = json.loads(SDC_LOCK.read_bytes(), object_pairs_hook=unique_object)
        require(sdc["name"] == "hl7.fhir.uv.sdc" and sdc["version"] == "4.0.0",
                "Expected the SDC 4.0.0 extension lock")
    if args.fetch_only:
        require(not args.inputs, "Acquisition does not accept inputs")
        args.cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        prepare(args.cache, None, True, sdc)
        return 0
    require(1 <= len(args.inputs) <= 16, "Supply 1 to 16 trusted local fixtures")
    inputs = [load(path) for path in args.inputs]
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        prepare(args.cache, folder, False, sdc)
        report = validate(folder, inputs, sdc)
    print(json.dumps(report, indent=2))
    return 0 if all(case["matchedExpectation"] for case in report["cases"]) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError, RecursionError, tarfile.TarError,
            subprocess.SubprocessError):
        sys.exit("Validation could not complete. Check the trusted fixtures, toolchain and cache.")
