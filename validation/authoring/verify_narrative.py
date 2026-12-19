"""Replay the pinned family records in both directions. Only the response and its pin may change."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_composition as clinical
import validate_family_repeats as repeats
from validate import read, decode
from verify import DATE, ROOT, compact, digest, launcher, require
from verify_scoped import canonical, checked

POLICY = "absence-narrative/1.0.0"
CASES = {"original": None, "negative": False, "positive": True}


def misleading(data):
    require(data.count(b"Answer withheld.") == 1)
    return data.replace(b"Answer withheld.", b"No.")


def expected_response(plain, third):
    """Independent expectation for the exact three previously reviewed synthetic histories."""
    response = decode(plain)
    require(response["language"] == "en" and response["status"] == "in-progress" and "text" not in response)
    paragraphs = [
        "Synthetic family history. In progress for review only.",
        "The patient answered interview questions about themselves and their relatives. "
        "The history covers 2023-01-01 (inclusive) to 2026-03-01 (exclusive).",
        "Patient. Prior symptom reported? No.",
        "Relative entry 1. Historical event on 2024-05-01. Prior symptom reported? Answer withheld.",
        "Relative entry 2. Historical event on 2023-06-01. Prior symptom reported? Details absent."]
    if third is not None:
        paragraphs.append("Relative entry 3. Historical event on 2025-06-12. Prior symptom reported? "
                          + ("Yes." if third else "No."))
    div = '<div xmlns="http://www.w3.org/1999/xhtml" lang="en" xml:lang="en">'
    div += "".join(f"<p>{line}</p>" for line in paragraphs) + "</div>"
    items = response.pop("item")
    return compact({**response, "text": {"status": "additional", "div": div}, "item": items})


def replay(directory, work):
    files, sources = clinical.inputs(directory)
    clinical.expected(files, sources)
    model = decode(sources["sourceSha256"])
    definitions = {"sdc": files["family-history.json"], "opt": files["family-history.opt"]}
    prior = decode(read(HERE / "absence-evidence.json"))["formats"]
    manifests = {fmt: read(ROOT / f"examples/absence-manifests/{fmt}.json") for fmt in definitions}
    for fmt, raw in manifests.items():
        require(digest(raw) == prior[fmt]["manifestSha256"])
    run = launcher()
    staged, cases = {}, {}
    for name, third in CASES.items():
        sample = decode(sources["sampleSha256"])
        execution = sources["executionSha256"]
        plain = files["response.json"]
        if third is None:
            data = files["composition.json"]
            opt = read(ROOT / "examples/absence-contexts/composition.json")
            sdc = read(ROOT / "examples/absence-contexts/sdc.json")
            require(digest(opt) == decode(read(HERE / "composition-evidence.json"))["contextSha256"]
                    and digest(sdc) == prior["sdc"]["contextSha256"])
        else:
            response = decode(plain)
            repeats.append_relative(sample, response, "c", "2025-06-12", third)
            plain = compact(response)
            header = decode(execution)
            execution = compact({**header, "sampleSha256": digest(canonical(sample))})
            old, identities = repeats.transfer(run, work, model, sample, "sdc", definitions["sdc"], plain, header)
            data, opt, sdc = compact(old["data"]), compact(old["context"]), compact(identities)
            pin = decode(read(repeats.EVIDENCE))["cases"][name]
            require(digest(data) == pin["compositionSha256"] and digest(plain) == pin["responseSha256"]
                    and digest(canonical(sample)) == pin["sampleSha256"] and third is pin["thirdAnswer"])

        narrated = expected_response(plain, third)
        context = compact({**decode(sdc), "nativeSha256": digest(narrated)})
        pairs = {"opt": (data, opt), "sdc": (narrated, context)}
        assets = {"composition.json": data, "opt-context.json": opt, "plain.json": plain, "response.json": narrated,
                  "sdc-context.json": context, "execution.json": execution, "sample.json": canonical(sample)}
        for fmt, target in (("opt", "sdc"), ("sdc", "opt")):
            native, source_context = pairs[fmt]
            for file, value in (("definition", definitions[fmt]), ("manifest", manifests[fmt]),
                                ("data", native), ("context", source_context), ("execution", execution)):
                (work / file).write_bytes(value)
            args = (work / "definition", work / "manifest", digest(manifests[fmt]), work / "data",
                    work / "context", digest(source_context), work / "execution", digest(execution))
            layout = ["clinical-order"] if fmt == "opt" else []
            raw = run("absence", "narrative-transfer", fmt, "extended", DATE, *args, *layout)
            result = checked(raw)
            report = result["report"]
            require(report["policy"] == POLICY and report["declaredPropertiesEqual"] is True
                    and report["sampleDeclarationsEqual"] is True and report["verifiedClinicalBindings"] == 0
                    and report["executionSha256"] == digest(execution)
                    and report["issues"][-1]["code"] == "ADDITIONAL_NARRATIVE")
            require(canonical(result["model"]) == canonical(model) and canonical(result["sample"]) == canonical(sample))
            definition = result["definition"].encode() if target == "opt" else compact(result["definition"])
            require(definition == definitions[target] and compact(result["manifest"]) == manifests[target]
                    and (compact(result["data"]), compact(result["context"])) == pairs[target])
            assets["to-" + target + ".json"] = raw
            (work / "receipt").write_bytes(raw)
            exported = run("absence", "extract-narrative-transfer", *args, work / "receipt", "data")
            require(exported == pairs[target][0])
            if name == "original" and fmt == "sdc":
                # Re-pin both changed documents. Only the claim made by the prose is false.
                changed = misleading(native)
                modified = compact({**decode(source_context), "nativeSha256": digest(changed)})
                (work / "data").write_bytes(changed)
                (work / "context").write_bytes(modified)
                refused = run("absence", "narrative-transfer", fmt, "extended", DATE, *args[:5],
                              digest(modified), *args[6:], status=3)
                checked(refused, "NARRATIVE_MISMATCH")
        staged[name] = assets
        cases[name] = {key: digest(value) for key, value in assets.items()}
    return {"policy": POLICY, "clinicalApproval": False, "semanticEquivalence": "not-assessed",
            "definitionSha256": digest(canonical(model)), "optSha256": digest(definitions["opt"]),
            "formSha256": digest(definitions["sdc"]), "transfersPerCase": 2,
            "unchanged": ["model", "sample", "definition pair", "manifests", "structured response",
                          "COMPOSITION", "record context", "execution"],
            "changed": ["QuestionnaireResponse.text", "response context nativeSha256"],
            "falseSummaryBridgeRefusal": "NARRATIVE_MISMATCH", "sha256": cases}, staged, definitions["sdc"]
