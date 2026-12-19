#!/usr/bin/env python3
"""Replay two fixed Helsenorge authoring and preview observations against base R4 offline."""
import argparse
from collections import Counter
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
CHECK = runpy.run_path(str(HERE / "check.py"))
HL7, DATA = CHECK["HL7"], CHECK["DATA"]
read, decode, require = CHECK["read"], CHECK["decode"], CHECK["require"]
Q, QR = CHECK["Q"], CHECK["QR"]
DOM = HL7["BASE"] + "DomainResource#dom-6"
SECURITY = Q + ".meta.security[0]"
# Only this private runner recognizes these two warnings. Check their targets below.
CHECK["RUNNER"]["WARNINGS"].update(UNKNOWN_CODESYSTEM="unknown-code-system",
                                   Terminology_TX_NoValid_13="security-label-binding")


def stage(folder, name):
    records = {}
    add = CHECK["add"]
    authoring = DATA / "authoring"
    if name == "original":
        add(folder, records, "form", read(DATA / "nb/questionnaire.json"))
    else:
        bundle = read(authoring / "regional-output.json")
        search = decode(bundle)
        require(name == "reexported" and search["resourceType"] == "Bundle"
                and search["type"] == "searchset" and len(search["entry"]) == 3,
                "Expected the synthetic Structor searchset")
        form = search["entry"][0]["resource"]
        raw = json.dumps(form, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
        add(folder, records, "form", raw)
        records["form.json"]["containerSha256"] = CHECK["digest"](bundle)

    # Deliberately bypass the versioned pair gate. Never repair the renderer's output.
    qr = read(authoring / "fresh-response.json")
    form = decode(read(folder / "form.json"))
    response = decode(qr)
    require(form["resourceType"] == Q and form["status"] == "draft" and form["version"]
            and form["language"] == ("nb" if name == "original" else "nb-NO")
            and response["resourceType"] == QR and response["status"] == "in-progress"
            and response["questionnaire"] == form["url"] and "|" not in form["url"]
            and "language" not in response and all("profile" not in x.get("meta", {})
                                                  for x in (form, response)),
            "Expected the unversioned, language-free preview response and local draft")
    add(folder, records, "fresh", qr)
    leaf = response["item"][0]["item"][0]["item"][0]
    require(len(leaf["answer"]) == 1 and leaf["answer"][0]["valueBoolean"] is False,
            "Expected the observed untouched Boolean")
    leaf["answer"] = [{"valueString": "test"}]
    add(folder, records, "wrong-type", json.dumps(response, allow_nan=False).encode(), "negative",
        [("Questionnaire_QR_Item_WrongType", CHECK["LEAF"] + ".answer[0].value.ofType(string)")])
    for file, case in records.items():
        case["expectedWarnings"] = {DOM: Q if file == "form.json" else QR}
    if name == "reexported":
        records["form.json"]["expectedWarnings"].update(
            UNKNOWN_CODESYSTEM=SECURITY + ".system", Terminology_TX_NoValid_13=SECURITY)
    return records


def check_warnings(outcome, expected):
    found = Counter()
    for issue in outcome["issue"]:
        if issue["severity"] == "error":
            continue  # The shared collector already checks exact error IDs, paths and counts.
        require(issue["severity"] == "warning" and len(issue["expression"]) == 1,
                "Unexpected authoring diagnostic")
        code = HL7["extension"](issue, "operationoutcome-message-id", "valueCode")
        found[code, issue["expression"][0]] += 1
    require(found == Counter(expected.items()), "Unexpected authoring warnings or locations")


def run(cache, name):
    # Both forms have the same URL and version. Isolate them to prevent shadowing.
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        records = stage(folder, name)
        HL7["prepare"](cache, folder, False)
        result = CHECK["validate"](folder, name, records, ["-ig", "form.json"])
        require(all(case["matchedExpectation"] for case in result["cases"]),
                "Unexpected authoring validation outcome")
        for entry in decode(read(folder / (name + "-results.json")))["entry"]:
            outcome = entry["resource"]
            file = HL7["extension"](outcome, "operationoutcome-file", "valueString")
            check_warnings(outcome, records[file]["expectedWarnings"])
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=os.environ.get("POC_CACHE", ".cache/hl7"))
    cache = parser.parse_args().cache
    runs = [run(cache, name) for name in ("original", "reexported")]
    print(json.dumps({**HL7["PIN"], "lockSha256": HL7["file_digest"](HL7["LOCK"]),
                      "fhir": "4.0.1", "http": False, "terminologyServer": False,
                      "allowExampleUrls": True, "questionnaire": "required", "runs": runs}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, ValueError, TypeError, LookupError, AttributeError, InvalidOperation,
            RecursionError, tarfile.TarError, subprocess.SubprocessError):
        sys.exit("HL7 authoring replay failed. Check the synthetic fixtures, toolchain and cache.")
