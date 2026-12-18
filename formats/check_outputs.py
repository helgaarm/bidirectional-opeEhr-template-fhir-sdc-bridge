#!/usr/bin/env python3
"""Replay the synthetic release matrix, then compare pinned offline HL7 observations."""
import argparse
from pathlib import Path
import os
import json
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "formats"
OUT = ROOT / "examples/formats"
BRIDGE = runpy.run_path(str(ROOT / "scripts/formats.py"))
SYNTHETIC = BRIDGE["OPT"]["FIXTURES"]["synthetic"]
MATRIX = (
    ("finite", "opt14", "03-finite", "4.0.1", ""),
    ("units", "opt14", "04-units", "4.0.1", ""),
    ("optional", "opt14", "05-optional", "4.0.1", ""),
    ("coded", "opt14", "06-codes", "4.0.1", ""),
    ("legacy", "adl14", "adl/inspection.adl", "4.0.1", ""),
    ("translated", "adl2", "adl/inspection.adls", "4.0.1", "en"),
    ("medicines-opt", "opt14", "examples/reverse/generated-complex.json", "4.0.1", ""),
    ("medicines-adl", "adl2", "validation/archetype/complex.adls", "4.0.1", ""),
    ("bound", "oet", "oet/inspection.oet", "4.3.0", ""),
    ("bokmal", "adl2", "adl/inspection.adls", "4.3.0", "nb"),
    ("operational", "opt2", "adl/inspection.opt", "5.0.0", ""),
    ("nynorsk", "adl2", "adl/inspection.adls", "5.0.0", "nn"),
    ("coded-r5", "opt14", "06-codes", "5.0.0", ""),
)
DATE = "2026-12-18"
INTAKES = (
    ("4.0.1", "r4", ROOT / "examples/reverse/inputs/medication-intake.json", ROOT / "examples/reverse/generated-intake.json"),
    ("4.3.0", "r4b", OUT / "fhir/intake-r4b.json", OUT / "fhir/generated-intake-r4b.json"),
    ("5.0.0", "r5", OUT / "fhir/intake-r5.json", OUT / "fhir/generated-intake-r5.json"),
)


def check(path, data, write):
    if write:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    if path.read_bytes() != data:
        raise SystemExit(f"Unexpected fixture change in {path.name}")


def require(value, name):
    if not value:
        raise SystemExit("Unexpected result for " + name)


def items(form):
    for item in form.get("item", []):
        yield item
        yield from items(item)


