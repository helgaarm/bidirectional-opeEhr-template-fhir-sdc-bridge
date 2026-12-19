"""Replay the synthetic family-history COMPOSITION and both complete transfers offline."""
import argparse
from copy import deepcopy
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_absence as oracle
import validate_composition
import verify_absence as absence
from test_constraints import validator
from validate import decode, read
from verify import DATE, compact, digest, launcher, record, require
from verify_scoped import canonical, checked

PRIOR = HERE / "absence-evidence.json"
EVIDENCE = HERE / "composition-evidence.json"
EXECUTION = absence.EXAMPLES / "absence-execution/family-history.json"
CONTEXT = absence.EXAMPLES / "absence-contexts/composition.json"
POLICY = "absence-record/1.0.0"
PARTS = ("definition", "manifest", "data", "context")


def reviewed(run, folder, existing):
    """Use exactly the previous draft pairs, including the independent ITEM_TREE fragment."""
    if existing:
        _, _, cases = oracle.inputs(existing)
        drafts = {name: raw for fmt, pair in cases.items()
                  for name, raw in zip(absence.FILES[fmt], pair, strict=True)}
    else:
        evidence, drafts = absence.replay(run, folder)
        record(PRIOR, evidence, False)
    pins = decode(read(PRIOR))
    parts = {}
    for fmt, (definition, data) in absence.FILES.items():
        manifest = read(absence.EXAMPLES / f"absence-manifests/{fmt}.json")
        context = read(absence.EXAMPLES / f"absence-contexts/{fmt}.json")
        parts[fmt] = (drafts[definition], manifest, drafts[data], context)
        require([digest(raw) for raw in parts[fmt]] ==
                [pins["formats"][fmt][part + "Sha256"] for part in PARTS])
    return drafts, parts


def record_changes(original):
    """Keep alternatives in OPT order so the extra marker specifically tests exclusivity."""
    changed = deepcopy(original)
    changed["composer"]["name"] = "Synthetic replacement"
    yield "changedComposer", changed, "ABSENCE_COMPOSITION_HEADER"
    changed = deepcopy(original)
    changed["context"]["start_time"]["value"] = "2026-12-18T11:00:00+01:00"
    yield "changedStartTime", changed, "ABSENCE_COMPOSITION_HEADER"
    changed = deepcopy(original)
    changed["archetype_details"]["template_id"]["value"] += "-other"
    yield "wrongTemplate", changed, "ABSENCE_COMPOSITION_HEADER"
    for case, reason in (("falseMarker", "MARKER_MUST_BE_TRUE"), ("extraMarker", "ALTERNATIVE_COUNT"),
                         ("swappedRelatives", "EXPECTED_SCOPE_CONTEXT"), ("swappedWithRows", "SAMPLE_LOCK")):
        changed = deepcopy(original)
        _, first, second = changed["content"][0]["data"]["items"][0]["items"]
        if case == "falseMarker":
            first["items"][0]["value"]["value"] = False
        elif case == "extraMarker":
            first["items"].insert(0, second["items"][0])
        else:
            first["items"], second["items"] = second["items"], first["items"]
        yield case, changed, reason


def sdk_refusals(run, folder, opt, binding, composition, context):
    """Submit exactly the independent validator's mutations, including those accepted by the SDK."""
    results = {}
    controls = decode(read(validate_composition.EVIDENCE))["controls"]
    data_path, context_path = folder / "changed-record", folder / "changed-context"
    for name, data in validate_composition.controls(composition):
        require(name not in results and digest(data) == controls[name]["inputSha256"] != context["nativeSha256"])
        updated = compact({**context, "nativeSha256": digest(data)})
        data_path.write_bytes(data)
        context_path.write_bytes(updated)
        raw = run("absence", "record-decode", DATE, *opt, data_path, context_path, digest(updated), *binding, status=3)
        report = decode(raw)["report"]
        code = report["issues"][0]["code"]
        require(code and code not in {"CONTEXT_LOCK", "DATA_LOCK", "EXECUTION_LOCK", "MANIFEST_LOCK"}
                and report["policy"] == POLICY and report["executionSha256"] == binding[1])
        checked(raw, code)
        results[name] = code
    require(len(results) == 18)
    require(results.keys() == controls.keys())
    return results


