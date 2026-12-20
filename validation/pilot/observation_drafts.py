"""Two synthetic derivatives of the checked 0.3.0 paired-measurements projections.

Only inputs with the exact published fixture hashes enter these functions. They are not
general-purpose OPT transformations. In particular the scoped EVALUATION remains unchanged.
"""
from copy import deepcopy
from lxml import etree

# The names are unique to this local, unmanaged draft and its technical markers.
TEMPLATE = "bridge-point-measurements.v0"
ENTRY = "openEHR-EHR-OBSERVATION.bridge_point_measurements.v0"
ROOT = "openEHR-EHR-COMPOSITION.bridge_point_measurements.v0"
FORM = "https://example.org/fhir/Questionnaire/bridge-point-measurements"
REASONS = ("unknown", "withheld")


def label(index):
    return f"[Bridge] Fråværsgrunn {index + 1}: {REASONS[index]}"


def questionnaire(base):
    form = deepcopy(base)
    form["url"] = FORM
    group, = form["item"]
    # The published linked validator counts answers (zero on a group) for minOccurs.
    # Retain the full 2..4 count in the model, Java checks and OPT events constraint.
    group["extension"] = [e for e in group["extension"] if not e["url"].endswith("-minOccurs")]
    for index in range(len(REASONS)):
        group["item"].append({"linkId": f"bridge-reason-{index + 1}", "type": "boolean",
                              "text": label(index), "required": False, "repeats": False})
    return form


def template(base):
    """Build OBSERVATION.data.events from the scoped quantity and group constraints."""
    root = deepcopy(base)
    root.find("template_id/value").text = TEMPLATE
    composition = root.find("definition")
    composition.find("archetype_id/value").text = ROOT
    entry = composition.find("attributes/children")
    entry.find("archetype_id/value").text = ENTRY
    entry.find("rm_type_name").text = "OBSERVATION"
    history = entry.find("attributes/children")
    history.find("rm_type_name").text = "HISTORY"
    events = history.find("attributes")
    events.find("rm_attribute_name").text = "events"
    point = events.find("children")
    point.find("rm_type_name").text = "POINT_EVENT"
    cardinality = events.find("cardinality")
    interval = deepcopy(point.find("occurrences"))
    interval.tag = "interval"
    cardinality.replace(cardinality.find("interval"), interval)

    # Reuse the existing single data attribute shape. Each event has its own ITEM_TREE.
    items = point.find("attributes")
    data = deepcopy(entry.find("attributes"))
    tree = data.find("children")
    tree.find("rm_type_name").text = "ITEM_TREE"
    tree.find("node_id").text = "at0006"
    tree.remove(tree.find("attributes"))
    point.replace(items, data)
    tree.append(items)
    # Exactly one of a present magnitude or one positive technical alternative.
    mass = items.find("children")
    mass.find("occurrences/lower").text = "0"
    mass.find("attributes/existence/lower").text = "1"
    for index in range(len(REASONS)):
        marker = deepcopy(mass)
        marker.find("node_id").text = f"at000{index + 4}"
        marker.find("attributes/children/rm_type_name").text = "DV_BOOLEAN"
        items.insert(items.index(items.find("cardinality")), marker)

    for code, text in (("at0000", "Observasjon"), ("at0001", "Måleserie"), ("at0004", label(0)),
                       ("at0005", label(1)), ("at0006", "Data")):
        term = entry.find(f"term_definitions[@code='{code}']")
        if term is None:
            term = etree.SubElement(entry, "term_definitions", code=code)
            for key in ("text", "description"):
                etree.SubElement(term, "items", id=key)
        for item in term:
            item.text = text
    return root
