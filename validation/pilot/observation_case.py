"""Fixed, synthetic paired-measurements exchange through ClinicalModel and ClinicalSample 0.3.0.

Both readers rebuild the ordered sample from values on the wire and an answer-free
occurrence context. No routing argument, legacy conversion fallback or user-supplied mapping.
"""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from lxml import etree

import observation_drafts as drafts
import measurement_review
from run import BRIDGE, check, digest, dump, parse
from family_case import ROOT, checked, compact, launcher, pinned, save
import validate_composition as clinical

POLICY = Path(__file__).with_name("observation-policy.json")
PIN = "c5d5be3a74004d4f99be9b3925c17e824b9293524aed90f94c84b58b3431f2df"
MODEL = ROOT / "examples/clinical-models/paired-measurements.json"
SAMPLE = ROOT / "examples/clinical-samples/paired-measurements.json"


def projections(work, java, policy, model):
    """Both scoped writers and both native readers must agree before deriving test drafts."""
    result = {}
    for fmt, pins in policy["scopedDrafts"].items():
        receipt = checked(java("scoped", "project", fmt, "extended", policy["date"], MODEL))
        raw = compact(receipt["native"]) if fmt == "sdc" else receipt["native"].encode()
        manifest = compact(receipt["manifest"])
        check(digest(raw) == pins["native"] and digest(manifest) == pins["manifest"]
              and receipt["report"]["declaredPropertiesEqual"] is True, "Unreviewed projection")
        with TemporaryDirectory(dir=work) as tmp:
            folder = Path(tmp)
            imported = checked(java("scoped", "import", fmt, "extended", policy["date"],
                                    save(folder, "input", raw), save(folder, "manifest", manifest), pins["manifest"]))
        check(imported["report"]["definitionHashMatched"] is True and dump(imported["model"]) == dump(model),
              "Definition changed")
        result[fmt] = raw
    form = drafts.questionnaire(parse(result["sdc"]))
    tree = drafts.template(clinical.SCOPED["READER"]["_xml"](result["opt"]))
    opt = etree.tostring(tree, encoding="UTF-8", xml_declaration=True)
    check({"sdc": digest(dump(form)), "opt": digest(opt)} == policy["pilotDrafts"], "Unreviewed derivative")
    return form, tree, opt


def node(kind, label, code, **fields):
    return {"_type": kind, "name": {"_type": "DV_TEXT", "value": label}, "archetype_node_id": code, **fields}


def instant(text):
    return {"_type": "DV_DATE_TIME", "value": text}


def readings(sample):
    rows = sample["occurrences"]
    return zip(rows[::2], rows[1::2], strict=True)


def context_only(sample):
    context = deepcopy(sample)
    for group, field in readings(context):
        check(group["clinicalId"] == "reading" and field["clinicalId"] == "mass"
              and group["id"] == field["parentId"], "Wrong parent")
        for key in ("quantity", "absentReason"):
            field.pop(key, None)
        check(set(field) == {"clinicalId", "parentId", "id"}, "Unexpected field context")
    return context


def quantity(value):
    return {"value": Decimal(value["magnitude"]), "unit": value["code"],
            "code": value["code"], "system": value["system"]}


