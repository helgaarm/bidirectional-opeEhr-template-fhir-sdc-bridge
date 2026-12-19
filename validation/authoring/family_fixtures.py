"""Independent declarations and paired native test inputs for one synthetic interview."""
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from verify import compact, digest, require
from verify_scoped import canonical

# Roles and meanings come from the test scenario, never the order, a display label or a validator result.
REASON = {"system": "urn:example:synthetic-absence", "version": "1", "code": "withheld"}
DAR = "http://hl7.org/fhir/StructureDefinition/data-absent-reason"
PATH = "/content[openEHR-EHR-EVALUATION.bridge_draft_df64fd6271b88a7d.v0]/data[at0001]/items[at0002]/items[at0004]"
ORDERS = ("ab", "abc", "cba", "acd", "adc")


@dataclass(frozen=True)
class Report:
    day: str
    field: str | None
    state: str
    link: str
    node: str
    label: str
    value: bool


HISTORY = {
    "a": Report("2024-05-01", "statement", "withheld", "bridge-reason-1", "at0007",
                "[Bridge] Absence reason 1: withheld", True),
    "b": Report("2023-06-01", None, "details-absent", "bridge-absent", "at0006",
                "[Bridge] Details collection absent", True),
    "c": Report("2025-06-12", "answer-c", "negative", "related", "at0005", "Prior symptom", False),
    "d": Report("2025-06-13", "answer-d", "positive", "related", "at0005", "Prior symptom", True),
}


def declaration(order, original):
    require(order in ORDERS)
    rows = [{"id": "interview", "clinicalId": "history", "collectionPresent": True,
             "context": {"eventId": "event-index", "subjectId": "index", "subjectRole": "patient",
                         "respondent": "index", "provenance": "interview",
                         "effective": {"start": "2023-01-01", "end": "2026-03-01"}}},
            {"id": "own", "clinicalId": "personal", "parentId": "interview", "booleanValue": False}]
    for key in order:
        r = HISTORY[key]
        parent = "family-" + key
        rows.append({"id": parent, "clinicalId": "family", "parentId": "interview",
                     "collectionPresent": r.field is not None,
                     "context": {"eventId": "event-relative-" + key, "subjectId": "relative-" + key,
                                 "subjectRole": "relative", "respondent": "index", "provenance": "interview",
                                 "effective": {"at": r.day}}})
        if r.field is not None:
            value = {"absentReason": dict(REASON)} if key == "a" else {"booleanValue": r.value}
            rows.append({"id": r.field, "clinicalId": "related", "parentId": parent, **value})
    return {"schemaVersion": "0.3.0", "modelId": "family-history", "modelVersion": "1.0.0",
            "clinicalSha256": original["clinicalSha256"], "occurrences": rows}


def context(fmt, data, manifest, sample):
    rows = [{k: v for k, v in row.items() if k in ("id", "context")} for row in sample["occurrences"]]
    return compact({"schemaVersion": "1.0.0", "policy": "absence-sample/1.0.0", "format": fmt,
                    "manifestSha256": digest(manifest), "nativeSha256": digest(data),
                    "sampleSha256": digest(canonical(sample)), "rows": rows})


def response(order, questionnaire):
    def field(key, value):
        return {"linkId": key, "answer": [{"valueBoolean": value}]}

    children = [field("personal", False)]
    for key in order:
        r = HISTORY[key]
        children.append({"linkId": "family", "item": [field(r.link, r.value)]})
    return {"resourceType": "QuestionnaireResponse", "status": "in-progress",
            "questionnaire": questionnaire["url"] + "|" + questionnaire["version"], "language": "en",
            "item": [{"linkId": "history", "item": children}]}


def record(order, template):
    def element(node, label, value):
        return {"_type": "ELEMENT", "name": {"_type": "DV_TEXT", "value": label}, "archetype_node_id": node,
                "value": {"_type": "DV_BOOLEAN", "value": value}}

    # Reuse the separately verified record header only. Rebuild all leaf values and relative groups.
    result = deepcopy(template)
    children = [element("at0003", "Prior symptom", False)]
    for key in order:
        r = HISTORY[key]
        children.append({"_type": "CLUSTER", "name": {"_type": "DV_TEXT", "value": "A relative"},
                         "archetype_node_id": "at0004", "items": [element(r.node, r.label, r.value)]})
    result["content"][0]["data"]["items"][0]["items"] = children
    return result


def relatives(fmt, data):
    items = data["item"][0]["item"] if fmt == "sdc" else data["content"][0]["data"]["items"][0]["items"]
    return items[1:]


def adverse(fmt, data):
    """Change a single native assertion under the A,C,D identities. Keep pinning to that reviewed sample."""
    def change(kind):
        changed = deepcopy(data)
        first, second, third = relatives(fmt, changed)
        key = "item" if fmt == "sdc" else "items"
        field = second[key][0]
        if kind == "exchanged":
            second[key], third[key] = third[key], second[key]
        elif kind == "omitted":
            del second[key]
        elif kind == "no-value":
            del field["answer" if fmt == "sdc" else "value"]
        elif kind == "false-marker":
            if fmt == "sdc":
                first[key][0]["answer"][0]["valueBoolean"] = False
            else:
                first[key][0]["value"]["value"] = False
        elif fmt == "sdc":
            answer = field["answer"][0]
            code = {"declined": "asked-declined", "local-code": "withheld"}.get(kind, "masked")
            ext = {"url": DAR, "valueCode": code}
            if kind == "item-extension":
                del field["answer"]
                field["extension"] = [ext]
            else:
                if kind != "value-and-reason":
                    del answer["valueBoolean"]
                if kind == "answer-extension":
                    answer["extension"] = [ext]
                else:
                    answer["_valueBoolean"] = {"extension": [ext, ext] if kind == "duplicate" else [ext]}
        else:
            if kind != "value-and-reason":
                del field["value"]
            if kind != "reason-alone":
                field["null_flavour"] = {"_type": "DV_CODED_TEXT", "value": "masked", "defining_code": {
                    "_type": "CODE_PHRASE", "terminology_id": {"_type": "TERMINOLOGY_ID", "value": "openehr"},
                    "code_string": "433" if kind == "wrong-group" else "272"}}
            if kind in ("with-reason", "reason-alone"):
                field["null_reason"] = {"_type": "DV_TEXT", "value": "Synthetic control"}
        return changed

    controls = ("exchanged", "omitted", "no-value", "false-marker", "masked", "value-and-reason")
    extra = (("declined", "local-code", "item-extension", "answer-extension", "duplicate") if fmt == "sdc"
             else ("wrong-group", "with-reason", "reason-alone"))
    return {kind: change(kind) for kind in (*controls, *extra)}
