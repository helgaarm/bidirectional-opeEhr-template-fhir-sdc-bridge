"""Prepare one synthetic source sheet at a time, offline and without running the bridge."""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
INDEX = HERE / "packet.json"
RUN_DATE = "2026-12-18"
SOURCES = {
    "measurements": "data/measurements/questionnaire.json",
    "measurementMapping": "data/measurements/mapping.json",
    "measurementTemplate": "data/measurements/model.json",
    "context": "data/measurements/context.json",
    "composition": "data/measurements/composition.json",
    "response": "data/measurements/response.json",
    "population": "sdc/population/measurements/request.json",
    "submission": "sdc/population/measurements/submit.json",
    "medicines": "reverse/inputs/medication-intake.json",
    "medicineMapping": "data/medicines/mapping.json",
    "medicineTemplate": "reverse/generated-intake.json",
    "medicineSubmission": "sdc/population/medicines/submit.json",
    "history": "semantic/history/questionnaire.json",
    "catalog": "semantic/history/catalog.json",
    "personal": "semantic/history/personal.json",
    "family": "semantic/history/family.json",
}
MEASUREMENTS = ["measurements", "measurementMapping", "measurementTemplate"]
MEDICINES = ["medicines", "medicineMapping", "medicineTemplate"]
HISTORY = ["catalog", "personal", "family"]
SCENARIOS = {
    "G3.1": ("Composition to QuestionnaireResponse", MEASUREMENTS + ["composition", "context1"]),
    "G3.2": ("QuestionnaireResponse to Composition", MEASUREMENTS + ["response", "context1"]),
    "G3.3": ("QuestionnaireResponse to Composition", MEASUREMENTS + ["response", "context2"]),
    "G3.4": ("Composition to QuestionnaireResponse", MEASUREMENTS + ["composition", "context2"]),
    "G3.5": ("QuestionnaireResponse to Composition", MEASUREMENTS + ["response", "context3"]),
    "G4.1": ("SDC populate", MEASUREMENTS + ["population"]),
    "G4.2": ("SDC compose", MEASUREMENTS + ["submission"]),
    "G4.3": ("SDC compose", MEASUREMENTS + ["submission1"]),
    "G4.4": ("SDC populate", MEASUREMENTS + ["population1"]),
    "G5.1": ("SDC compose", MEDICINES + ["medicineSubmission1"]),
    "G8.1": ("Questionnaire to Web Template discovery", ["history"] + HISTORY),
    "G8.2": ("Questionnaire to Web Template discovery", ["history1"] + HISTORY),
    "G8.3": ("Questionnaire to Web Template discovery", ["history2"] + HISTORY),
}


def encode(value):
    """Match the ASCII wire encoding of in-memory inputs in test_review.py."""
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, list):
        return "[" + ",".join(map(encode, value)) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(json.dumps(k) + ":" + encode(value[k]) for k in sorted(value)) + "}"
    return json.dumps(value, allow_nan=False)


def variants(payloads):
    def read(name):
        return json.loads(payloads[name], parse_float=Decimal)

    context = read("context")
    context["authored"] = "2026-12-18T11:30:00+01:00"
    yield "context1", "context", encode(context)
    context = read("context")
    context["startTime"] = "2026-12-19T10:00:00+01:00"
    yield "context2", "context", encode(context)
    del context["subject"]
    yield "context3", "context", encode(context)

    submission = read("submission")
    submission["response"]["item"][0]["item"][0]["answer"][0]["valueQuantity"]["value"] = Decimal("171.2")
    yield "submission1", "submission", encode(submission)
    population = read("population")
    population["policy"]["maxAgeHours"] = 24
    yield "population1", "population", encode(population)
    medicines = read("medicineSubmission")
    medicines["response"]["item"][0]["item"][0]["answer"][0]["valueBoolean"] = False
    yield "medicineSubmission1", "medicineSubmission", encode(medicines)

    form = read("history")
    del form["item"][0]["item"][0]["code"]
    yield "history1", "history", encode(form)
    form = read("history")
    form["item"][0]["item"][0]["code"][0]["code"] = "family-asthma"
    yield "history2", "history", encode(form)


def prepare():
    sources, payloads, edits, scenarios = {}, {}, {}, {}
    for name, relative in SOURCES.items():
        path = ROOT / "examples" / relative
        if path.resolve() != path or not path.is_file():
            raise ValueError
        raw = path.read_bytes()
        sources[name] = {"file": "examples/" + relative, "sha256": sha256(raw).hexdigest()}
        # The complete model envelopes also contain reports and projection assessments.
        if name in ("measurementTemplate", "medicineTemplate"):
            raw = json.loads(raw)["opt"]["xml"].encode("utf-8")
            sources[name]["extract"] = "/opt/xml"
            sources[name]["extractSha256"] = sha256(raw).hexdigest()
        payloads[name] = raw
    for name, base, text in variants(payloads):
        payloads[name] = text.encode("ascii")
        edits[name] = {"from": base, "sha256": sha256(payloads[name]).hexdigest()}
    for case, (direction, names) in SCENARIOS.items():
        scenarios[case] = {"direction": direction, "inputs": names}
        if case.startswith("G8"):
            scenarios[case]["conceptMap"] = None
        else:
            scenarios[case]["runDate"] = RUN_DATE
    index = {"sources": sources, "variants": edits, "scenarios": scenarios}
    return (json.dumps(index, indent=2) + "\n").encode("ascii"), payloads


def checked():
    index, payloads = prepare()
    if INDEX.resolve() != INDEX or index != INDEX.read_bytes():
        raise ValueError
    return payloads


def sheet(case, payloads):
    direction, names = SCENARIOS[case]
    fields = [f"Synthetic inputs | {case} | {direction}"]
    fields.append("No ConceptMap supplied" if case.startswith("G8") else f"Run date {RUN_DATE}")
    for name in names:
        raw = payloads[name]
        fields.extend(["", f"{name} | {len(raw)} bytes | SHA-256 {sha256(raw).hexdigest()}", raw.decode("utf-8")])
    return ("\n".join(fields) + "\n").encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--emit", choices=SCENARIOS)
    args = parser.parse_args()
    try:
        payloads = checked()
        if args.emit:
            sys.stdout.buffer.write(sheet(args.emit, payloads))
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        sys.exit("Synthetic input packet check failed")


if __name__ == "__main__":
    main()
