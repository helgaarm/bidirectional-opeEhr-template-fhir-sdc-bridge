#!/usr/bin/env python3
"""Reproduce the synthetic DV_TEXT Web Template exception separately from the original 18 controls."""
import argparse
from copy import deepcopy
from decimal import InvalidOperation
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_composition as base
from validate_composition import ROOT, OPT, RM, SDK, check, decode, digest, dump, read
from verify_composition import CONTEXT, DATE, POLICY, checked, compact, launcher

EVIDENCE = HERE / "dv-text-evidence.json"
TEXT_CASES = ("personal-false", "personal-native-order", "personal-other", "marker-true")
CASES = ("boolean-before", "boolean-sorted", *TEXT_CASES, "compatible-text",
         "duplicate-entry", "missing-composer", "boolean-after")
EXCEPTION = {"status": "exception", "violations": None, "class": "java.util.NoSuchElementException",
             "location": "WebTemplateValidationUtils.getInputWithType", "caller": "DvTextValidator.validate"}


def samples(original):
    source = decode(original)
    personal, first, _ = source["content"][0]["data"]["items"][0]["items"]
    marker, = first["items"]
    for leaf, code, value in ((personal, "at0003", False), (marker, "at0007", True)):
        check(leaf["archetype_node_id"] == code and leaf["value"]["_type"] == "DV_BOOLEAN"
              and leaf["value"]["value"] is value, "original-leaf")

    def replace(code, literal, encode=dump):
        # Reproduce the initial experiment's sorted JSON, with a separate order-only control.
        changed = deepcopy(source)
        own, relative, _ = changed["content"][0]["data"]["items"][0]["items"]
        target = own if code == "at0003" else relative["items"][0]
        check(target["archetype_node_id"] == code, "mutation-target")
        target["value"] = {"_type": "DV_TEXT", "value": literal}
        return encode(changed)

    wrong = replace("at0003", "false")
    controls = dict(base.controls(source))
    return {"boolean-before": original, "boolean-sorted": dump(source), "personal-false": wrong,
            "personal-native-order": replace("at0003", "false", compact),
            "personal-other": replace("at0003", "demo"), "marker-true": replace("at0007", "true"),
            "compatible-text": wrong, "duplicate-entry": controls["duplicate-entry"],
            "missing-composer": controls["missing-composer"], "boolean-after": original}


def matrix(files, records, opt_schema, rm_schema):
    opt = files["family-history.opt"]
    # Private positive control only. Never give the altered declaration to the bridge.
    compatible = opt.replace(b"<rm_type_name>DV_BOOLEAN</rm_type_name>",
                             b"<rm_type_name>DV_TEXT</rm_type_name>", 1)
    for xml in (opt, compatible):
        opt_schema.assertValid(OPT["parse"](xml))
    template = base.SCOPED["READER"]["_xml"](compatible)
    leaf, = template.findall(".//children[node_id='at0003']/attributes/children/rm_type_name")
    check(leaf.text == "DV_TEXT", "compatible-target")
    rows, xml_results = {}, {}
    for name, raw in records.items():
        source = decode(raw)
        RM["JSON"]["guard_canonical"](source)
        if name == "missing-composer":
            root = RM["encode"](decode(files["composition.json"]))
            root.remove(root.find(RM["PREFIX"] + "composer"))
            check(not rm_schema.validate(root), "missing-composer-xsd")
            xml_results[name] = {"xsd": "invalid"}
            encoded = None
        else:
            root = RM["encode"](source)
            rm_schema.assertValid(root)
            encoded = etree.tostring(root, encoding="UTF-8")
            xml_results[name] = {"xsd": "valid", "xmlSha256": digest(encoded)}
        rows[name] = {"json": raw.decode(), "xml": encoded.decode() if encoded else None}
    request = compact({"original": opt.decode(), "compatible": compatible.decode(), "samples": rows})
    return request, template, digest(compatible), xml_results


def probe(folder, jars, request):
    check(os.pathsep not in str(folder), "temporary-directory")
    command = ["java", "-Xmx512m", "-Duser.language=en", "-Duser.country=US", "-Duser.timezone=UTC",
               f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
               "-Djavax.xml.accessExternalDTD=", "-Djavax.xml.accessExternalSchema=",
               "-Djdk.xml.maxElementDepth=128", "-cp", jars, HERE / "DvTextProbe.java"]
    result = subprocess.run(command, input=request, cwd=folder, check=True, timeout=60, capture_output=True)
    return decode(result.stdout)


def check_probe(observed):
    check(set(observed) == {"original", "compatible", "samples"}
          and tuple(observed["samples"]) == CASES, "sdk-coverage")
    boolean = {"rmType": "DV_BOOLEAN", "inputs": ["BOOLEAN"]}
    text = {"rmType": "DV_TEXT", "inputs": ["TEXT"]}
    for name, personal in (("original", boolean), ("compatible", text)):
        check(observed[name] == {"xmlbeans": "valid", "webTemplate": "2.3",
                                 "values": {"at0003": personal, "at0007": boolean}}, "sdk-projection")
    for name, row in observed["samples"].items():
        missing = name == "missing-composer"
        if name in TEXT_CASES:
            web = EXCEPTION
        elif missing:
            web = {"status": "skipped-rm", "violations": None}
        else:
            web = {"status": "completed", "violations": int(name == "duplicate-entry")}
        expected = {"jsonParse": "completed", "jsonReadback": "matched", "rmViolations": int(missing),
                    "webTemplate": web, "xmlReadback": "skipped-xsd" if missing else "matched",
                    "xmlRmViolations": None if missing else 0}
        # Typed comparison also rejects false as a zero count and any unrecognized diagnostics.
        check(dump(row) == dump(expected), "sdk-outcome")


