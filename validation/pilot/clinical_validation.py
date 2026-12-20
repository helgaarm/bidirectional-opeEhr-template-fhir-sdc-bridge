"""Offline native checks for the pinned 0.3.0 pilot cases, after exact server-envelope checks."""
from copy import deepcopy
from decimal import Decimal
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "authoring"))
import validate_absence as linked
import validate_narrative as diagnostics

HL7, SDK, SCOPED = linked.HL7, linked.SDK, linked.SCOPED
CHECKS = SDK["CHECKS"]
FLAT = linked.RM["JSON"]
check, parse, dump = linked.check, linked.decode, FLAT["dump"]
FAMILY = "https://example.org/fhir/Questionnaire/bridge-absence-36527a723da9915493cce8ca|1.0.0"
PAIRED = "https://example.org/fhir/Questionnaire/bridge-point-measurements|2.0.0"
OFFLINE = "Error_validating_code_running_without_terminology_services"
MASS_FORM = list(SCOPED["expected"](SCOPED["MASS"], False))
MASS_RESPONSE = [diagnostics.DOM] + [
    ("warning", OFFLINE, f"QuestionnaireResponse.item[{i}].item[0].answer[0].value.ofType(Quantity)")
    for i in range(2)]
OBSERVATION = [
    ("warning", OFFLINE, "Observation.value.ofType(Quantity)"),
    ("warning", linked.SD + "DomainResource#dom-6", "Observation"),
    ("warning", "All_observations_should_have_an_effectiveDateTime_or_an_effectivePeriod", "Observation"),
]


class Case(NamedTuple):
    questionnaire: bytes
    response: bytes
    opt: bytes
    original: bytes
    stored: bytes
    normalized: bytes
    observations: tuple[bytes, ...]


def check_link(case):
    form, response = parse(case.questionnaire), parse(case.response)
    canonical = form["url"] + "|" + form["version"]
    check(form["resourceType"] == "Questionnaire" and form["status"] == "draft"
          and response["resourceType"] == "QuestionnaireResponse" and response["status"] == "in-progress"
          and response["questionnaire"] == canonical and canonical in (FAMILY, PAIRED), "pilot-link")
    paired = canonical == PAIRED
    check(len(case.observations) == (2 if paired else 0), "observation-count")
    for raw in case.observations:
        resource = parse(raw)
        check(resource["resourceType"] == "Observation"
              and resource["subject"] == {"reference": "Patient/synthetic-one"}
              and resource["performer"] == [{"reference": "Practitioner/observer"}], "observation-references")
    return paired


def minimum_control(case):
    """Distinct canonical so this negative control can never resolve a positive response."""
    form, response = parse(case.questionnaire), parse(case.response)
    group, = form["item"]
    minimum = linked.SD + "questionnaire-minOccurs"
    check(all(e["url"] != minimum for e in group["extension"]), "unexpected-minimum")
    group["extension"].insert(0, {"url": minimum, "valueInteger": 2})
    form["url"] += "-minimum-control"
    response["questionnaire"] = form["url"] + "|" + form["version"]
    errors = [("error", "QUESTIONNAIRE_QR_ITEM_MIN_OCCURS", f"QuestionnaireResponse.item[{i}]") for i in range(3)]
    return dump(form), dump(response), MASS_RESPONSE + errors


def fhir(folder, cases):
    # Load only version-algorithm terms alongside the R4 core. No SDC profile selection.
    SCOPED["definitions"](folder)
    expected, forms, names, ig = {}, {}, {}, []

    def stage(data, issues, *, definition=False):
        if definition:
            url = parse(data)["url"]
            if url in forms:
                previous, label = forms[url]
                check(data == previous, "competing-questionnaire")
                return label
        label = f"resource-{len(expected)}"
        filename = label + ".json"
        (folder / filename).write_bytes(data)
        expected[label] = issues
        if definition:
            forms[url] = data, label
            ig.extend(["-ig", filename])
        return label

    for key, case in cases.items():
        paired = check_link(case)
        form = MASS_FORM if paired else list(linked.expected_issues("form"))
        response = MASS_RESPONSE if paired else list(linked.expected_issues("response"))
        rows = {"questionnaire": stage(case.questionnaire, form, definition=True),
                "response": stage(case.response, response)}
        names[key] = {"fhir": rows}
        for i, raw in enumerate(case.observations):
            rows[f"observation{i + 1}"] = stage(raw, OBSERVATION)
        if paired:
            control, altered, issues = minimum_control(case)
            names[key]["minimumControl"] = {"questionnaire": stage(control, MASS_FORM, definition=True),
                                            "response": stage(altered, issues)}

    subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                    "-Duser.language=en", "-Duser.country=US", "-Djavax.xml.accessExternalDTD=",
                    "-Djavax.xml.accessExternalSchema=", "-jar", HL7["JAR"], "-version", SCOPED["R4"],
                    "-tx", "n/a", "-no-http-access", "-allow-example-urls", "true", "-ig", "terms",
                    *ig, "-questionnaire", "required", "-output", "results.json",
                    *(name + ".json" for name in expected)], cwd=folder, timeout=180, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # Require every outcome and its entire issue multiset, including paths and severity.
    observed = diagnostics.collect(parse(linked.read(folder / "results.json")), expected)
    return {key: {group: {role: observed[label] for role, label in rows.items()}
                  for group, rows in groups.items()} for key, groups in names.items()}


