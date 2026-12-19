"""Recheck the exact scoped drafts with a verified English code and two UCUM 2.2 mass units."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_narrative as offline
import validate_scoped as scoped
from validate import decode, read
from verify import DATE, compact, digest, launcher, record, require
from verify_scoped import canonical, checked, companion

EVIDENCE = HERE / "scoped-terms.json"
SYSTEM = "http://unitsofmeasure.org"
ESSENCE = "dfccea1b5dc284245ebae97edd1dc03c45864da4e87df55bc9851797b4fd0b61"
MASS = scoped.MASS


def units(folder, model, form):
    # prepare() checked the validator binary containing the UCUM engine and two different XML editions.
    result = subprocess.run(["java", "-Xmx256m", "-Djavax.xml.accessExternalDTD=", "-Djavax.xml.accessExternalSchema=",
                             "-cp", scoped.HL7["JAR"], HERE / "UcumProbe.java"], cwd=folder, timeout=45,
                            capture_output=True, check=True)
    rows = result.stdout.decode().splitlines()
    require(rows == ["2.2 " + ESSENCE, "g mass g g", "kg mass g kg", "Kg invalid", "s other s s", "mg mass g mg"])
    source, = [n for n in model["clinical"] if n["id"] == "mass"]
    extensions = decode(form)["item"][0]["item"][0]["extension"]
    concepts = []
    for unit, extension, row in zip(source["units"], extensions, rows[1:3], strict=True):
        code, _, _, display = row.split()
        require(unit["system"] == SYSTEM and unit["version"] == "2.2" and unit["code"] == code
                and unit["symbol"] == display and extension["valueCoding"] == {
                    "system": SYSTEM, "version": "2.2", "code": code, "display": display})
        concepts.append({"code": code, "display": display})
    fragment = compact({"resourceType": "CodeSystem", "id": "review-ucum-pair", "status": "draft",
                        "experimental": True, "url": SYSTEM, "version": "2.2", "caseSensitive": True,
                        "content": "fragment", "concept": concepts})
    (folder / "terms/units.json").write_bytes(fragment)
    return {"system": SYSTEM, "version": "2.2", "resource": "/ucum-essence.xml", "sha256": ESSENCE,
            "fragmentSha256": digest(fragment), "validatedMass": concepts, "canonicalUnit": "g",
            "controls": {"Kg": "invalid", "s": "other-dimension", "mg": "mass-outside-model"}}


def alterations(raw):
    for symbol in ("Kg", "s", "mg"):
        form = decode(raw)
        coding = form["item"][0]["item"][0]["extension"][1]["valueCoding"]
        coding.update(code=symbol, display=symbol)
        yield "unit-" + symbol, compact(form)
    form = decode(raw)
    form["item"][0]["item"][0]["extension"][0]["valueCoding"]["version"] = "other"
    yield "unit-version", compact(form)


def check_imports(folder, model, cases):
    run = launcher()
    results = {}
    for name, raw in cases.items():
        # Recreate the manifest with the altered native pin but the original neutral limits and declarations.
        links = canonical(companion("sdc", raw, model, "projection"))
        path = folder / "mapping.json"
        path.write_bytes(links)
        reason = None if name == MASS else "MANIFEST_CONFLICT" if name == "unit-version" else "UNIT_KEY_MISMATCH"
        result = checked(run("scoped", "import", "sdc", "extended", DATE, folder / (name + ".json"),
                             path, digest(links), status=3 if reason else 0), reason)
        if reason:
            direct = scoped.rejection(lambda: scoped.verify_form(model, decode(raw)), "form-extension")
        else:
            require(canonical(result["model"]) == canonical(model))
            direct = "matched"
        results[name] = {"inputSha256": digest(raw), "direct": direct, "import": reason or "matched"}
    return results


def expectations(names, profile):
    expected = {name: [] for name in names}
    if not profile:
        expected["independent"] = [("warning", scoped.SD + "DomainResource#dom-6", "Questionnaire")]
    base = "Questionnaire.item[0].item[0].extension"
    expected["unit-version"].append(("warning", "Error_validating_code_running_without_terminology_services",
                                     base + "[0].value.ofType(Coding)"))
    for symbol in ("Kg", "s", "mg"):
        expected["unit-" + symbol].append(("warning", "UNKNOWN_CODE_IN_FRAGMENT", base + "[1].value.ofType(Coding).code"))
    if profile:
        for name in names:
            if name == MASS or name.startswith("unit-"):
                expected[name].extend(i for i in scoped.expected(MASS, True) if i[0] == "information")
    return expected


def evaluate(directory, folder):
    models, forms, _ = scoped.inputs(directory)
    for name, model in models.items():
        scoped.verify_form(model, decode(forms[name]))
    previous = decode(read(scoped.EVIDENCE))["hl7"]
    require(previous["questionnaireSha256"] == {k: digest(v) for k, v in forms.items()})
    tools = offline.prepare(folder)
    (folder / "only-en.json").rename(folder / "terms/english.json")
    ucum = units(folder, models[MASS], forms[MASS])
    altered = dict(alterations(forms[MASS]))
    for name, raw in (forms | altered).items():
        (folder / (name + ".json")).write_bytes(raw)
    checks = check_imports(folder, models[MASS], {MASS: forms[MASS], **altered})
    evidence = {"scope": "synthetic-scoped-terminology", "clinicalApproval": False, "semanticEquivalence": "not-assessed",
                "baselineSha256": digest(read(scoped.EVIDENCE)), "validator": tools["validator"],
                "lockSha256": tools["lockSha256"], "http": False, "terminologyServer": False,
                "fhir": tools["fhir"], "profile": tools["profile"], "forms": previous["questionnaireSha256"],
                "englishFragmentSha256": tools["singleCodeFragmentSha256"]["en"], "ucum": ucum, "readback": checks}
    for key, profile in (("baseR4", False), ("sdcQuestionnaire", True)):
        names = [n for n in forms if not profile or n != "independent"] + list(altered)
        outcomes = scoped.hl7_outcomes(folder, names, profile)
        evidence[key] = offline.collect(outcomes, expectations(names, profile))
    return evidence


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("directory", type=Path, help="Eight pinned files from verify_scoped.py --stage")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = cli.parse_args()
    os.umask(0o077)
    try:
        with TemporaryDirectory() as work:
            record(EVIDENCE, evaluate(args.directory, Path(work)), args.report)
        if args.check:
            print("Scoped R4 and SDC terminology checks reproduced. Independent source narrative warning retained.")
    except (OSError, TypeError, ValueError, LookupError, AttributeError, etree.LxmlError, BadZipFile, subprocess.SubprocessError):
        sys.exit("Scoped terminology checks failed. Check the staged examples, pins and local validation tools.")