class Measurements:
    name = "paired-measurements"

    def __init__(self, work):
        self.work = work
        work.mkdir(mode=0o700, exist_ok=True)
        self.java = launcher()
        p = self.policy = parse(pinned(POLICY, PIN))
        self.model = parse(pinned(MODEL, p["sourceSha256"]))
        check(digest(dump(self.model)) == p["definitionSha256"], "Definition")
        sample = parse(pinned(SAMPLE, p["instanceSha256"]))
        self.context = context_only(sample)
        self.context_pin = p["contextSha256"]
        self.execution = p["execution"]
        self.form, tree, self.opt = projections(work, self.java, p, self.model)
        self.header = clinical.header(tree, self.execution)
        self.questionnaire = dump(self.form)
        self.group, self.field = p["group"], p["field"]
        self.reasons = self.model["clinical"][1]["absence"]["reasons"]
        check([r["code"] for r in self.reasons] == [r["code"] for r in p["markers"]] == list(drafts.REASONS),
              "Absence agreement")
        self._check(sample)
        self.response = dump(measurement_review.response())
        check(self._response(sample) == self.response, "Independent response mismatch")
        self.composition = self._composition(sample)
        measurement_review.compare(parse(self.composition), sample)
        self.reports = {}

    def _check(self, sample):
        check(dump(self.policy) == dump(parse(pinned(POLICY, PIN)))
              and digest(dump(self.context)) == self.context_pin and
              digest(dump(self.model)) == self.policy["definitionSha256"], "Changed declaration")
        with TemporaryDirectory(dir=self.work) as tmp:
            path = save(Path(tmp), "sample", dump(sample))
            result = parse(self.java("check-clinical", MODEL, path))
        check(result["valid"] is True and result["stage"] == "sample" and result["clinicalApproval"] is False
              and digest(dump(sample)) == self.policy["sampleSha256"], "Sample mismatch")
        count = len(sample["occurrences"]) // 2
        check(self.group["min"] <= count <= self.group["max"], "Event count")
        for group, _ in readings(sample):
            ctx = group["context"]
            check(self.execution["subject"] == "Patient/" + ctx["subjectId"]
                  and self.execution["performer"] == "Practitioner/" + ctx["performer"], "Actor mismatch")

    def _marker(self, field):
        # Match the complete versioned code, never a display string or an unanswered field.
        return self.policy["markers"][self.reasons.index(field["absentReason"])]

    def _response(self, sample):
        groups = []
        for group, value in readings(sample):
            if "quantity" in value:
                key, answer = self.field["linkId"], {"valueQuantity": quantity(value["quantity"])}
            else:
                key, answer = self._marker(value)["linkId"], {"valueBoolean": True}
            groups.append({"id": group["context"]["eventId"], "linkId": self.group["linkId"],
                           "item": [{"linkId": key, "answer": [answer]}]})
        return dump({"resourceType": "QuestionnaireResponse", "language": self.model["language"],
                     "status": "in-progress", "questionnaire": self.form["url"] + "|" + self.form["version"],
                     "item": groups})

    def _composition(self, sample):
        result, events = deepcopy(self.header), []
        for group, value in readings(sample):
            if "quantity" in value:
                q = value["quantity"]
                magnitude = Decimal(q["magnitude"])
                payload = {"_type": "DV_QUANTITY", "units": q["code"], "magnitude": magnitude,
                           "precision": -magnitude.as_tuple().exponent}
                element = node("ELEMENT", self.model["clinical"][1]["label"], self.field["element"], value=payload)
            else:
                marker = self._marker(value)
                element = node("ELEMENT", drafts.label(self.policy["markers"].index(marker)), marker["element"],
                               value={"_type": "DV_BOOLEAN", "value": True})
            events.append(node("POINT_EVENT", self.model["clinical"][0]["label"], self.group["event"],
                               time=instant(group["context"]["effective"]["at"]),
                               data=node("ITEM_TREE", "Data", "at0006", items=[element])))
        result["content"][0]["data"] = node("HISTORY", "Måleserie", "at0001",
                                            origin=instant(self.execution["historyOrigin"]), events=events)
        return dump(result)

    def _value(self, field, key, value, fhir):
        attr = "linkId" if fhir else "element"
        if key == self.field[attr]:
            amount = value["valueQuantity"] if fhir else value
            code = amount["code" if fhir else "units"]
            unit, = [u for u in self.model["clinical"][1]["units"] if u["code"] == code]
            magnitude = amount["value" if fhir else "magnitude"]
            check(type(magnitude) in (int, Decimal), "Quantity type")
            field["quantity"] = {k: unit[k] for k in ("system", "code", "version")}
            field["quantity"]["magnitude"] = str(magnitude)
        else:
            index, = [i for i, m in enumerate(self.policy["markers"]) if m[attr] == key]
            check(value["valueBoolean" if fhir else "value"] is True, "Marker must be true")
            field["absentReason"] = deepcopy(self.reasons[index])

    def _read(self, data, fhir):
        record, sample = parse(data), deepcopy(self.context)
        if fhir:
            for (group, field), item in zip(readings(sample), record["item"], strict=True):
                check(item["id"] == group["context"]["eventId"], "Event identity")
                child, = item["item"]
                answer, = child["answer"]
                self._value(field, child["linkId"], answer, True)
        else:
            observation, = record["content"]
            for (group, field), event in zip(readings(sample), observation["data"]["events"], strict=True):
                check(event["time"]["value"] == group["context"]["effective"]["at"], "Effective time")
                element, = event["data"]["items"]
                self._value(field, element["archetype_node_id"], element["value"], False)
        # A complete re-encoding accounts for every field, including headers, quantities,
        # marker types, ancestry and any extra data that the reader did not consume.
        check((self._response if fhir else self._composition)(sample) == data, "Unaccounted data")
        self._check(sample)
        if not fhir:
            measurement_review.compare(record, sample)
        return sample

    @staticmethod
    def _receipt(source, **extra):
        notice = parse(pinned(ROOT / "contracts/conversion-warning.json", BRIDGE["NOTICE"]))
        return {"status": "blocked", "operationOutcome": notice, "clinicalApproval": False,
                "sourceSha256": source, **extra}

    def _transfer(self, source, raw):
        report = self.reports[source] = self._receipt(digest(raw))
        sample = self._read(raw, source == "sdc")
        target = self._composition(sample) if source == "sdc" else self._response(sample)
        check(target == (self.composition if source == "sdc" else self.response), "Different result")
        report.update(status="review", targetSha256=digest(target), sampleSha256=digest(dump(sample)))
        return target

    def to_composition(self, response):
        return self._transfer("sdc", response)

    def to_response(self, composition):
        return self._transfer("opt", composition)

    def previews(self, composition):
        """Two measured values only. No approved clinical binding for the third local reason."""
        report = self.reports["preview"] = self._receipt(digest(composition))
        sample = self._read(composition, False)
        previews = self._observations(sample)
        report.update(status="review", targetSha256=list(map(digest, previews)),
                      sampleSha256=digest(dump(sample)), withheld="LOCAL_REASON_NO_APPROVED_BINDING")
        return previews

    def _observations(self, sample):
        previews = []
        for group, value in readings(sample):
            if "absentReason" in value:
                continue
            previews.append(dump({"resourceType": "Observation", "language": self.model["language"],
                                  "status": self.execution["observationStatus"],
                                  "code": {"text": self.model["clinical"][1]["label"]},
                                  "identifier": [{"value": group["context"]["eventId"]}],
                                  "subject": {"reference": self.execution["subject"]},
                                  "performer": [{"reference": self.execution["performer"]}],
                                  "valueQuantity": quantity(value["quantity"])}))
        check(len(previews) == 2, "Partial preview")
        return tuple(previews)

    def evidence(self):
        sample = self._read(self.composition, False)
        qr, record = digest(self.response), digest(self.composition)
        observations = list(map(digest, self._observations(sample)))
        common = {"status": "review", "sampleSha256": digest(dump(sample))}
        expected = {
            "sdc": self._receipt(qr, targetSha256=record, **common),
            "opt": self._receipt(record, targetSha256=qr, **common),
            "preview": self._receipt(record, targetSha256=observations,
                                     withheld="LOCAL_REASON_NO_APPROVED_BINDING", **common),
            "observations": self._receipt(sorted(observations), targetSha256=record,
                                          companionResponseSha256=qr, **common),
        }
        check(dump(self.reports) == dump(expected), "Incomplete or changed receipts")
        return {"policy": self.policy["id"], "date": self.policy["date"], "schemaVersion": self.model["schemaVersion"],
                "policySha256": PIN, "clinicalApproval": False, "standaloneEquivalent": False,
                "semanticEquivalence": "not-assessed", "behaviouralEquivalence": "not-assessed",
                "definitionSha256": self.policy["definitionSha256"], "sampleSha256": self.policy["sampleSha256"],
                "occurrences": len(self.context["occurrences"]), "sameOrderedSample": True,
                "scopedDrafts": self.policy["scopedDrafts"], "contextSha256": self.context_pin,
                "warningSha256": BRIDGE["NOTICE"], "transfers": expected,
                "preview": {"measured": 2, "blockedLocalAbsence": 1, "effectiveTime": "companion-minute-offset",
                            "recordedTime": "companion-only", "clinicalCoding": "unmapped"}}

    def reassemble(self, previews, returned):
        """Join the two measured values by event. Require the original third QR marker as well."""
        report = self.reports["observations"] = self._receipt(sorted(map(digest, previews)),
                                                           companionResponseSha256=digest(returned))
        # Re-read the whole response as a cross-check. Never synthesize an absent
        # event from missing Observation resources. No quantities enter via context.
        from_qr = self._read(returned, True)
        sample = deepcopy(self.context)
        by_event = {}
        for raw in previews:
            observation = parse(raw)
            identifier, = observation["identifier"]
            key = identifier["value"]
            check(key not in by_event, "Duplicate event")
            by_event[key] = raw
        for (group, field), (_, other) in zip(readings(sample), readings(from_qr), strict=True):
            if "absentReason" in other:
                field["absentReason"] = other["absentReason"]
                continue
            event = group["context"]["eventId"]
            check(event in by_event, "Missing measured event")
            raw = by_event.pop(event)
            self._value(field, self.field["linkId"], parse(raw), True)
        check(not by_event and dump(sample) == dump(from_qr), "Conflicting observations")
        self._check(sample)
        record = self._composition(sample)
        # Require every additional field and actor to agree too. Reversed input order is valid.
        check(record == self.composition and sorted(self._observations(sample)) == sorted(previews),
              "Observation context")
        report.update(status="review", targetSha256=digest(record), sampleSha256=digest(dump(sample)))
        return record