def guard(node, depth=0):
    """Bound the types and collections reaching SDK polymorphic deserialization."""
    check(depth <= 16 and isinstance(node, dict)
          and node["_type"] in FLAT["TYPES"] | {"OBSERVATION", "HISTORY", "POINT_EVENT"}, "rm-type")
    for key, value in node.items():
        if isinstance(value, list):
            check(key in ("items", "content", "events") and 0 < len(value) <= 4, "rm-list")
            for child in value:
                guard(child, depth + 1)
        elif isinstance(value, dict):
            guard(value, depth + 1)
        else:
            check(type(value) in (str, bool, int, Decimal), "rm-scalar")


def compare_wire(original, wire, paired):
    """Check the complete SDK/EHRbase representation, including the two mass scales."""
    if paired:
        original = deepcopy(original)
        entry, = original["content"]
        history = entry["data"]
        check(entry["_type"] == "OBSERVATION" and history.pop("_type") == "HISTORY", "history")
        kg, grams, marker = history["events"]
        for event, unit, scale in ((kg, "kg", 3), (grams, "g", 0)):
            item, = event["data"]["items"]
            value = item["value"]
            magnitude, precision = value["magnitude"], value["precision"]
            check(value["_type"] == "DV_QUANTITY" and value["units"] == unit
                  and type(precision) is int and precision == scale
                  and type(magnitude) in (int, Decimal) and Decimal(magnitude).as_tuple().exponent == -scale,
                  "mass-precision")
            # SDK doubles render the integer grams with a decimal point. Count both
            # scale changes while still requiring exact numeric and precision equality.
            value["magnitude"] = Decimal(magnitude)
        absent, = marker["data"]["items"]
        check(absent["value"]["value"] is True and absent["archetype_node_id"] == "at0004", "reason")
    else:
        CHECKS["numeric_policy"](original)
    changes = CHECKS["readback"](original, wire)
    check(changes == (2 if paired else 0), "scale-changes")
    return changes


def sdk_outcome(sample, expected, changes, *, history_view=False):
    check(sample.keys() == {"readback", "rmViolations", "templateViolations"}, "sdk-fields")
    counts = {key: sample[key] for key in ("rmViolations", "templateViolations")}
    check(all(type(count) is int and count == 0 for count in counts.values()), "sdk-validation")
    actual = parse(sample["readback"].encode())
    check(dump(actual) == dump(expected), "sdk-readback")
    direct = "matched-with-history-type" if history_view else "matched"
    return {**counts, "directOpt": direct, "readback": "matched", "decimalScaleChanges": changes}


def inspect_case(case, template, inspect):
    original, stored, normalized = map(parse, (case.original, case.stored, case.normalized))
    check(dump(normalized) == dump(original), "normalization")
    guard(original)
    wire = dict(stored)
    uid = wire.pop("uid")
    check(uid.keys() == {"_type", "value"} and uid["_type"] == "OBJECT_VERSION_ID"
          and type(uid["value"]) is str, "receipt-type")
    for record in (original, normalized):
        CHECKS["direct_opt"](template, record)
    changes = compare_wire(original, wire, bool(case.observations))
    # EHRbase omits the HISTORY discriminator on the typed OBSERVATION.data
    # attribute. Supply only that marker to the direct XML walk after comparison.
    # The SDK below receives the entire, unmodified server body including its UID.
    view = parse(case.stored)
    if case.observations:
        view["content"][0]["data"]["_type"] = "HISTORY"
    CHECKS["direct_opt"](template, view)

    # One JVM invocation per distinct record set. Identical normalized bytes use
    # the same inspection result, while a changed serialization is always rechecked.
    inputs = {"original": case.original, "stored": case.stored}
    if case.normalized != case.original:
        inputs["normalized"] = case.normalized
    result = inspect(case.opt.decode(), {key: data.decode() for key, data in inputs.items()})
    check(result.keys() == {"templateId", "archetypeId", "webTemplate", "samples"}
          and result["templateId"] == template.findtext("template_id/value")
          and result["archetypeId"] == template.findtext("definition/archetype_id/value")
          and result["webTemplate"] == "2.3" and result["samples"].keys() == inputs.keys(), "sdk-coverage")
    rows = {}
    for name, sample in result["samples"].items():
        if name == "stored":
            rows[name] = sdk_outcome(sample, stored, 0, history_view=bool(case.observations))
        else:
            rows[name] = sdk_outcome(sample, wire, changes)
    rows.setdefault("normalized", rows["original"])
    return {"opt": {"xsd": "valid", "xmlbeans": "valid", "webTemplate": result["webTemplate"]},
            "compositions": rows}


def validate_all(work: Path, cases: dict[str, tuple]) -> dict:
    """The caller pins the drafts and verifies each version and UID before this check."""
    work = work.resolve()
    check(cases and os.pathsep not in str(work), "validation-work")
    cases = {name: Case(*data) for name, data in cases.items()}
    work.mkdir(mode=0o700, exist_ok=True)
    schema, jars = SDK["prepare"](Path(os.environ["COMPARISON_CACHE"]).resolve(), False)
    results, templates = {}, {}
    with TemporaryDirectory(dir=work) as folder:
        inspect = SDK["compile_probe"](folder, jars)
        for key, case in cases.items():
            if case.opt not in templates:
                templates[case.opt] = SCOPED["READER"]["_xml"](case.opt)
                schema.assertValid(SDK["OPT"]["parse"](case.opt))
            results[key] = inspect_case(case, templates[case.opt], inspect)
    with TemporaryDirectory(dir=work) as folder:
        for key, evidence in fhir(Path(folder), cases).items():
            results[key].update(evidence)
    return results
