#!/usr/bin/env python3
"""Replay base R4, unmodified SDF definition and explicit draft profile checks offline."""
import argparse
from copy import deepcopy
from decimal import InvalidOperation
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = ROOT / "examples/helsenorge"
RUNNER = runpy.run_path(str(ROOT / "validation/sdc/fhir/check.py"))
RUNNER["INFORMATION"].update(MSG_DEPENDS_ON_DEPRECATED_NOTE="deprecated-dependency",
                             UNKNOWN_CODESYSTEM="unknown-code-system")
HL7 = RUNNER["HL7"]
read, decode = RUNNER["read"], RUNNER["decode"]
require, digest = HL7["require"], HL7["digest"]
Q, QR = "Questionnaire", "QuestionnaireResponse"
SDF = "http://ehelse.no/fhir/StructureDefinition/"
PROFILES = {kind: SDF + "sdf-" + kind for kind in (Q, QR)}
LANGUAGES = ("nb", "nn", "en")
MIN = "Validation_VAL_Profile_Minimum"
LEAF = QR + ".item[0].item[0].item[0]"


def add(folder, records, name, raw, kind="fixture", errors=()):
    filename = name + ".json"
    require(filename not in records and 0 < len(raw) <= HL7["LIMIT"], "Invalid case")
    path = folder / filename
    if path.exists():
        require(read(path) == raw, "Conflicting validation inputs")
    else:
        path.write_bytes(raw)
    record = {"case": name, "kind": kind, "validatedBytesSha256": digest(raw)}
    if errors:
        record["expectedErrors"] = [{"id": code, "expression": path} for code, path in errors]
    records[filename] = record


def pair(q, qr, language):
    form, response = decode(q), decode(qr)
    require(form["resourceType"] == Q and form["status"] == "draft"
            and response["status"] == "in-progress"
            and form["language"] == language == response["language"]
            and all("profile" not in x.get("meta", {}) for x in (form, response)),
            "Expected a matching draft and response without profile assertions")
    url, version = form["url"], form["version"]
    require(url and version and "|" not in url and "|" not in version, "Invalid canonical")
    RUNNER["INSTANCE"]["check_link"](qr, False, url + "|" + version)
    return url


def controls(folder, base, questions, responses):
    """Apply controls directly to the validator, bypassing local checks on the fixtures."""
    def probe(records, name, obj, *errors):
        raw = json.dumps(obj, separators=(",", ":"), allow_nan=False).encode()
        add(folder, records, name, raw, "negative" if errors else "limit-probe", errors)

    def form(name):
        # The CLI also indexes validation inputs. Never shadow a linked Questionnaire.
        q = decode(read(folder / "nb-questionnaire.json"))
        q.pop("id")
        q["url"] += "-" + name
        return q

    for key in ("name", "title"):
        name = "missing-" + key
        q = form(name)
        del q[key]
        probe(base, name, q)
        probe(questions, name, q, (MIN, Q))
    q = form("duplicate-link")
    q["item"][0]["item"][0]["linkId"] = q["item"][0]["linkId"]
    probe(base, "duplicate-link", q, (HL7["BASE"] + Q + "#que-2", Q))
    for kind in ("url", "reference"):
        q = form(kind)
        q["item"].append({"linkId": "probe", "text": "Probe", "type": kind})
        probe(questions, kind + "-question", q)

    response = decode(read(folder / "nb-response.json"))
    url = response["questionnaire"].split("|")[0]
    probe(base, "wrong-version", dict(response, questionnaire=url + "|9.9.9"),
          ("Questionnaire_QR_Q_NotFound", QR))
    probe(responses, "unversioned", dict(response, questionnaire=url))
    probe(responses, "wrong-language", dict(response, language="nn"))
    probe(responses, "amended", dict(response, status="amended"))
    bad = deepcopy(response)
    leaf = bad["item"][0]["item"][0]["item"][0]
    require("valueBoolean" in leaf["answer"][0], "Expected a boolean control")
    leaf["answer"] = [{"valueString": "true"}]
    probe(base, "wrong-type", bad, ("Questionnaire_QR_Item_WrongType",
                                    LEAF + ".answer[0].value.ofType(string)"))
    bad = deepcopy(response)
    bad["item"][0]["item"][0]["item"][0]["text"] = "Probe"
    probe(responses, "wrong-text", bad, ("Questionnaire_QR_Item_Text", LEAF))
    ext = {"url": SDF + "sdf-discretion",
           "valueCoding": {"system": "http://ehelse.no/fhir/ValueSet/Discretion", "code": "probe"}}
    probe(responses, "duplicate-discretion", dict(response, extension=[ext, ext]),
          ("Validation_VAL_Profile_Maximum", QR))

    task = decode(read(folder / "blankett-nummer.json"))
    del task["intent"]
    probe(base, "missing-intent", task, (MIN, "Task"))