def clinical(case, doc):
    model = doc["canonical"]
    rows = model["clinical"]["nodes"]
    form = list(items(doc["questionnaire"]))
    require(doc["report"]["status"] == "review" and len(form) == len(model["form"]["items"]), case)
    require(len(rows) == len(doc["manifest"]["nodes"]) and len(form) == len(model["bindings"]), case)
    require({i["linkId"] for i in form} == {i["linkId"] for i in model["form"]["items"]}, case)
    require(all(b["approval"]["status"] == "draft" for b in model["bindings"]), case)
    require(all(BRIDGE["digest"](e["utf8"].encode()) == e["sha256"] for e in doc["evidence"]), case)
    if case == "finite":
        event = next(r for r in rows if r["rmClass"] == "EVENT")
        require(event["occurrences"] == {"min": 2, "max": 4} and event["existence"]["max"] == 1
                and event["cardinality"]["max"] is None, case)
        require(form[2]["required"] and form[2]["repeats"] and [e["valueInteger"] for e in form[2]["extension"]] == [2, 4], case)
    if case == "units":
        units = rows[-1]["quantity"]["units"]
        require({u["symbol"] for u in units} == {"m", "cm"} and units[0]["range"]["min"]["inclusive"] is False
                and units[1]["range"]["max"]["inclusive"] is False and units[0]["precision"]["min"] == 2, case)
        require("extension" not in form[-1] and form[-1]["type"] == "quantity"
                and any(l["code"] == "UNITS_RANGE_AND_PRECISION_NOT_ENFORCED" for l in doc["report"]["losses"]), case)
    if case == "optional":
        require(form[-1]["required"] is False, case)
    if case.startswith("coded"):
        r5 = case == "coded-r5"
        require(form[-1]["type"] == ("coding" if r5 else "choice") and
                form[-1].get("answerConstraint") == ("optionsOnly" if r5 else None), case)
        options = [o["valueCoding"] for o in form[-1]["answerOption"]]
        require([o["code"] for o in options] == ["at0005", "at0006"] and all("system" not in o for o in options), case)
    if case == "legacy":
        require(form[1]["required"] is False and form[2]["required"] is True, case)
    if case == "bound":
        require(len(doc["evidence"]) == 2 and form[1]["required"] is True and
                any(r["code"] == "OET_ENTRY_TITLE_FROM_DEPENDENCY" for r in doc["report"]["losses"]), case)
    if case == "operational":
        require(any(r["code"] == "OPT2_EMPTY_MAP_AMBIGUITY" for r in doc["report"]["losses"]), case)
    if case.startswith("medicines-"):
        # Both M3 projections model the same entry. A bare dose quantity must
        # never become an answer just because a different syntax was chosen.
        code = "OPT_UNCONSTRAINED_QUANTITY" if case == "medicines-opt" else "QUANTITY_WITHOUT_EXPLICIT_UNITS"
        require({code, "COUNT_DOMAIN_NARROWER"} <= {loss["code"] for loss in doc["report"]["losses"]
                                                        if loss["required"]}, case)
        require([n["disposition"] for n in doc["manifest"]["nodes"]
                 if n["rmClass"] == "DV_QUANTITY"] == ["metadata-only"], case)
        require([(q["type"], q["required"]) for q in form if q["type"] != "group"]
                == [("text", True), ("integer", False)], case)
    if case in ("translated", "bokmal", "nynorsk"):
        language = doc["questionnaire"]["language"]
        require(not form[2]["required"] and form[2]["repeats"] and "extension" not in form[2]
                and any(l["code"] == "OPTIONAL_FINITE_MAXIMUM_METADATA_ONLY" for l in doc["report"]["losses"])
                and any(r["rmClass"] == "ELEMENT" and r["occurrences"] == {"min": 0, "max": 2}
                        for r in rows), case)
        for item in form:
            require({e["extension"][0]["valueCode"] for e in item["_text"]["extension"]} ==
                    {"en", "nb", "nn"} - {language}, case)
        require(form[1]["text"] == {"en":"Seal intact", "nb":"Forseglingen er intakt",
                                    "nn":"Forseglinga er intakt"}[language], case)
        return [i["linkId"] for i in form]


def readback(runtime, write):
    """Run on OPT bytes alone. Use the reverse manifest only for subsequent alignment."""
    comparisons = []
    for version, tag, source, saved in INTAKES:
        example = json.loads(saved.read_bytes())
        xml = example["opt"]["xml"].encode()
        returned = runtime.convert("opt14", xml, version, "extended", DATE)
        form = returned["questionnaire"]
        payload = BRIDGE["compact"](form)
        check(OUT / "generated" / ("returned-" + tag + ".json"), payload, write)
        before = {row["linkId"]: row for row in items(json.loads(source.read_bytes()))}
        after = {row["linkId"]: row for row in items(form)}
        aligned, changes = set(), []
        for row in example["manifest"]["items"]:
            original = before[row["linkId"]]
            target, = (n["linkId"] for n in returned["manifest"]["nodes"]
                       if n.get("path") == row["path"] and "linkId" in n)
            require(target not in aligned, "readback path collision")
            aligned.add(target)
            for key in ("required", "repeats", "type", "code", "text"):
                default = False if key in ("required", "repeats") else None
                if original.get(key, default) != after[target].get(key, default):
                    changes.append({"linkId": row["linkId"], "property": key,
                                    "before": original.get(key), "after": after[target].get(key)})
        expected = [("current-use", "code"), ("medication-name", "type")] if tag == "r4" else [("interpreter", "code")]
        require([(d["linkId"], d["property"]) for d in changes] == expected, "readback item differences")
        wrappers = [r for k, r in after.items() if k not in aligned]
        require(len(aligned) == len(before) and [r["type"] for r in wrappers] == ["group", "group"], tag)
        require(not aligned.intersection(before), "source identity accidentally restored")
        comparisons.append({"fhir": version, "sourceSha256": BRIDGE["digest"](source.read_bytes()),
                            "optSha256": BRIDGE["digest"](xml), "returnedSha256": BRIDGE["digest"](payload),
                            "alignedItems": len(aligned), "newGroups": len(wrappers), "newLinkIds": len(after),
                            "compared": ["required", "repeats", "type", "code", "text"], "differences": changes,
                            "behaviour": "not-assessed", "clinicalEquivalence": "not-established"})
        print(f"OPT readback {version}: {len(aligned)} items, {len(changes)} property changes", flush=True)
    check(HERE / "validation/evidence/readback.json", (json.dumps(comparisons, indent=2) + "\n").encode(), write)


