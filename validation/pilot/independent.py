#!/usr/bin/env python3
"""One closed 0.3.0 experiment. No user data, configurable endpoints or durable server records."""
from collections import Counter
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import signal
import sys
from tempfile import TemporaryDirectory

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run import (BRIDGE, FORMS, HOST, LAB, VERSION, call, check, digest, dump, new_ehr, parse, stage, store)
import family_case
from observation_case import Measurements
import clinical_validation

# Canonical XML must also match each source. Authorize no other server serialization.
TEMPLATES = {
    "bridge-draft-df64fd6271b88a7d.v0": "bcf963937ebbb8a6ffe34565797fc95543a4ab8d16e089d9580c489ea076bbab",
    "bridge-point-measurements.v0": "35d069a7c74063bf540a0450734e71339de4a6e0bbfe2281b7e043033693d24f",
}


def ordered(data, reference):
    """Recover only the original JSON key order. Never fill missing data from the comparison file."""
    check(dump(parse(data)) == dump(parse(reference)), "Data mismatch")

    def reorder(actual, layout):
        if isinstance(actual, dict):
            return {k: reorder(actual[k], layout[k]) for k in layout}
        if isinstance(actual, list):
            return [reorder(a, b) for a, b in zip(actual, layout, strict=True)]
        return actual

    # The mass fixture uses canonical decimal JSON. The two Java fixtures require
    # the compact native field order, also bound by their external context pins.
    if data == reference:
        return data
    raw = family_case.compact(reorder(parse(data), parse(reference)))
    check(raw == reference, "Unexpected native encoding")
    return raw


def restore(raw, uid, sent, paired):
    """Only the concrete serializations observed on these three test records."""
    record = parse(raw)
    check(re.fullmatch(VERSION, uid) and record.pop("uid") == {"_type": "OBJECT_VERSION_ID", "value": uid},
          "Wrong version")
    # Require identical fields, types, values, order and exactly the known omitted markers.
    clinical_validation.compare_wire(parse(sent), record, paired)
    for node in (record, record["content"][0]):
        details = node["archetype_details"]
        details["_type"] = "ARCHETYPED"
        details["archetype_id"]["_type"] = "ARCHETYPE_ID"
    record["archetype_details"]["template_id"]["_type"] = "TEMPLATE_ID"
    if paired:
        history = record["content"][0]["data"]
        history["_type"] = "HISTORY"
        for event, unit, precision in zip(history["events"][:2], ("kg", "g"), (3, 0), strict=True):
            value = event["data"]["items"][0]["value"]
            magnitude = value["magnitude"]
            check(value["units"] == unit and value["precision"] == precision and type(magnitude) is Decimal
                  and magnitude.as_tuple().exponent == -1, "Unexpected scale")
            restored = magnitude.quantize(Decimal(1).scaleb(-precision))
            check(restored == magnitude, "Rounding forbidden")
            value["magnitude"] = restored if precision else int(restored)
    return ordered(dump(record), sent)


def put(server, route, key, native):
    _, observed = store(server, route, key, parse(native), stale=route == "QuestionnaireResponse")
    return ordered(observed, native)


def definitions(server, cases):
    _, empty = call(server, 200, FORMS)
    check(parse(empty) == [], "Unexpected templates")
    definitions = {}
    for case in cases:
        key = parse(case.composition)["archetype_details"]["template_id"]["value"]
        check(key in TEMPLATES, "Unknown template")
        if key in definitions:
            check(definitions[key][:2] == (case.questionnaire, case.opt), "Competing definitions")
            continue
        form = put(server, "Questionnaire", case.name, case.questionnaire)
        template = FORMS + "/" + key
        headers, uploaded = call(server, 201, FORMS, "POST", case.opt, xml=True)
        check(headers["Location"] == HOST + template and headers["ETag"] == f'"{key}"'
              and digest(uploaded) == TEMPLATES[key], "Stored template identity")
        parse_xml = BRIDGE["SDK"]["OPT"]["parse"]
        check(etree.tostring(parse_xml(uploaded), method="c14n") ==
              etree.tostring(parse_xml(case.opt), method="c14n"), "Stored constraints")
        definitions[key] = (form, case.opt, uploaded)
    check(definitions.keys() == TEMPLATES.keys(), "Missing template")
    return definitions


def submit(server, case, form, path):
    response = put(server, "QuestionnaireResponse", case.name, case.response)
    q = parse(form)
    check(parse(response)["questionnaire"] == q["url"] + "|" + q["version"], "Form version")
    # Start the hand-written native example from its independent COMPOSITION.
    # In the other cases the verified Blaze response is the source of the write.
    sent = case.composition if case.name == "family-independent" else case.to_composition(response)
    check(sent == case.composition, "Source agreement")
    headers, raw = call(server, 201, path, "POST", sent)
    uid = parse(raw)["uid"]["value"]
    check(re.fullmatch(VERSION, uid) and headers["ETag"] == f'"{uid}"'
          and headers["Location"] == HOST + path + "/" + uid.split("::")[0], "Composition receipt")
    return response, sent, uid, raw