def stage(folder):
    questions, responses, urls, forms = {}, {}, set(), []
    for lang in LANGUAGES:
        q, qr = (read(DATA / lang / file) for file in ("questionnaire.json", "response.json"))
        url = pair(q, qr, lang)
        require(url not in urls, "Ambiguous form URL")
        urls.add(url)
        add(folder, questions, lang + "-questionnaire", q)
        add(folder, responses, lang + "-response", qr)
        forms.extend(["-ig", lang + "-questionnaire.json"])
    base = deepcopy(questions | responses)
    for key in ("attached", "blankett-nummer", "skjema-id"):
        raw = read(DATA / "tasks" / (key + ".json"))
        require(decode(raw)["resourceType"] == ("Bundle" if key == "attached" else "Task"),
                "Unexpected routing fixture")
        add(folder, base, key, raw)
    controls(folder, base, questions, responses)
    return forms, base, questions, responses


def definitions(folder, members):
    # The package helper verifies the archive and each selected R4 member against the lock.
    records = {}
    (folder / "defs").mkdir()
    require(len(members) == 11, "Expected two SDF profiles and nine extension definitions")
    for member, raw in sorted(members.items()):
        sd = decode(raw)
        kind = sd["type"]
        require(kind == "Extension" or sd["url"] == PROFILES[kind], "Unexpected SDF profile")
        # These are known defects in the published differentials. Never patch these bytes.
        indices = {Q: [10, 13, 17, 21, 26, 29], QR: [], "Extension": [1]}[kind]
        missing = [i for i, element in enumerate(sd["differential"]["element"])
                   if "slicing" in element and "rules" not in element["slicing"]]
        require(missing == indices, "Unexpected SDF slicing rules")
        errors = [(MIN, f"StructureDefinition.differential.element[{i}].slicing") for i in indices]
        add(folder, records, "defs/" + Path(member).stem, raw, "definition", errors)
    return records


def validate(folder, name, records, args, profile=None):
    output = name + "-results.json"
    subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                    "-Duser.language=en", "-Duser.country=US", "-Djavax.xml.accessExternalDTD=",
                    "-Djavax.xml.accessExternalSchema=", "-jar", HL7["JAR"], "-version", "4.0.1",
                    "-tx", "n/a", "-no-http-access", "-allow-example-urls", "true",
                    "-questionnaire", "required", *args, *(["-profile", profile] if profile else []),
                    "-output", output, *records], cwd=folder, check=True, timeout=180,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    RUNNER["collect"](decode(read(folder / output)), records)
    kinds = sorted({case["kind"] for case in records.values()})
    return {"check": name, "explicitProfile": profile,
            "totals": {kind: RUNNER["totals"](records, kind) for kind in kinds},
            "cases": list(records.values())}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=os.environ.get("POC_CACHE", ".cache/hl7"))
    cache = cli.parse_args().cache
    packages = runpy.run_path(str(HERE.parent / "packages.py"))
    lock, lock_digest = packages["load_lock"]()
    package = {key: lock["packages"][0][key] for key in ("name", "version", "sha256")}
    members = packages["read_sdf"](cache)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        forms, base, questions, responses = stage(folder)
        defs = definitions(folder, members)
        HL7["prepare"](cache, folder, False)
        local = ["-ig", "defs"]
        runs = [validate(folder, "base-r4", base, forms),
                validate(folder, "sdf-definitions", defs, local),
                validate(folder, "sdf-questionnaire", questions, local, PROFILES[Q]),
                validate(folder, "sdf-response", responses, local + forms, PROFILES[QR])]
    report = {**HL7["PIN"], "lockSha256": HL7["file_digest"](HL7["LOCK"]),
              "sdf": package, "sdfLockSha256": lock_digest,
              "fhir": "4.0.1", "http": False, "terminologyServer": False, "allowExampleUrls": True,
              "questionnaire": "required", "runs": runs}
    print(json.dumps(report, indent=2))
    return 0 if all(case["matchedExpectation"] for run in runs for case in run["cases"]) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, EOFError, ValueError, TypeError, LookupError, AttributeError, InvalidOperation,
            RecursionError, tarfile.TarError, subprocess.SubprocessError):
        sys.exit("HL7 validation failed. Check the trusted synthetic fixtures, toolchain and cache.")