def replay(run, folder, existing=None):
    drafts, parts = reviewed(run, folder, existing)
    originals = {"sourceSha256": read(absence.MODEL), "sampleSha256": read(absence.SAMPLE),
                 "executionSha256": read(EXECUTION)}
    model, sample, execution = map(decode, originals.values())
    execution_pin = digest(originals["executionSha256"])
    require(validator("absence-execution").is_valid(execution))
    _, header, tree = validate_composition.expected(drafts, originals)

    def write(name, raw):
        path = folder / name
        path.write_bytes(raw)
        return path

    definitions = {fmt: (write(fmt + "-definition", definition), write(fmt + "-manifest", manifest), digest(manifest))
                   for fmt, (definition, manifest, _, _) in parts.items()}

    def call(operation, *args, refusal=None):
        raw = run("absence", "record-" + operation, *args, status=3 if refusal else 0)
        result = checked(raw, refusal)
        report = result["report"]
        require(report["policy"] == POLICY and report["recordValidation"] == "independent-check-required")
        if not refusal:
            require(set(result) == {"schemaVersion", "report"} | absence.PARTS[operation]
                    and report["executionSha256"] == execution_pin
                    and report["definitionSha256"] == execution["definitionSha256"]
                    and report["sampleSha256"] == execution["sampleSha256"]
                    and report["verifiedClinicalBindings"] == 0 and report["sampleDeclarationsEqual"] is True)
        return result

    # Direct encode/decode uses the original sample and the exact reviewed OPT and manifest.
    opt = definitions["opt"]
    binding = (EXECUTION, execution_pin)
    encoded = call("encode", DATE, *opt, absence.SAMPLE, *binding)
    composition, context = compact(encoded["native"]), compact(encoded["context"])
    receipt = write("encode.json", compact(encoded))
    for part, expected in (("native", composition), ("context", context)):
        require(run("absence", "extract-record", *opt, absence.SAMPLE, *binding, receipt, part) == expected)
    require(validate_composition.compare(encoded["native"], header, tree) == "matched")
    require(context == read(CONTEXT) and validator("absence-context").is_valid(encoded["context"])
            and context == compact({**decode(parts["opt"][3]), "nativeSha256": digest(composition)}))
    parts["opt"] = (*parts["opt"][:2], composition, context)
    sources = {fmt: (*definitions[fmt], write(fmt + "-data", data), write(fmt + "-context", ctx), digest(ctx))
               for fmt, (_, _, data, ctx) in parts.items()}
    decoded = call("decode", DATE, *sources["opt"], *binding)
    require(canonical(decoded["sample"]) == canonical(sample))
    for result in (encoded, decoded):
        report = result["report"]
        require(report["nativeSha256"] == digest(composition) and report["contextSha256"] == digest(context)
                and report["occurrences"] == len(sample["occurrences"]))

    transfers, controls = {}, {}
    for source, target in (("sdc", "opt"), ("opt", "sdc")):
        layout = ["clinical-order"] if source == "opt" else []
        arguments = (*sources[source], *binding)
        call("transfer", source, "strict", DATE, *arguments, *layout, refusal="STRICT_REQUIRES_NATIVE")
        controls[source + "Strict"] = "STRICT_REQUIRES_NATIVE"
        route = call("transfer", source, "extended", DATE, *arguments, *layout)
        require(canonical(route["model"]) == canonical(model) and canonical(route["sample"]) == canonical(sample)
                and route["report"]["targetFormat"] == target and route["report"]["declaredPropertiesEqual"] is True)
        receipt = write("transfer.json", compact(route))
        for part, expected in zip(PARTS, parts[target], strict=True):
            raw = run("absence", "extract-record-transfer", *arguments, receipt, part)
            require(raw == expected)
        transfers[source] = {"target": target, "sameDefinition": True, "sameSample": True,
                             "sameTargetBytes": list(PARTS), "transferSha256": digest(read(receipt))}

    call("encode", DATE, *opt, absence.SAMPLE, write("empty", b""), digest(b""), refusal="EXECUTION_LOCK")
    controls["missingExecution"] = "EXECUTION_LOCK"
    for name, value, reason in (
        ("missingComposer", {k: v for k, v in execution.items() if k != "composerName"}, "EXECUTION_SCHEMA"),
        ("invalidTime", {**execution, "startTime": "2026-02-29T10:00:00+01:00"}, "EXECUTION_SCHEMA"),
        ("wrongSubject", {**execution, "indexSubjectId": "relative-a"}, "RECORD_SUBJECT"),
        ("wrongSample", {**execution, "sampleSha256": "0" * 64}, "EXECUTION_BINDING"),
    ):
        raw = compact(value)
        call("encode", DATE, *opt, absence.SAMPLE, write("changed", raw), digest(raw), refusal=reason)
        controls[name] = reason
    call("encode", DATE, *opt, absence.SAMPLE, EXECUTION, "0" * 64, refusal="EXECUTION_LOCK")
    controls["wrongExecutionPin"] = "EXECUTION_LOCK"
    wrong_version = deepcopy(sample)
    wrong_version["occurrences"][3]["absentReason"]["version"] = "2"
    require(validator("clinical-sample").is_valid(wrong_version))
    call("encode", DATE, *opt, write("wrong-version", compact(wrong_version)), *binding,
         refusal="UNKNOWN_ABSENCE_REASON")
    controls["wrongReasonVersion"] = "UNKNOWN_ABSENCE_REASON"

    # Re-pin each changed native file and its identity context. Keep the sample and execution fixed.
    response = decode(parts["sdc"][2])
    response["questionnaire"] = response["questionnaire"].split("|")[0] + "|9.9.9"
    for name, value, reason in [("wrongQuestionnaireVersion", response, "QR_HEADER"),
                                *record_changes(encoded["native"])]:
        fmt = "sdc" if name == "wrongQuestionnaireVersion" else "opt"
        data = compact(value)
        require(data != parts[fmt][2])
        changed = decode(parts[fmt][3])
        changed["nativeSha256"] = digest(data)
        if name == "swappedWithRows":
            # Move the field identity after the other relative. An otherwise valid sample must still fail.
            rows = changed["rows"]
            rows[3], rows[4] = rows[4], rows[3]
        repinned = compact(changed)
        layout = ["clinical-order"] if fmt == "opt" else []
        call("transfer", fmt, "extended", DATE, *definitions[fmt], write("changed", data),
             write("repinned", repinned), digest(repinned), *binding, *layout, refusal=reason)
        controls[name] = reason
    rejected = sdk_refusals(run, folder, opt, binding, encoded["native"], encoded["context"])
    return {"date": DATE, "scope": "synthetic-family-history", "policy": POLICY, "clinicalApproval": False,
            "semanticEquivalence": "not-assessed", "behaviouralEquivalence": "not-assessed",
            **{key: digest(value) for key, value in originals.items()}, "absenceEvidenceSha256": digest(read(PRIOR)),
            "compositionSha256": digest(composition), "contextSha256": digest(context),
            "occurrences": len(sample["occurrences"]), "sameItemTree": True,
            "transfers": transfers, "refusals": controls, "sdkControlRefusals": rejected}, {
                **drafts, "composition.json": composition}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--report", action="store_true", help="Print proposed evidence without changing pins")
    mode.add_argument("--stage", type=Path, metavar="DIR",
                      help="Stage five verified drafts in a new directory or extend the four exact absence drafts")
    args = parser.parse_args()
    os.umask(0o077)
    existing = args.stage if args.stage and args.stage.exists() else None
    with TemporaryDirectory() as tmp:
        evidence, outputs = replay(launcher(), Path(tmp), existing)
    record(EVIDENCE, evidence, args.report)
    if args.stage:
        if existing:
            oracle.inputs(existing)
            outputs = {"composition.json": outputs["composition.json"]}
        else:
            args.stage.mkdir()
        for name, raw in outputs.items():
            with (args.stage / name).open("xb") as file:
                file.write(raw)
    if not args.report:
        print("Synthetic COMPOSITION, both transfers and refusal controls reproduced. Clinical use remains blocked.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, TypeError, ValueError, LookupError, AttributeError, etree.LxmlError, subprocess.SubprocessError):
        sys.exit("COMPOSITION replay failed. Check the synthetic fixtures, pins, local tools and staging directory.")
