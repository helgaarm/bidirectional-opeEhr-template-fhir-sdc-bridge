#!/usr/bin/env python3
"""Compare actual returned definitions for the three synthetic M3 model conversions."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
REVERSE = ROOT / "examples/reverse"
DATE = "2026-12-18"
GOLDEN = ROOT / "docs/research/evidence/model-roundtrips.json"
DIMENSIONS = {
    "identity": {"linkId", "id", "nodeId", "aqlPath", "url", "templateId", "identifier"},
    "version": {"version", "status", "experimental"},
    "structure": {"type", "rmType", "parent", "order", "membership"},
    "constraints": {"required", "repeats", "min", "max", "maxLength", "answerOption", "answerValueSet", "inputs"},
    "terminology": {"code", "termBindings", "definition"},
    "behaviour": {"initial", "enableWhen", "enableBehavior", "extension", "readOnly", "dependsOn"},
    "presentation": {"text", "title", "prefix", "name", "localizedName", "localizedNames", "localizedDescriptions"},
    "context": {"inContext", "subjectType", "language", "defaultLanguage", "languages"},
}


def compact(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def digest(data):
    return sha256(data).hexdigest()


def require(ok, reason):
    if not ok:
        raise SystemExit(reason)


def nodes(document, form):
    """Flatten actual trees for comparison, keeping parent identity and sibling position."""
    result = {}
    branch = "item" if form else "children"
    key = "linkId" if form else "aqlPath"

    def visit(row, parent, order, pointer):
        identity = row[key]
        require(identity not in result, "Ambiguous returned node")
        result[identity] = (row, parent, order, pointer)
        for index, child in enumerate(row.get(branch, [])):
            visit(child, identity, index, f"{pointer}/{branch}/{index}")

    if form:
        for index, row in enumerate(document["item"]):
            visit(row, None, index, f"/item/{index}")
    else:
        visit(document["tree"], None, 0, "/tree")
    return result


def compare(source, target, links, form):
    """Join by manifest identities only. No canonical fields or preserved payloads supply content."""
    left, right = nodes(source, form), nodes(target, form)
    require(set(links).issubset(left) and set(links.values()).issubset(right)
            and len(set(links.values())) == len(links), "Invalid alignment")
    changes = []
    returned = set(links.values())

    def changed(a, b, field, before=None, after=None):
        dimension = next((d for d, members in DIMENSIONS.items() if field in members), "other")
        row = {"source": a, "returned": b, "dimension": dimension, "field": field}
        # Values are only shown for finite control flags, types, positions and bounds.
        if field in {"type", "rmType", "min", "max", "required", "repeats", "order", "maxLength"}:
            row.update(before=before, after=after)
        changes.append(row)

    def fields(a, b, before, after):
        for key in sorted((before.keys() | after.keys()) - {"item", "children", "tree"}):
            # R4 specifies false for absent required, repeats and readOnly on applicable items.
            default = False if form and key in {"required", "repeats", "readOnly"} else None
            # A missing item has no flags. Only a present item can inherit a default.
            old = before.get(key, default) if a is not None else None
            new = after.get(key, default) if b is not None else None
            if old != new:
                changed(a, b, key, old, new)

    fields("", "", source, target)
    for identity, (row, parent, order, location) in left.items():
        if identity not in links:
            changed(location, None, "membership")
            fields(location, None, row, {})
            continue
        actual, returned_parent, returned_order, other = right[links[identity]]
        if (parent is not None and parent not in links) or links.get(parent) != returned_parent:
            changed(location, other, "parent")
        if order != returned_order:
            changed(location, other, "order", order, returned_order)
        fields(location, other, row, actual)
    for identity, (row, _, _, location) in right.items():
        if identity not in returned:
            changed(None, location, "membership")
            fields(None, location, {}, row)
    counts = Counter(c["dimension"] for c in changes)
    return {
        "sourceNodes": len(left), "aligned": len(links), "dropped": len(left)-len(links),
        "added": len(right)-len(links), "returnedNodes": len(right),
        "semanticEquivalence": "unproven", "behaviouralEquivalence": "not-tested",
        "sourceReconstruction": "not-used", "differencesByDimension": dict(sorted(counts.items())),
        "differences": changes,
    }


def align(forward, reverse, form, web_template):
    """Forward WT pointer → linkId and reverse linkId → target path, never label or array index."""
    wt = {row[3]: path for path, row in nodes(web_template, False).items()}
    wt_to_q = {wt[row["pointer"]]: row["linkId"] for row in forward["manifest"]["nodes"]
               if row["disposition"] == "projected"}
    q_to_wt = {row["linkId"]: row["path"] for row in reverse["manifest"]["items"]
               if row["disposition"] == "projected"}
    first, second = (q_to_wt, wt_to_q) if form else (wt_to_q, q_to_wt)
    return {key: second[value] for key, value in first.items() if value in second}


def regression(case, observed):
    # These are expected differences, not exceptions accepting the model as clinically equivalent.
    rows = observed["differences"]
    fields = {row["field"] for row in rows}
    require(not observed["byteEqual"] and observed["sourceReconstruction"] == "not-used",
            "Round trip restored or copied the original")
    if case == "intake":
        require((observed["aligned"], observed["added"]) == (6, 2)
                and {"code", "linkId", "version", "required", "type", "parent"}.issubset(fields)
                and any(d.get("before") == "string" and d.get("after") == "text" for d in rows),
                "Expected changes in the independent form were missed")
    elif case == "complex":
        require((observed["aligned"], observed["dropped"]) == (4, 8)
                and {"enableWhen", "extension", "answerOption", "maxLength", "code"}.issubset(fields)
                and any(d["field"] == "membership" and d["source"] == "/item/1/item/1" for d in rows),
                "Expected conditional, quantity or terminology differences were missed")
    else:
        require(observed["aligned"] == 4 and {"templateId", "nodeId", "aqlPath", "rmType", "min"}.issubset(fields),
                "Missing clinical identity and count changes")


def run(args, work):
    core = [sys.executable, "scripts/core.py", "--m2", args.m2]
    subprocess.run([*core, "build"], cwd=ROOT, timeout=100, check=True)
    deps = subprocess.check_output([*core, "classpath"], cwd=ROOT, text=True, timeout=30).strip()
    jvm = ["java", "-Xmx256m", "-cp", ".cache/core/classes" + os.pathsep + deps, "org.openehr.bridge.Main"]

    def convert(direction, path):
        out = subprocess.check_output([*jvm, direction, path, "extended", DATE], cwd=ROOT, timeout=90)
        result = json.loads(out)
        require(result["report"]["status"] == "review", "No draft available")
        return result

    original_wt = ROOT / "examples/poc/template.json"
    first = convert("convert", original_wt)
    generated = work / "forward.json"
    generated.write_bytes(compact(first["questionnaire"]))
    cases = {"intake": REVERSE / "inputs/medication-intake.json",
             "complex": REVERSE / "inputs/intake-constraints.json", "forward": generated}
    reverse = {}
    envelopes = []
    for name, path in cases.items():
        reverse[name] = convert("reverse", path)
        envelope = work / f"draft-{name}.json"
        envelope.write_bytes(compact(reverse[name]))
        envelopes.append(envelope)

    # The SDK obtains its clinical model solely from OPT XML after independent validation.
    # The test harness separately checks the source-to-XML oracle and all negative controls.
    wt_dir = work / "projected"
    validation = json.loads(subprocess.check_output(
        [sys.executable, "scripts/validate-reverse-opt.py", "--cache", args.cache,
         "--wt-dir", wt_dir, *envelopes], cwd=ROOT, timeout=270))
    require(len(validation["cases"]) == 3 and len(validation["controls"]) >= 12, "Incomplete XML validation")
    trajectories = []
    for name, envelope in zip(cases, envelopes, strict=True):
        form = name != "forward"
        sdk_wt = wt_dir / envelope.name
        intermediate = sdk_wt.read_bytes()
        forward = convert("convert", sdk_wt) if form else first
        source_bytes = (cases[name] if form else original_wt).read_bytes()
        returned_bytes = compact(forward["questionnaire"]) if form else intermediate
        source = json.loads(source_bytes)
        returned = json.loads(returned_bytes)
        links = align(forward, reverse[name], form, json.loads(intermediate) if form else source)
        differences = compare(source, returned, links, form)
        row = {"case": name, "direction": "R4-OPT-WT-R4" if form else "WT-R4-OPT-WT",
               "sourceSha256": digest(source_bytes), "optSha256": reverse[name]["opt"]["sha256"],
               "sdkWebTemplateSha256": digest(intermediate), "returnedSha256": digest(returned_bytes),
               "byteEqual": source_bytes == returned_bytes, **differences}
        regression(name, row)
        trajectories.append(row)
        if form and args.returned:
            (args.returned / f"returned-{name}.json").write_bytes(returned_bytes)
    return {"schemaVersion": "0.1.0", "date": DATE, "source": "synthetic", "ehrbaseSdk": validation["ehrbaseSdk"],
            "fhir": "4.0.1", "webTemplate": "2.3", "opt": "XML-v1", "cases": trajectories}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--m2", type=Path, default=os.environ.get("BRIDGE_M2", ROOT / ".cache/m2"))
    p.add_argument("--cache", type=Path, default=os.environ.get("COMPARISON_CACHE", "/workspace/bridge-comparison-cache"))
    p.add_argument("--returned", type=Path, help="New directory for the returned synthetic R4 resources")
    p.add_argument("--write", action="store_true", help="Update the tracked comparison evidence")
    args = p.parse_args()
    if args.returned:
        args.returned.mkdir(mode=0o700)
    with TemporaryDirectory() as directory:
        evidence = run(args, Path(directory))
    serialized = json.dumps(evidence, indent=2) + "\n"
    if args.write:
        GOLDEN.write_text(serialized, encoding="utf8")
    elif GOLDEN.read_text(encoding="utf8") != serialized:
        raise SystemExit("Round-trip differences changed. Inspect the returned artefacts.")
    for case in evidence["cases"]:
        print(f"{case['direction']} {case['case']} aligned {case['aligned']}/{case['sourceNodes']}, "
              f"added {case['added']}, clinical equivalence unproven")


if __name__ == "__main__":
    main()
