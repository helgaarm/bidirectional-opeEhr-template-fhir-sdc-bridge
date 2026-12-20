"""Independent synthetic input and native expectations. No bridge mapping or encoder imports."""
from decimal import Decimal


def response():
    """Author an R4 instance from the three synthetic statements, outside either writer."""
    def measured(event, number, unit):
        amount = {"valueQuantity": {"system": "http://unitsofmeasure.org", "value": number,
                                    "unit": unit, "code": unit}}
        return {"linkId": "occasion", "id": event, "item": [{"linkId": "weight", "answer": [amount]}]}

    missing = {"linkId": "bridge-reason-1", "answer": [{"valueBoolean": True}]}
    return {
        "resourceType": "QuestionnaireResponse", "language": "nn", "status": "in-progress",
        "questionnaire": "https://example.org/fhir/Questionnaire/bridge-point-measurements|2.0.0",
        "item": [
            measured("measure-a", Decimal("72.500"), "kg"),
            measured("measure-b", 72540, "g"),
            {"linkId": "occasion", "id": "measure-c", "item": [missing]},
        ],
    }


def compare(record, sample):
    """Read native event times and values independently of writer symmetry and report hashes."""
    entry, = record["content"]
    history = entry["data"]
    if (entry["_type"], history["_type"], history["origin"]["value"]) != (
            "OBSERVATION", "HISTORY", "2024-10-27T02:30+02:00"):
        raise ValueError("Wrong history")
    actual = []
    for event, reading in zip(history["events"], sample["occurrences"][::2], strict=True):
        ctx = reading["context"]
        element, = event["data"]["items"]
        value = element["value"]
        if event["_type"] != "POINT_EVENT" or event["time"]["value"] != ctx["effective"]["at"]:
            raise ValueError("Point event required")
        if value["_type"] == "DV_QUANTITY" and type(value["magnitude"]) in (int, Decimal):
            fact = (str(value["magnitude"]), value["units"], value["precision"])
        elif value == {"_type": "DV_BOOLEAN", "value": True} and value["value"] is True:
            fact = ("reason-marked",)
        else:
            raise ValueError("Unknown observation alternative")
        actual.append((ctx["eventId"], event["time"]["value"], ctx["recorded"]["at"],
                       element["archetype_node_id"], fact))
    if actual != [
        ("measure-a", "2024-10-27T02:30+02:00", "2024-10-27T03:00:00+01:00",
         "at0003", ("72.500", "kg", 3)),
        ("measure-b", "2024-10-27T02:30+01:00", "2024-10-27T03:00:01+01:00",
         "at0003", ("72540", "g", 0)),
        ("measure-c", "2024-10-27T02:35+01:00", "2024-10-27T03:00:02+01:00",
         "at0004", ("reason-marked",)),
    ] or sample["occurrences"][-1]["absentReason"] != {
            "system": "urn:example:synthetic-absence", "version": "1", "code": "unknown"}:
        raise ValueError("Event or meaning changed")