def retrieve(server, path, other, uid, receipt):
    oid = uid.split("::")[0]
    for key, message in ((oid, "No COMPOSITION with given id: " + oid), (uid, "No COMPOSITION with given ID found")):
        _, refused = call(server, 404, other + "/" + key)
        check(parse(refused) == {"error": "Not Found", "message": message}, "Wrong EHR")
        route = path + "/" + key
        headers, retrieved = call(server, 200, route)
        check(headers["ETag"] == f'"{uid}"' and headers["Location"] == HOST + route
              and receipt == retrieved, "Different stored version")
    return retrieved


def exchange(server, cases):
    registered = definitions(server, cases)
    paths = [new_ehr(server) for _ in cases]
    check(len(set(paths)) == len(cases) == 3, "Distinct test EHRs")
    sent = []
    for case, path in zip(cases, paths, strict=True):
        key = parse(case.composition)["archetype_details"]["template_id"]["value"]
        sent.append(submit(server, case, registered[key][0], path))
    stage("Restarting EHRbase and checking both templates and three isolated records")
    server.restart()
    for key, (_, _, uploaded) in registered.items():
        h, raw = call(server, 200, FORMS + "/" + key, xml=True)
        check(h["ETag"] == f'"{key}"' and raw == uploaded, "Template retrieval")

    records, evidence = {}, {}
    for index, case in enumerate(cases):
        original, composition, uid, receipt = sent[index]
        raw = retrieve(server, paths[index], paths[(index + 1) % len(paths)], uid, receipt)
        paired = case.name == Measurements.name
        normalized = restore(raw, uid, composition, paired)
        returned = case.to_response(normalized)
        draft = put(server, "QuestionnaireResponse", case.name + "-returned", returned)
        check(draft == original and case.to_composition(draft) == normalized, "Both directions")
        observations = ()
        if paired:
            stage("Checking two measured Observation previews and the separate absent event")
            for resource in ("subject", "performer"):
                route, key = case.execution[resource].split("/")
                store(server, route, key, {"resourceType": route})
            observations = tuple(put(server, "Observation", "reading-" + str(i), value)
                                 for i, value in enumerate(case.previews(normalized)))
            # Match by supplied identity, never by returned array order.
            check(case.reassemble(observations[::-1], draft) == normalized, "Preview join")
        records[case.name] = (case.questionnaire, draft, case.opt, composition, raw, normalized, observations)
        evidence[case.name] = {
            "start": {"family-independent": "independent-native-pair", "family-history": "clinical-sample",
                      "paired-measurements": "independent-response"}[case.name],
            "mapping": case.evidence(), "questionnaireSha256": digest(case.questionnaire),
            "optSha256": digest(case.opt), "compositionSha256": digest(normalized),
            "responseSha256": digest(original), "returnedSha256": digest(draft),
            "rawEqualsSubmitted": False, "omittedTypeMarkers": 6 if paired else 5,
            "otherEhrLatest": 404, "otherEhrVersion": 404,
        }
    return records, evidence


def outcome_counts(evidence):
    """Count each distinct resource once. Keep the deliberate negative control out of that total."""
    resources, control = {}, Counter()
    for case in evidence.values():
        checks = case["validation"]
        for role, issues in checks["fhir"].items():
            key = case["questionnaireSha256"] if role == "questionnaire" else (case["responseSha256"], role)
            check(resources.setdefault(key, issues) == issues, "Inconsistent validator result")
        for issues in checks.get("minimumControl", {}).values():
            control.update(issue["severity"] for issue in issues)
    counts = Counter(issue["severity"] for rows in resources.values() for issue in rows)
    check(len(resources) == 7 and counts == {"warning": 16} and control == {"error": 3, "warning": 5},
          "Unexpected validator coverage")
    return {"linkedR4": {"distinctResources": len(resources), "errors": counts["error"],
                         "warnings": counts["warning"]}, "separateMinimumControl": dict(sorted(control.items()))}


def main():
    check(len(sys.argv) == 1, "No parameters")
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        stage("Checking independent native records and both authored 0.3.0 models")
        cases = (*family_case.build(folder / "family"), Measurements(folder / "measurements"))
        stage("Storing pinned synthetic definitions and instances on isolated local services")
        with LAB["sandbox"](Path(os.environ["COMPARISON_CACHE"]).resolve()) as server:
            records, evidence = exchange(server, cases)
        stage("Services removed. Validating exact artifacts and the separate minimum-count control")
        results = clinical_validation.validate_all(folder / "validation", records)
        for name in records:
            evidence[name]["validation"] = results[name]
    print(json.dumps({
        "scope": "isolated-synthetic-clinical-model/0.3.0", "productionReady": False, "clinicalApproval": False,
        "images": LAB["IMAGES"], "storedOptSha256": TEMPLATES, "applicationRestart": True,
        "canonicalXmlMatched": True, "fhirVersion": "4.0.1", "responseStatus": "in-progress",
        "hl7Inputs": "verified-content-without-server-id-or-meta", "sdkIncludesRawReceipt": True,
        "latestAndVersionMatched": True, "staleResponseUpdate": 412,
        "clinicalEventsCreatedFromReturnedDraft": 0, "hl7": outcome_counts(evidence), "cases": evidence,
    }, indent=2))


if __name__ == "__main__":
    def interrupted(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    try:
        main()
    except (Exception, KeyboardInterrupt):
        sys.exit("Independent pilot stopped. Check the pinned inputs, tools, local images and validators.")