def generate(runtime, write):
    readback(runtime, write)
    ids, rows = [], []
    for case, kind, file, version, lang in MATRIX:
        if case == "medicines-opt":
            source = json.loads((ROOT / file).read_bytes())["opt"]["xml"].encode()
        elif case == "medicines-adl":
            source = (ROOT / file).read_bytes()
        else:
            source = SYNTHETIC(file) if kind == "opt14" else (HERE / file).read_bytes()
        dep = (HERE / "adl/inspection.adl").read_bytes() if kind == "oet" else None
        doc = runtime.convert(kind, source, version, "extended", DATE, lang, dep)
        links = clinical(case, doc)
        if links:
            ids.append(links)
        report = doc["report"]
        payload = BRIDGE["compact"](doc["questionnaire"])
        require(report["target"]["sha256"] == BRIDGE["digest"](payload), case)
        check(OUT / "generated" / (case + ".json"), payload, write)
        if case == "bound":
            check(OUT / "inspection-result.json", BRIDGE["compact"](doc), write)
            check(OUT / "inspection-review.md", BRIDGE["explain"](doc), write)
        rows.append({"case": case, "reader": kind, "sourceSha256": report["source"]["sha256"],
                     "dependencySha256": BRIDGE["digest"](dep) if dep else None, "version": version,
                     "targetSha256": report["target"]["sha256"], "structural": report["coverage"]["structural"],
                     "semantic": "not-assessed", "status": report["status"]})
        print(f"{case} {kind} → {version} checked", flush=True)
    require(len(ids) == 3 and ids[0] == ids[1] == ids[2], "translated IDs")
    check(HERE / "validation/evidence/projections.json", (json.dumps(rows, indent=2) + "\n").encode(), write)


def verify_hl7(write):
    for release, name in zip(BRIDGE["TARGETS"], ("r4", "r4b", "r5"), strict=True):
        files = [OUT / "generated" / (case + ".json") for case, _, _, target, _ in MATRIX if target == release]
        files.append(OUT / "generated" / ("returned-" + name + ".json"))
        result = subprocess.run([sys.executable, HERE / "validation/validate.py", "--fhir", release, *files],
                                cwd=ROOT, capture_output=True, timeout=260)
        if result.returncode:
            raise SystemExit(f"Independent {release} validation failed. Inspect this release with formats/validation/validate.py")
        cases = json.loads(result.stdout)["cases"]
        require(all(row["matchedExpectation"] for row in cases), release)
        require([row["validatedBytesSha256"] for row in cases if "inputSha256" in row]
                == [BRIDGE["digest"](p.read_bytes()) for p in files], release)
        check(HERE / f"validation/evidence/projected-{name}.json", result.stdout, write)
        print(f"HL7 {release} checked {len(files)} projected forms and release controls", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh after reviewing changes")
    parser.add_argument("--hl7", action="store_true", help="Check saved forms with HL7 instead of regenerating")
    args = parser.parse_args()
    if args.hl7:
        verify_hl7(args.write)
    else:
        with TemporaryDirectory() as directory:
            generate(BRIDGE["Runtime"](directory,
                     Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache")),
                     Path(os.environ.get("BRIDGE_M2", ROOT / ".cache/m2"))), args.write)
