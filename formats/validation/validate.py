#!/usr/bin/env python3
"""Run the pinned HL7 validator on one explicit FHIR release, offline."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BASE = runpy.run_path(str(HERE.parents[1] / "scripts/validate-questionnaires.py"))
require = BASE["require"]
file_digest = BASE["file_digest"]
LOCK = HERE / "packages.lock.json"
NEW = json.loads(LOCK.read_bytes(), object_pairs_hook=BASE["unique_object"])
CORE = {"4.0.1": "hl7.fhir.r4.core", "4.3.0": "hl7.fhir.r4b.core", "5.0.0": "hl7.fhir.r5.core"}
SDC = {s["version"]: s for s in NEW["sdc"]}
SDC_URL = "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire-"
SD = BASE["BASE"]
ITEM = "Questionnaire.item[0]"
EXT = ITEM + ".extension[0]"


def filename(package):
    name, version = package["name"], package["version"]
    if (name, version) in {("hl7.fhir.uv.sdc", "3.0.0"), ("hl7.fhir.uv.extensions.r5", "5.2.0")}:
        name += "-" + version
    return name + ".tgz"


def packages(fhir):
    # Keep a single core in the temporary cache. The CLI loads both extension
    # pack versions on R5 because hl7.terminology depends on 5.1.0.
    selected = []
    for package in BASE["PIN"]["packages"] + NEW["packages"]:
        name = package["name"]
        if name in CORE.values():
            if name != CORE[fhir]:
                continue
            require(package["version"] == fhir, "Incorrect core release")
        elif fhir == "5.0.0":
            if name in {"hl7.terminology.r4", "hl7.fhir.uv.extensions.r4", "hl7.fhir.uv.extensions"}:
                continue
        elif package in NEW["packages"]:
            continue
        selected.append(package)
    require(sum(p["name"] == CORE[fhir] for p in selected) == 1, "Missing or duplicate core")
    return selected


def fetch(cache):
    # Reuse the existing CLI and support package lock and acquisition checks.
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    BASE["prepare"](cache, None, True, SDC["4.0.0"])
    urls = {
        "hl7.fhir.r4b.core.tgz": "https://hl7.org/fhir/R4B/hl7.fhir.r4b.core.tgz",
        "hl7.fhir.r5.core.tgz": "https://hl7.org/fhir/R5/hl7.fhir.r5.core.tgz",
        "hl7.fhir.uv.extensions.r5-5.2.0.tgz": "https://packages.fhir.org/hl7.fhir.uv.extensions.r5/5.2.0",
        "hl7.fhir.uv.sdc-3.0.0.tgz": "https://hl7.org/fhir/uv/sdc/STU3/package.tgz",
    }
    for package in NEW["packages"] + [SDC["3.0.0"]]:
        name = filename(package)
        url = urls[name]
        source = cache / name
        require(not source.is_symlink(), "Unexpected cache symlink")
        if not source.exists():
            with TemporaryDirectory(dir=cache) as directory:
                tmp = Path(directory) / name
                subprocess.run(["curl", "-qfsSL", "--proto", "=https", "--proto-redir", "=https",
                                "--max-time", "180", "--retry", "2", url, "-o", str(tmp)],
                               timeout=560, check=True)
                require(file_digest(tmp) == package["sha256"], "Download hash mismatch for " + name)
                tmp.replace(source)
        require(source.is_file() and file_digest(source) == package["sha256"],
                "Cache hash mismatch for " + name)


def prepare(cache, folder, selected, sdc):
    def verified(name, pin):
        source = cache / name
        require(source.is_file() and not source.is_symlink(), "Missing or unsafe cache file " + name)
        local = Path(shutil.copyfile(source, folder / name))
        require(file_digest(local) == pin["sha256"], "Cache hash mismatch for " + name)
        return local

    verified(BASE["JAR"], BASE["PIN"]["validator"])
    for package in selected:
        dest = folder / ".fhir/packages" / (package["name"] + "#" + package["version"])
        with tarfile.open(verified(filename(package), package), "r:gz") as archive:
            archive.extractall(dest, filter="data")
    if sdc:
        dest = folder / BASE["SDC_DIR"]
        dest.mkdir()
        with tarfile.open(verified(filename(sdc), sdc), "r:gz") as archive:
            for name, sha256 in sdc["definitions"].items():
                member = archive.getmember("package/" + name)
                require(Path(name).name == name and member.isfile() and member.size <= BASE["LIMIT"],
                        "Invalid SDC definition")
                with archive.extractfile(member) as stream:
                    raw = stream.read()
                require(BASE["digest"](raw) == sha256, "SDC definition hash mismatch")
                definition = json.loads(raw)
                require(definition["version"] == sdc["version"] and definition["fhirVersion"] == "4.0.1",
                        "SDC release mismatch")
                (dest / name).write_bytes(raw)


def controls(fhir, sdc):
    # Fixed probes are independent of the input's status, profiles and logic.
    def probe(typ, **fields):
        return {"resourceType": "Questionnaire", "language": "en", "status": "draft",
                "item": [{"linkId": "probe", "type": typ, "text": "Probe", **fields}]}

    for name, q, expected in BASE["controls"](probe("boolean")):
        if name == "empty-group" and fhir != "4.0.1":
            yield name, q, [("warning", "que-1b", ITEM)]
        else:
            yield name, q, [("error", expected, BASE["ERROR_PATHS"][expected])]

    for typ in ("choice", "coding"):
        options = [{"valueCoding": {"system": "https://example.org/fhir/CodeSystem/probe", "code": "a"}}]
        valid = (typ == "coding") == (fhir == "5.0.0")
        yield typ, probe(typ, answerOption=options), [] if valid else [
            ("error", "que-5", ITEM), ("error", "UNABLE_TO_INFER_CODESYSTEM", ITEM + ".type"),
            ("error", "Terminology_TX_NoValid_16", ITEM + ".type")]

    # The pinned extension package enforces a required-item invariant for maxOccurs.
    # This control protects the optional repeated question in the multilingual fixture.
    cap = [{"url": SD + "questionnaire-maxOccurs", "valueInteger": 2}]
    yield "optional-maximum", probe("text", required=False, repeats=True, extension=cap), [
        ("error", "Profile_EXT_Not_Here", ITEM)]

    if sdc:
        for stem in ("calculatedExpression", "initialExpression"):
            wrong_type = [{"url": SDC_URL + stem, "valueString": "1"}]
            yield stem + "-as-string", probe("integer", extension=wrong_type), [
                ("error", "Extension_EXT_Type", EXT),
                ("error", "Validation_VAL_Profile_Minimum", EXT + ".value.ofType(string)"),
                ("error", "exp-1", EXT + ".value.ofType(string)")]


def summarize(outcome, expected):
    require(outcome["resourceType"] == "OperationOutcome" and outcome["issue"], "Invalid outcome")
    categories = {
        SD + "DomainResource#dom-6": "dom-6",
        SD + "Expression#exp-1": "exp-1",
        **{SD + "Questionnaire#" + code: code for code in ("que-1", "que-1b", "que-2", "que-5")},
        **{code: code for code in ("Extension_EXT_Type", "Validation_VAL_Profile_Minimum",
                                   "UNABLE_TO_INFER_CODESYSTEM", "TERMINOLOGY_TX_WARNING",
                                   "Profile_EXT_Not_Here", "TERMINOLOGY_TX_SYSTEM_NO_CODE",
                                   "Terminology_TX_NoValid_15", "Terminology_TX_NoValid_16",
                                   "Terminology_TX_NoValid_18")},
    }
    messages = Counter()
    checked = []
    for issue in outcome["issue"]:
        severity = issue["severity"]
        require(severity in {"information", "warning", "error", "fatal"}, "Unknown issue severity")
        ids = [e["valueCode"] for e in issue.get("extension", [])
               if e["url"] == SD + "operationoutcome-message-id"]
        code = categories.get(ids[0], "other") if len(ids) == 1 else "other"
        messages[severity, code] += 1
        if severity in ("error", "fatal") or (expected and code == "que-1b"):
            paths = issue.get("expression", [])
            checked.append((severity, code, paths[0] if len(paths) == 1 else None))
    # Suppress source paths, input text and raw diagnostics. Compare an exact
    # multiset of errors, including their locations, even when Java exits zero.
    return {"matchedExpectation": Counter(checked) == Counter(expected), "messages": [
        {"severity": severity, "category": code, "count": count}
        for (severity, code), count in sorted(messages.items())]}


def validate(folder, fhir, sdc, inputs):
    records = {}
    expectations = {}

    def write(name, q, expected):
        raw = json.dumps(q, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        file = name + ".json"
        (folder / file).write_bytes(raw)
        expectations[file] = expected
        records[file] = {"case": name, "validatedBytesSha256": BASE["digest"](raw)}
        return records[file]

    for index, (input_hash, q, source_hash) in enumerate(inputs, 1):
        row = write(f"input-{index}", q, [])
        row["inputSha256"] = input_hash
        if source_hash:
            row["declaredSourceSha256"] = source_hash
    for name, q, expected in controls(fhir, sdc):
        row = write(name, q, expected)
        row["expectedIssues"] = [{"severity": s, "category": c, "expression": p} for s, c, p in expected]

    extensions = ["-ig", BASE["SDC_DIR"]] if sdc else []
    subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                    "-jar", BASE["JAR"], "-version", fhir, "-tx", "n/a", "-no-http-access",
                    "-allow-example-urls", "true", *extensions, "-output", "results.json", *records],
                   cwd=folder, timeout=180, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    result = json.loads((folder / "results.json").read_bytes(), object_pairs_hook=BASE["unique_object"])
    require(result["resourceType"] == "Bundle" and result["type"] == "collection", "Invalid result")
    for entry in result["entry"]:
        outcome = entry["resource"]
        file = BASE["extension"](outcome, "operationoutcome-file", "valueString")
        require(file in expectations, "Unexpected or duplicate outcome")
        records[file].update(summarize(outcome, expectations.pop(file)))
    require(not expectations, "Missing outcome")
    return list(records.values())


def load(path, fhir):
    result = BASE["load"](path)
    profiles = result[1].get("meta", {}).get("profile", [])
    require(isinstance(profiles, list), "Expected profile list")
    for profile in profiles:
        require(isinstance(profile, str), "Expected canonical profile")
        if profile.startswith(SD + "Questionnaire|"):
            require(profile == SD + "Questionnaire|" + fhir, "Base Questionnaire profile release mismatch")
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=os.environ.get("POC_CACHE", ".cache/hl7"))
    cli.add_argument("--fetch-only", action="store_true", help="Acquire all pinned artifacts and stop")
    cli.add_argument("--fhir", choices=CORE)
    cli.add_argument("--sdc", choices=SDC, help="Load three selected R4 extension definitions")
    cli.add_argument("inputs", nargs="*", type=Path)
    args = cli.parse_args()
    if args.fetch_only:
        require(not (args.inputs or args.fhir or args.sdc), "Acquisition accepts only --cache")
        fetch(args.cache)
        return 0

    require(args.fhir and 1 <= len(args.inputs) <= 16, "Specify --fhir and 1–16 local fixtures")
    require(not args.sdc or args.fhir == "4.0.1", "Selected SDC definitions require FHIR 4.0.1")
    sdc = SDC.get(args.sdc)
    selected = packages(args.fhir)
    inputs = [load(path, args.fhir) for path in args.inputs]
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        prepare(args.cache, folder, selected, sdc)
        cases = validate(folder, args.fhir, sdc, inputs)
    print(json.dumps({"validator": BASE["PIN"]["validator"], "baseLockSha256": file_digest(BASE["LOCK"]),
                      "lockSha256": file_digest(LOCK), "packages": selected, "fhir": args.fhir,
                      "sdcExtensions": sdc, "http": False, "terminologyServer": False,
                      "allowExampleUrls": True, "cases": cases}, indent=2))
    return 0 if all(case["matchedExpectation"] for case in cases) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, tarfile.TarError,
            subprocess.SubprocessError):
        sys.exit("Validation could not complete. Check the trusted fixtures, toolchain and cache.")