def direct(template, raw, name):
    checks = SDK["CHECKS"]
    try:
        checks["direct_opt"](template, decode(raw))
    except checks["Mismatch"] as failure:
        result = str(failure)
    else:
        result = "matched"
    wanted = "rm-type" if name in TEXT_CASES else "cardinality" if name == "duplicate-entry" else "matched"
    check(result == wanted, "direct-opt")
    return result


def bridge_inputs(files):
    pins = decode(read(HERE / "composition-evidence.json"))
    prior = decode(read(HERE / "absence-evidence.json"))["formats"]["opt"]
    manifest = read(ROOT / "examples/absence-manifests/opt.json")
    context = read(CONTEXT)
    check(digest(manifest) == prior["manifestSha256"] and digest(context) == pins["contextSha256"]
          and decode(context)["nativeSha256"] == digest(files["composition.json"]), "bridge-inputs")
    return manifest, context


def bridge(run, folder, files, sources, records, manifest, context):
    def write(name, raw):
        path = folder / name
        path.write_bytes(raw)
        return path

    opt = files["family-history.opt"]
    definition = (write("original.opt", opt), write("manifest", manifest), digest(manifest))
    execution = sources["executionSha256"]
    binding = (write("execution", execution), digest(execution))
    results = {}
    for name, raw in records.items():
        if name == "compatible-text":
            continue
        changed = compact({**decode(context), "nativeSha256": digest(raw)})
        refusal = ("NATIVE_REPLAY" if name == "boolean-sorted" else
                   "ABSENCE_COMPOSITION_BOOLEAN" if name in TEXT_CASES else
                   "ABSENCE_COMPOSITION_HEADER" if name in ("duplicate-entry", "missing-composer") else None)
        output = run("absence", "record-decode", DATE, *definition, write("record", raw), write("context", changed),
                     digest(changed), *binding, status=3 if refusal else 0)
        result = checked(output, refusal)
        report = result["report"]
        check(report["policy"] == POLICY and report["recordValidation"] == "independent-check-required"
              and report["executionSha256"] == digest(execution) and report["manifestSha256"] == digest(manifest)
              and report["definitionNativeSha256"] == digest(opt), "bridge-binding")
        if refusal:
            check([issue["code"] for issue in report["issues"]] == [refusal], "bridge-refusal")
        else:
            check(report["nativeSha256"] == digest(raw) and report["contextSha256"] == digest(changed)
                  and report["sampleDeclarationsEqual"] is True and report["verifiedClinicalBindings"] == 0
                  and dump(result["sample"]) == dump(decode(sources["sampleSha256"])), "bridge-readback")
        results[name] = {"status": report["status"], "contextSha256": digest(changed),
                         **({"refusal": refusal} if refusal else {"sample": "matched"})}
    return results


def validate(directory):
    files, sources = base.inputs(directory)
    manifest, context = bridge_inputs(files)
    template, metadata, tree = base.expected(files, sources)
    original = files["composition.json"]
    check(base.compare(decode(original), metadata, tree) == "matched", "original")
    records = samples(original)
    check(tuple(records) == CASES and len(set(records.values())) == len(CASES) - 2
          and records["personal-false"] == records["compatible-text"]
          and records["boolean-before"] == records["boolean-after"] == original, "case-matrix")
    cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache")).resolve()
    schema, jars = SDK["prepare"](cache, False)
    request, compatible, control_hash, xml = matrix(files, records, schema, RM["prepare"](cache, False))
    with TemporaryDirectory() as tmp:
        observed = probe(tmp, jars, request)
        check_probe(observed)
        receipts = bridge(launcher(), Path(tmp), files, sources, records, manifest, context)
    rows = {}
    for name, raw in records.items():
        control = name == "compatible-text"
        rows[name] = {"inputSha256": digest(raw), "opt": "compatible" if control else "original",
                      "directOpt": direct(compatible if control else template, raw, name),
                      **xml[name], **observed["samples"][name],
                      "recordDecode": {"status": "excluded-control-opt"} if control else receipts[name]}
    return {"scope": "synthetic-family-history-dv-text-investigation", "clinicalApproval": False,
            "policy": POLICY, "inputs": {k: digest(raw) for k, raw in (files | sources).items()},
            "manifestSha256": digest(manifest), "contextSha256": digest(context), "requestSha256": digest(request),
            "tools": {**OPT["tool_versions"](), "archie": "3.13.0",
                      "extraRuntimeLockSha256": digest(read(SDK["EXTRA"])),
                      "rmSchemaLockSha256": digest(read(RM["HERE"] / "schemas.lock.json"))},
            "original": {"xsd": "valid", **observed["original"]},
            "compatible": {"xsd": "valid", "optSha256": control_hash, **observed["compatible"]}, "cases": rows}


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("directory", type=Path, help="Five pinned drafts from verify_composition.py --stage")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true", help="Print redacted evidence for review")
    mode.add_argument("--check", action="store_true", help="Compare the exact pinned evidence")
    args = cli.parse_args()
    os.umask(0o077)
    try:
        raw = (json.dumps(validate(args.directory), ensure_ascii=False, indent=2) + "\n").encode()
        if args.report:
            sys.stdout.buffer.write(raw)
            return 0
        check(raw == read(EVIDENCE), "evidence-difference")
    except (OSError, ValueError, TypeError, LookupError, AttributeError, InvalidOperation, RecursionError,
            etree.LxmlError, subprocess.SubprocessError, SystemExit):
        print("DV_TEXT evidence differs or locked tools are unavailable.", file=sys.stderr)
        return 1
    print("Reproduced the synthetic DV_TEXT Web Template exception and bridge refusals offline.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
