"""Replay the four repository fixtures offline and compare the actual exported files."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import readback
import validate

DATE = "2026-12-18"
CASES = ("clinical-only", "symptom-history", "episode-review", "paired-measurements")


def require(condition):
    if not condition:
        raise ValueError("unexpected-result")


def digest(data):
    return sha256(data).hexdigest()


def compact(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()


def launcher():
    jars = subprocess.check_output([sys.executable, "-IB", "scripts/core.py", "classpath"],
                                   cwd=ROOT, timeout=45, text=True).strip()
    cp = os.pathsep.join((str(ROOT / ".cache/core/classes"), jars))

    def run(*args, status=0):
        process = subprocess.run(["java", "-Xmx256m", "-cp", cp, "org.openehr.bridge.Main", *args],
                                 cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        require(process.returncode == status and not process.stderr)
        return process.stdout
    return run


def controls(model, q, opt, paths):
    """Independent comparison must detect well-formed changes even without a result hash."""
    passed = []
    form = json.loads(q)
    group = next(item for item in form["item"] if item["type"] == "group")
    if model["rules"]:
        question = next(item for item in group["item"] if "enableWhen" in item)
        condition = question["enableWhen"][0]
        condition["answerBoolean"] = not condition["answerBoolean"]
        probe = "flipped-condition"
    else:
        group["item"][0]["required"] = not group["item"][0]["required"]
        probe = "flipped-required"
    shifted = dict(paths)
    a, b = list(paths)[:2]
    shifted[a], shifted[b] = shifted[b], shifted[a]
    reordered = json.loads(q)
    items = reordered["item"]
    (items[0]["item"] if len(items) == 1 else items).reverse()
    probes = [(probe, compact(form), opt, paths), ("swapped-paths", q, opt, shifted),
              ("wrong-order", compact(reordered), opt, paths)]
    for code, old, new in (
        ("false-approval", b"<purpose>", b"<purpose>Approved. "),
        ("wrong-author", b"openEHR bridge", b"Unknown author"),
        ("injected-binding", b"</definition>", b"<term_bindings/></definition>"),
        ("injected-default", b"<rm_type_name>ITEM_TREE", b"<assumed_value/><rm_type_name>ITEM_TREE"),
        ("changed-value-type", b"DV_BOOLEAN", b"DV_TEXT"),
        ("draft-status", b">draft<", b">active<"),
        ("doctype", b"<template ", b"<!DOCTYPE template><template "),
    ):
        require(old in opt)
        probes.append((code, q, opt.replace(old, new, 1), paths))
    for code, altered_form, altered_opt, altered_paths in probes:
        try:
            readback.compare(model, altered_form, altered_opt, altered_paths)
        except ValueError:
            passed.append(code)
        else:
            raise ValueError("missed-negative-control")
    return passed


def replay(run, folder, name):
    source = ROOT / "examples/authoring" / f"{name}.json"
    model = json.loads(source.read_bytes())
    result = folder / f"{name}.result.json"
    withheld = name == "paired-measurements"
    layout = "clinical-order" if name == "clinical-only" else "authored"
    result.write_bytes(run("author", source, "extended", DATE, layout, status=3 if withheld else 0))
    require(json.loads(run("verify-authoring", source, result))["replayVerified"] is True)
    (folder / f"{name}.md").write_bytes(run("explain-authoring", source, result))
    data = json.loads(result.read_bytes())
    report = data["report"]
    require(report["clinicalApproval"] is False and report["semanticEquivalence"] == "not-assessed"
            and report["sourceSha256"] == digest(source.read_bytes()) and report["modelId"] == model["id"])
    record = {"id": name, "sourceSha256": report["sourceSha256"], "clinicalSha256": report["clinicalSha256"],
              "resultSha256": digest(result.read_bytes()), "status": report["status"], "coverage": report["coverage"],
              "issues": [issue["code"] for issue in report["issues"]]}
    if withheld:
        require(set(data) == {"schemaVersion", "report"} and report["status"] == "blocked")
        require([i["code"] for i in report["issues"] if i["blocking"]]
                == ["FINITE_MULTIPLICITY", "UNSUPPORTED_UNIT_CONSTRAINTS"])
        return record, []
    if layout == "clinical-order":
        require(not (model["presentation"] or model["bindings"] or model["rules"]))
        proposal = {"presentation": [], "bindings": [], "rules": []}
        for node in model["clinical"]:
            item = {k: node[k] for k in ("id", "parentId", "label") if k in node}
            item["kind"] = "question" if node["kind"] == "field" else "group"
            proposal["presentation"].append(item)
            proposal["bindings"].append({"clinicalId": node["id"], "presentationId": node["id"]})
        require(data["proposedView"] == proposal and "PROPOSED_LAYOUT" in record["issues"])
        model.update(proposal)
    manifest = data["manifest"]
    require(report["status"] == "review" and report["coverage"]["verifiedClinicalBindings"] == 0)
    paths = []
    for key, suffix in (("questionnaire", "fhir.json"), ("opt", "opt")):
        path = folder / f"{name}.{suffix}"
        raw = run("export-authoring", source, result, key)
        path.write_bytes(raw)
        record[key + "Sha256"] = digest(raw)
        require(manifest[key + "Sha256"] == digest(raw))
        paths.append(path)
    q, opt = (path.read_bytes() for path in paths)
    require(json.loads(q) == data["questionnaire"] and opt.decode() == data["opt"])
    require(manifest["bindings"] == [{**link, "linkId": link["presentationId"],
                                      "path": manifest["paths"][link["clinicalId"]],
                                      "classification": "conditional", "review": "unresolved"}
                                     for link in model["bindings"]])
    record["readback"] = readback.compare(model, q, opt, manifest["paths"])
    record["controlsRejected"] = controls(model, q, opt, manifest["paths"])
    return record, paths


def revisions(run, folder):
    """Exercise same-ID definition comparison across clinical, presentation and behaviour edits."""
    source = ROOT / "examples/authoring/symptom-history.json"
    model = json.loads(source.read_bytes())
    result = json.loads((folder / "symptom-history.result.json").read_bytes())
    cases = {}
    for area, index, key, value, dimension, q_equal, opt_equal in (
        ("clinical", 1, "subject", "patient", "context", True, False),
        ("presentation", 2, "label", "Ny tekst \U0001f642", "presentation", False, True),
        ("rules", 0, "expected", False, "behaviour", False, True),
        ("clinical", 2, "label", "Blåbær \U0001f642", "clinical-definition", True, False),
    ):
        changed = deepcopy(model)
        changed[area][index][key] = value
        candidate = folder / "changed.json"
        candidate.write_bytes(compact(changed))
        delta = json.loads(run("author-diff", source, candidate))
        require([c["dimension"] for c in delta["changes"]] == [dimension])
        updated = json.loads(run("author", candidate, "extended", DATE))
        require((result["questionnaire"] == updated["questionnaire"]) == q_equal
                and (result["opt"] == updated["opt"]) == opt_equal)
        readback.compare(changed, compact(updated["questionnaire"]), updated["opt"].encode(),
                         updated["manifest"]["paths"])
        cases[dimension] = {"sameQuestionnaire": q_equal, "sameOpt": opt_equal}
        candidate.unlink()
    return cases


def record(path, data, report):
    output = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()
    if report:
        sys.stdout.buffer.write(output)
    else:
        require(path.read_bytes() == output)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--standards", action="store_true", help="Also run the pinned HL7 and OPT validators")
    parser.add_argument("--report", action="store_true", help="Print proposed evidence for review without updating pins")
    args = parser.parse_args()
    os.umask(0o077)
    run = launcher()
    with TemporaryDirectory() as tmp:
        cases, paths = [], []
        for name in CASES:
            case, pair = replay(run, Path(tmp), name)
            cases.append(case)
            paths.extend(pair)
        evidence = {"date": DATE, "clinicalApproval": False, "semanticEquivalence": "not-assessed",
                    "cases": cases, "singleEdits": revisions(run, Path(tmp))}
        if args.standards:
            record(HERE / "evidence.json", evidence, False)
            checked = validate.validate(paths)
            require(checked["passed"])
            record(HERE / "standards.json", checked, args.report)
        else:
            record(HERE / "evidence.json", evidence, args.report)
    if not args.report:
        print("Three draft pairs reproduced, one withheld. Clinical use remains blocked.")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, TypeError, ValueError, IndexError, subprocess.SubprocessError, StopIteration):
        sys.exit("Authoring evidence differs or local tools are unavailable. Check the locked inputs and caches.")
